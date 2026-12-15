"""Validate an agent token.

Use this in place of ``ValidateAndRefreshTokenMiddleware`` on the IAM agent API
and any agent registry. A registry passes ``iam_api_url`` and its own
``application_mnemonic`` so each request checks that the agency was granted
that application. IAM only validates the token and stores the agency id.
"""

import httpx
from fastapi import Request
from fastapi_cache.coder import PickleCoder
from fastapi_cache.decorator import cache
from jose import jwt
from openg2p_fastapi_common.errors.http_exceptions import ForbiddenError

from iam_core.models.enum import UserType
from iam_core.user_auth.config import Settings as AuthSettings
from iam_core.user_auth.helpers.claims_helper import AGENCY_ID_STATE_KEY, agency_id_from_groups
from iam_core.user_auth.middleware.validate_and_refresh import ValidateAndRefreshTokenMiddleware

_auth = AuthSettings.get_config(strict=False)


def _agency_access_http_key(func, namespace: str, *args, **kwargs) -> str:
    call_args = kwargs.get("args") or ()
    call_kwargs = kwargs.get("kwargs") or {}
    agency_id = call_args[0] if call_args else call_kwargs.get("agency_id", "")
    application_mnemonic = call_args[1] if len(call_args) > 1 else call_kwargs.get("application_mnemonic", "")
    iam_api_url = call_args[2] if len(call_args) > 2 else call_kwargs.get("iam_api_url", "")
    return f"{namespace}:agency_application_access_http:{iam_api_url}:{agency_id}:{application_mnemonic}"


@cache(
    expire=_auth.auth_permissions_cache_ttl_seconds,
    key_builder=_agency_access_http_key,
    coder=PickleCoder,
)
async def _cached_agency_access(agency_id: str, application_mnemonic: str, iam_api_url: str) -> bool:
    url = f"{iam_api_url.rstrip('/')}/agencies/application-access"
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.post(
            url,
            json={"agency_id": agency_id, "application_mnemonic": application_mnemonic},
        )
    if response.status_code >= 500:
        response.raise_for_status()
    return response.status_code < 400


class AgentAuthMiddleware(ValidateAndRefreshTokenMiddleware):
    """Accept only an agent portal login, then check agency application access."""

    def __init__(
        self,
        app,
        *,
        application_mnemonic: str | None = None,
        iam_api_url: str | None = None,
        **kwargs,
    ):
        super().__init__(app, user_types=[UserType.agent.value], **kwargs)
        self._application_mnemonic = (application_mnemonic or "").strip() or None
        self._iam_api_url = (iam_api_url or "").strip() or None

    async def _authenticate_with_refresh(self, request: Request):
        principal, refreshed_tokens = await super()._authenticate_with_refresh(request)
        claims = jwt.get_unverified_claims(principal.credentials)
        agency_id = agency_id_from_groups(claims.get("groups"))
        setattr(request.state, AGENCY_ID_STATE_KEY, agency_id)
        if self._iam_api_url and self._application_mnemonic:
            await self._ensure_via_api(agency_id)
        return principal, refreshed_tokens

    async def _ensure_via_api(self, agency_id: str | None) -> None:
        if not agency_id:
            raise ForbiddenError(message="Agency group is missing from the token")
        try:
            allowed = await _cached_agency_access(agency_id, self._application_mnemonic, self._iam_api_url)
        except httpx.HTTPError as exc:
            raise ForbiddenError(message="Could not verify agency application access") from exc
        if not allowed:
            raise ForbiddenError(message=f"Agency is not allowed to access {self._application_mnemonic}")
