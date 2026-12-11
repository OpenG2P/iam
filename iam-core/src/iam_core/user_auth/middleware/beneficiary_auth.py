import logging

from fastapi import Request
from openg2p_fastapi_common.errors.http_exceptions import UnauthorizedError

from iam_core.models.enum import ApplicationType
from iam_core.services.beneficiary_profile_store import BeneficiaryProfileStore
from iam_core.user_auth.helpers.beneficiary_profile_helper import (
    fetch_esignet_userinfo,
    profile_from_userinfo,
)
from iam_core.user_auth.middleware.validate_and_refresh import ValidateAndRefreshTokenMiddleware

_logger = logging.getLogger(__name__)


class BeneficiaryAuthMiddleware(ValidateAndRefreshTokenMiddleware):
    """Validate the access token, then attach the beneficiary profile.

    Redis is keyed by the token ``sub``. When that entry is missing, userinfo
    is called and stored. ``request.state.beneficiary`` is the mapped profile,
    with ``individual_id`` renamed to ``foundational_id``.

    Use this in place of ``ValidateAndRefreshTokenMiddleware`` on the IAM
    beneficiary API and the registry beneficiary API.
    """

    def __init__(self, app, *, state_key: str = "beneficiary"):
        super().__init__(app, application_types=[ApplicationType.BENEFICIARY.value])
        self._profile_state_key = state_key
        self._store = BeneficiaryProfileStore()

    async def _load_profile(self, request: Request) -> None:
        auth = getattr(request.state, self._state_key, None)
        sub = getattr(auth, "sub", None)
        access_token = getattr(auth, "credentials", None)
        if not sub or not access_token:
            return

        profile = None
        try:
            profile = self._store.get(sub)
        except Exception:
            _logger.exception("Failed to read beneficiary profile for sub %s", sub)

        if profile is None:
            try:
                userinfo = await fetch_esignet_userinfo(access_token)
            except UnauthorizedError:
                raise
            except Exception as exc:
                _logger.exception("Userinfo fallback failed for sub %s", sub)
                raise UnauthorizedError("G2P-AUT-401", "Beneficiary profile is not available.") from exc
            if userinfo.get("sub") and userinfo.get("sub") != sub:
                raise UnauthorizedError("G2P-AUT-401", "Userinfo subject does not match the access token.")
            profile = profile_from_userinfo(userinfo)
            profile["sub"] = sub
            try:
                self._store.save(profile)
            except Exception:
                _logger.exception("Failed to store beneficiary profile for sub %s", sub)

        setattr(request.state, self._profile_state_key, profile)

    async def dispatch(self, request: Request, call_next):
        async def call_next_with_profile(request: Request):
            if getattr(request.state, self._state_key, None) is not None:
                await self._load_profile(request)
            return await call_next(request)

        return await super().dispatch(request, call_next_with_profile)
