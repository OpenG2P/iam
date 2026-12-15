"""Cached lookup of whether an agency may use a registry application."""

from fastapi_cache.coder import PickleCoder
from fastapi_cache.decorator import cache
from openg2p_fastapi_common.context import get_async_session_maker
from sqlalchemy import select

from iam_core.models.agency_application_access import AgencyApplicationAccess
from iam_core.user_auth.config import Settings

_config = Settings.get_config(strict=False)


def _agency_access_key_builder(func, namespace: str, *args, **kwargs) -> str:
    call_args = kwargs.get("args") or ()
    call_kwargs = kwargs.get("kwargs") or {}
    agency_id = call_args[0] if call_args else call_kwargs.get("agency_id", "")
    application_mnemonic = call_args[1] if len(call_args) > 1 else call_kwargs.get("application_mnemonic", "")
    return f"{namespace}:agency_application_access:{agency_id}:{application_mnemonic}"


@cache(
    expire=_config.auth_permissions_cache_ttl_seconds,
    key_builder=_agency_access_key_builder,
    coder=PickleCoder,
)
async def agency_can_access_application(agency_id: str, application_mnemonic: str) -> bool:
    session_maker = get_async_session_maker()
    async with session_maker() as session:
        granted = await session.scalar(
            select(AgencyApplicationAccess.id).where(
                AgencyApplicationAccess.agency_mnemonic == agency_id,
                AgencyApplicationAccess.application_mnemonic == application_mnemonic,
                AgencyApplicationAccess.active.is_(True),
            )
        )
    return granted is not None
