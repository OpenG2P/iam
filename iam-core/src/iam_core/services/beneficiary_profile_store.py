import json

import httpx
from jose import jwt as jose_jwt
from openg2p_fastapi_common.errors.http_exceptions import UnauthorizedError
from openg2p_fastapi_common.service import BaseService

from iam_core.services.provider_repository import ProviderRepository
from iam_core.user_auth.config import Settings
from iam_core.user_auth.oidc_client import decode_userinfo_jwt

_config = Settings.get_config(strict=False)
REDIS_KEY_PREFIX = "bene_profile:"
_PROFILE_FIELDS = ("sub", "birthdate", "gender", "name", "phone_number", "foundational_id")


def _plain(value):
    """eSignet language lists become the English value; everything else passes through."""
    if isinstance(value, list):
        for item in value:
            if isinstance(item, dict) and item.get("language") == "eng" and item.get("value"):
                return item["value"]
        for item in value:
            if isinstance(item, dict) and item.get("value"):
                return item["value"]
        return None
    return value


async def fetch_esignet_userinfo(access_token: str) -> dict:
    """Call the provider userinfo endpoint and return the decoded claims."""
    claims = jose_jwt.get_unverified_claims(access_token)
    aud = claims.get("aud")
    client_id = aud[0] if isinstance(aud, list) else aud
    repository = ProviderRepository.get_component() or ProviderRepository()
    login_provider = await repository.get_by_client_id(client_id) if client_id else None
    if login_provider is None or not login_provider.userinfo_endpoint:
        raise UnauthorizedError("G2P-AUT-401", "Userinfo endpoint is not configured.")
    async with httpx.AsyncClient(verify=_config.auth_verify_ssl, timeout=10) as client:
        response = await client.get(
            login_provider.userinfo_endpoint,
            headers={"Authorization": f"Bearer {access_token}"},
        )
        response.raise_for_status()
    if response.headers.get("content-type", "").startswith("application/json"):
        body = response.json()
    else:
        body = decode_userinfo_jwt(response.text, login_provider.client_private_key)
    return body if isinstance(body, dict) else {}


def profile_from_userinfo(userinfo: dict) -> dict:
    """Copy the userinfo fields we keep and rename individual_id to foundational_id."""
    foundational_id = userinfo.get("individual_id")
    profile = {
        "sub": userinfo.get("sub"),
        "birthdate": _plain(userinfo.get("birthdate")),
        "gender": _plain(userinfo.get("gender")),
        "name": _plain(userinfo.get("name")),
        "phone_number": _plain(userinfo.get("phone_number")),
        "foundational_id": str(foundational_id) if foundational_id is not None else None,
    }
    return {key: profile[key] for key in _PROFILE_FIELDS}


class BeneficiaryProfileStore(BaseService):
    """Redis cache of the eSignet userinfo profile, keyed by the token sub."""

    def __init__(self, ttl_seconds: int | None = None, redis_url: str | None = None):
        super().__init__()
        self._ttl = ttl_seconds or getattr(_config, "auth_cookie_max_age", None) or 1800
        self._redis_url = (
            redis_url
            or getattr(_config, "auth_beneficiary_profile_redis_url", None)
            or getattr(_config, "auth_redis_url", "redis://localhost:6379/0")
        )
        self._client = None

    def _get_client(self):
        if self._client is None:
            import redis

            self._client = redis.from_url(
                self._redis_url,
                decode_responses=True,
            )
        return self._client

    def save(self, profile: dict) -> dict:
        sub = profile.get("sub")
        if not sub:
            raise ValueError("userinfo profile is missing sub")
        self._get_client().setex(f"{REDIS_KEY_PREFIX}{sub}", int(self._ttl), json.dumps(profile))
        return profile

    def get(self, sub: str | None) -> dict | None:
        if not sub:
            return None
        raw = self._get_client().get(f"{REDIS_KEY_PREFIX}{sub}")
        if raw is None:
            return None
        try:
            profile = json.loads(raw)
        except json.JSONDecodeError:
            return None
        return profile if isinstance(profile, dict) else None
