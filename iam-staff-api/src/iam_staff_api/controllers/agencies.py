"""Staff records an agency. The worker creates its Keycloak clients, then its group."""

from openg2p_fastapi_common.context import get_async_session_maker
from openg2p_fastapi_common.controller import BaseController
from openg2p_fastapi_common.errors.http_exceptions import BadRequestError
from sqlalchemy import delete, select

from iam_core.helpers.agency import admin_keycloak_clients
from iam_core.models.agency_application_access import AgencyApplicationAccess
from iam_core.models.application import Application, agent_registry_row
from iam_core.models.enum import SyncStatus
from iam_core.services.agency_service import AgencyService
from iam_core.user_auth.decorators import require_permissions

from ..schemas import (
    AgencyApplicationItem,
    AgencyApplicationsBody,
    AgencyApplicationsResponse,
    CreateAgencyBody,
    CreateAgencyResponse,
    SetAgencyActiveBody,
    SetAgencyActiveResponse,
    SetAgencyApplicationsBody,
)


class AgenciesController(BaseController):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.router.prefix = "/agencies"
        self.router.tags += ["agencies"]
        self._agencies = AgencyService()
        self.router.add_api_route("", self.create_agency, methods=["POST"])
        # Soft-delete / restore: flip active only — never calls Keycloak.
        self.router.add_api_route("/set_active", self.set_agency_active, methods=["POST"])
        self.router.add_api_route("/applications", self.list_agency_applications, methods=["POST"])
        self.router.add_api_route("/applications/set", self.set_agency_applications, methods=["POST"])

    @require_permissions({"user:create"})
    async def create_agency(self, body: CreateAgencyBody) -> CreateAgencyResponse:
        session_maker = get_async_session_maker()
        async with session_maker() as session:
            agency = await self._agencies.create(session, agency_id=body.agency_id, name=body.name)
            await session.commit()
        return CreateAgencyResponse(
            id=str(agency.id),
            agency_id=agency.application_mnemonic,
            client_status=agency.client_status,
            group_status=agency.group_status,
        )

    @require_permissions({"application:edit"})
    async def set_agency_active(self, body: SetAgencyActiveBody) -> SetAgencyActiveResponse:
        session_maker = get_async_session_maker()
        async with session_maker() as session:
            agency = await self._agencies.set_active(session, application_id=body.id, active=body.active)
            await session.commit()
        return SetAgencyActiveResponse(
            id=str(agency.id),
            agency_id=agency.application_mnemonic,
            active=bool(agency.active),
        )

    @require_permissions({"application:view"})
    async def list_agency_applications(self, body: AgencyApplicationsBody) -> AgencyApplicationsResponse:
        session_maker = get_async_session_maker()
        async with session_maker() as session:
            apps = (
                await session.scalars(
                    select(Application).where(agent_registry_row()).order_by(Application.application_mnemonic)
                )
            ).all()
            granted = set(
                (
                    await session.scalars(
                        select(AgencyApplicationAccess.application_mnemonic).where(
                            AgencyApplicationAccess.agency_mnemonic == body.agency_id
                        )
                    )
                ).all()
            )
        return AgencyApplicationsResponse(
            items=[
                AgencyApplicationItem(
                    id=app.id,
                    application_mnemonic=app.application_mnemonic,
                    application_description=app.application_description,
                    granted=app.application_mnemonic in granted,
                )
                for app in apps
            ]
        )

    @require_permissions({"application:edit"})
    async def set_agency_applications(self, body: SetAgencyApplicationsBody) -> AgencyApplicationsResponse:
        mnemonics = [item.strip() for item in body.application_mnemonics if item and item.strip()]
        session_maker = get_async_session_maker()
        async with session_maker() as session:
            known = set(
                (
                    await session.scalars(
                        select(Application.application_mnemonic).where(agent_registry_row())
                    )
                ).all()
            )
            unknown = [item for item in mnemonics if item not in known]
            if unknown:
                raise BadRequestError(message=f"Unknown agent application: {', '.join(unknown)}")
            await session.execute(
                delete(AgencyApplicationAccess).where(
                    AgencyApplicationAccess.agency_mnemonic == body.agency_id
                )
            )
            session.add_all(
                [
                    AgencyApplicationAccess(
                        agency_mnemonic=body.agency_id,
                        application_mnemonic=mnemonic,
                        active=True,
                    )
                    for mnemonic in mnemonics
                ]
            )
            await session.commit()
        return await self.list_agency_applications(AgencyApplicationsBody(agency_id=body.agency_id))


def admin_client_roles(agency_id: str, agc_roles: list[str] | None = None) -> list[dict]:
    # Previously: return [{"client_id": AGENT_WEB_CLIENT, "roles": [AGENCY_ADMIN_ROLE]}]
    return admin_keycloak_clients(agency_id, agc_roles)


async def require_synced_agency(session, agency_id: str):
    from iam_core.services.agency_service import AgencyService

    agency = await AgencyService().get(session, agency_id)
    if agency is None:
        raise BadRequestError(message="Agency does not exist")
    if agency.group_status != SyncStatus.SYNCED.value:
        raise BadRequestError(message="Agency group is not ready yet")
    return agency
