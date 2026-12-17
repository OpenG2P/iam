from __future__ import annotations

from openg2p_fastapi_common.context import get_async_session_maker
from openg2p_fastapi_common.errors.http_exceptions import BadRequestError, NotFoundError
from openg2p_fastapi_common.service import BaseService
from sqlalchemy import select
from ..helpers.query_helper import dt_iso, paginate
from iam_core.models import Application
from iam_core.models.application import agency_row
from iam_core.models.enum import (
    AGENT_USER_TYPES,
    REGISTRY_APPLICATION_TYPES,
    ApplicationType,
    SyncAction,
    SyncStatus,
    UserType,
)
from ..schemas import (
    ApplicationCreatePayload,
    ApplicationData,
    ApplicationDeletePayload,
    ApplicationIdPayload,
    ApplicationSetActivePayload,
    ApplicationUpdatePayload,
)


def _application_types(value: str | list[str] | None) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        cleaned = value.strip()
        return [cleaned] if cleaned else []
    return [item.strip() for item in value if item and item.strip()]


class ApplicationsService(BaseService):
    def _to_data(self, app: Application) -> ApplicationData:
        return ApplicationData(
            id=app.id,
            application_mnemonic=app.application_mnemonic,
            user_type=app.user_type,
            application_type=app.application_type,
            application_description=app.application_description,
            application_url=app.application_url,
            is_registry=bool(app.is_registry),
            api_url=app.api_url,
            agent_application_mnemonic=app.agent_application_mnemonic,
            icon_base64=app.icon_base64,
            width=app.width,
            order=app.order,
            is_self_registered=bool(app.is_self_registered),
            client_status=app.client_status,
            client_error=app.client_error,
            group_status=app.group_status,
            group_error=app.group_error,
            active=bool(app.active),
            created_at=dt_iso(app.created_at),
            updated_at=dt_iso(app.updated_at),
        )

    async def get_applications(
        self,
        page: int,
        page_size: int,
        user_type: str | None = None,
        application_type: str | list[str] | None = None,
        catalog: bool = False,
        search: str | None = None,
    ) -> tuple[list[ApplicationData], int]:
        async_session = get_async_session_maker()
        async with async_session() as session:
            stmt = select(Application)
            if user_type:
                cleaned_user_type = user_type.strip()
                if cleaned_user_type not in {item.value for item in UserType}:
                    raise BadRequestError(message="user_type must be staff, agent, or bene")
                stmt = stmt.where(Application.user_type == cleaned_user_type)
            product_types = _application_types(application_type)
            if product_types:
                allowed = {item.value for item in ApplicationType}
                unknown = [item for item in product_types if item not in allowed]
                if unknown:
                    raise BadRequestError(
                        message="application_type must be SPA-Registry, IB-Registry, Domain-Registry, PBMS, or Bridge"
                    )
                stmt = stmt.where(Application.application_type.in_(product_types))
            # Agency list is an agent user type that is not a registry product.
            # The applications catalog includes agent registries (farmer agent) and excludes agencies.
            listing_agencies = not catalog and not product_types and user_type in AGENT_USER_TYPES
            if catalog:
                stmt = stmt.where(~agency_row())
            if listing_agencies:
                stmt = stmt.where(Application.application_type.notin_(tuple(REGISTRY_APPLICATION_TYPES)))
            if not listing_agencies:
                stmt = stmt.where(Application.active.is_(True))
            query = (search or "").strip()
            if query:
                like = f"%{query}%"
                stmt = stmt.where(
                    Application.application_mnemonic.ilike(like)
                    | Application.application_description.ilike(like)
                )
            stmt = stmt.order_by(
                Application.created_at.desc().nullslast(),
                Application.id.desc(),
            )
            rows, total = await paginate(session, stmt, page=page, page_size=page_size)
            return [self._to_data(r) for r in rows], total

    async def get_application(self, payload: ApplicationIdPayload) -> ApplicationData:
        async_session = get_async_session_maker()
        async with async_session() as session:
            app = await session.get(Application, payload.id)
            if app is None:
                raise NotFoundError(message="Application not found")
            # Allow inactive agencies so soft-deleted rows remain openable from the list.
            if not app.active and not app.is_agency:
                raise NotFoundError(message="Application not found")
            # if app is None or not app.active:
            #     raise NotFoundError(message="Application not found")
            return self._to_data(app)

    async def create_application(self, payload: ApplicationCreatePayload) -> ApplicationData:
        mnemonic = payload.application_mnemonic.strip()
        if not mnemonic:
            raise BadRequestError(message="application_mnemonic is required")
        user_type = (payload.user_type or UserType.staff.value).strip()
        application_type = (payload.application_type or "").strip()
        if user_type not in {item.value for item in UserType}:
            raise BadRequestError(message="user_type must be staff, agent, or bene")
        if application_type not in {item.value for item in ApplicationType}:
            raise BadRequestError(
                message="application_type must be SPA-Registry, IB-Registry, Domain-Registry, PBMS, or Bridge"
            )
        is_agent = user_type == UserType.agent.value

        async_session = get_async_session_maker()
        async with async_session() as session:
            existing = (
                (
                    await session.execute(
                        select(Application).where(
                            Application.application_mnemonic == mnemonic,
                            Application.user_type == user_type,
                        )
                    )
                )
                .scalars()
                .first()
            )
            if existing is not None:
                raise BadRequestError(message=f"Application '{mnemonic}' already exists")

            app = Application(
                application_mnemonic=mnemonic,
                user_type=user_type,
                application_type=application_type,
                application_description=payload.application_description,
                application_url=payload.application_url,
                api_url=payload.api_url,
                icon_base64=payload.icon_base64,
                order=payload.order,
                width=payload.width,
                is_self_registered=is_agent,
                active=True,
                client_status=SyncStatus.PENDING.value,
                group_status=SyncStatus.PENDING.value if is_agent else SyncStatus.SYNCED.value,
            )
            session.add(app)
            await session.commit()
            await session.refresh(app)
            return self._to_data(app)

    async def update_application(self, payload: ApplicationUpdatePayload) -> ApplicationData:
        async_session = get_async_session_maker()
        async with async_session() as session:
            app = await session.get(Application, payload.id)
            if app is None:
                raise NotFoundError(message="Application not found")
            if app.is_self_registered:
                raise BadRequestError(
                    message="Self-registered applications cannot be edited from the staff UI"
                )
            updates = payload.model_dump(exclude_unset=True)
            for field in (
                "application_description",
                "application_url",
                "api_url",
                # "icon_base64",  # icon changes disabled from staff UI
                "order",
                "width",
            ):
                if field in updates and updates[field] is not None:
                    setattr(app, field, updates[field])
            if "agent_application_mnemonic" in updates:
                linked_mnemonic = (updates["agent_application_mnemonic"] or "").strip() or None
                if linked_mnemonic is not None:
                    if app.user_type != UserType.staff.value or not app.is_registry:
                        raise BadRequestError(
                            message="Only a staff registry application can link an agent application"
                        )
                    linked = (
                        (
                            await session.execute(
                                select(Application).where(
                                    Application.application_mnemonic == linked_mnemonic,
                                    Application.user_type.in_(tuple(AGENT_USER_TYPES)),
                                )
                            )
                        )
                        .scalars()
                        .first()
                    )
                    if (
                        linked is None
                        or linked.user_type not in AGENT_USER_TYPES
                        or not linked.is_registry
                        or not linked.active
                    ):
                        raise BadRequestError(message="Linked application must be an active agent registry")
                app.agent_application_mnemonic = linked_mnemonic
            await session.commit()
            await session.refresh(app)
            return self._to_data(app)

    async def set_application_active(self, payload: ApplicationSetActivePayload) -> ApplicationData:
        """Soft-delete / restore by flipping active only — no Keycloak sync.

        Prefer /agencies/set_active for agencies; this remains as a shared helper.
        """
        async_session = get_async_session_maker()
        async with async_session() as session:
            app = await session.get(Application, payload.id)
            if app is None:
                raise NotFoundError(message="Application not found")
            # Agencies only — staff applications do not soft-delete via this path.
            if not app.is_agency:
                raise BadRequestError(message="Only agencies can be soft-deleted this way")
            app.active = bool(payload.active)
            await session.commit()
            await session.refresh(app)
            return self._to_data(app)

    async def delete_application(
        self, payload: ApplicationDeletePayload, auth_token: str = ""
    ) -> ApplicationData:
        # Hard/cascade soft-delete path kept but route registration is commented out.
        # Agencies use set_application_active instead (DB-only active toggle).
        async_session = get_async_session_maker()
        async with async_session() as session:
            app = await session.get(Application, payload.id)
            if app is None:
                raise NotFoundError(message="Application not found")
            if app.is_self_registered:
                raise BadRequestError(
                    message="Self-registered applications cannot be deleted from the staff UI"
                )
            from iam_core.models import ApplicationPermission, DataPolicy, Role, RolePermission

            app.active = False
            app.client_status = SyncStatus.PENDING.value
            app.client_error = SyncAction.DELETE.value
            roles = (await session.scalars(select(Role).where(Role.application_id == app.id))).all()
            permissions = (
                await session.scalars(
                    select(ApplicationPermission).where(ApplicationPermission.application_id == app.id)
                )
            ).all()
            for role in roles:
                role.active = False
            for permission in permissions:
                permission.active = False
            role_ids = [role.id for role in roles]
            permission_ids = [permission.id for permission in permissions]
            mappings = []
            if role_ids:
                mappings.extend(
                    (
                        await session.scalars(
                            select(RolePermission).where(RolePermission.role_id.in_(role_ids))
                        )
                    ).all()
                )
            if permission_ids:
                mappings.extend(
                    (
                        await session.scalars(
                            select(RolePermission).where(RolePermission.permission_id.in_(permission_ids))
                        )
                    ).all()
                )
            for mapping in mappings:
                mapping.active = False
            policies = (
                await session.scalars(select(DataPolicy).where(DataPolicy.application_id == app.id))
            ).all()
            for policy in policies:
                await session.delete(policy)
            await session.commit()
            return self._to_data(app)
