"""Save an agency as an Application for the agent portal, with no product type."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from openg2p_fastapi_common.errors.http_exceptions import BadRequestError

from iam_core.models.application import Application, agency_row
from iam_core.models.enum import SyncStatus, UserType


class AgencyService:
    async def create(self, session: AsyncSession, *, agency_id: str, name: str) -> Application:
        cleaned = agency_id.strip()
        if not cleaned or not name.strip():
            raise BadRequestError(message="Agency id and name are required")
        existing = await session.scalar(
            select(Application).where(
                Application.application_mnemonic == cleaned,
                Application.user_type == UserType.agent.value,
            )
        )
        if existing is not None:
            raise BadRequestError(message="This agency already exists")
        agency = Application(
            application_mnemonic=cleaned,
            application_description=name.strip(),
            user_type=UserType.agent.value,
            application_type="agent",
            client_status=SyncStatus.PENDING.value,
            group_status=SyncStatus.PENDING.value,
            is_self_registered=True,
            active=True,
        )
        session.add(agency)
        await session.flush()
        return agency

    async def get(self, session: AsyncSession, agency_id: str) -> Application | None:
        return await session.scalar(
            select(Application).where(
                Application.application_mnemonic == agency_id,
                agency_row(),
                Application.active.is_(True),
            )
        )

    async def set_active(self, session: AsyncSession, *, application_id: int, active: bool) -> Application:
        """Soft-delete / restore an agency. DB active flag only — no Keycloak sync."""
        agency = await session.get(Application, application_id)
        if agency is None or not agency.is_agency:
            raise BadRequestError(message="Agency not found")
        agency.active = bool(active)
        await session.flush()
        return agency
