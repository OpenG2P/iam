import json

from openg2p_fastapi_common.service import BaseService

from iam_core.user_auth.config import Settings

_config = Settings.get_config(strict=False)
REDIS_KEY_PREFIX = "bene_profile:"


class BeneficiaryProfileStore(BaseService):
    """Redis cache of the eSignet userinfo profile, keyed by the token sub."""

    def __init__(self, ttl_seconds: int | None = None, redis_url: str | None = None):
        super().__init__()
        self._ttl = ttl_seconds or getattr(_config, "auth_cookie_max_age", None) or 1800
        self._redis_url = redis_url or _config.auth_beneficiary_profile_redis_url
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
