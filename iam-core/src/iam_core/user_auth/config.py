from typing import Literal

from openg2p_fastapi_common.config import Settings as BaseSettings
from pydantic import BaseModel
from pydantic_settings import SettingsConfigDict

from .. import __version__


class ApiAuthSettings(BaseModel):
    enabled: bool = False
    claim_name: str | None = None
    claim_values: list[str] | None = None
    id_token_verify_at_hash: bool | None = None
    validation_mode: Literal["jwt", "introspection", "hybrid"] = "jwt"
    introspection_endpoint: str | None = None


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="common_", env_file=".env", extra="allow", env_nested_delimiter="__"
    )

    openapi_title: str = "OpenG2P IAM Service"
    openapi_version: str = __version__

    auth_enabled: bool = True
    csrf_enabled: bool = True

    # Whether to verify SSL certificates for authentication requests
    # Set to False for self-signed certificates or when using a proxy
    auth_verify_ssl: bool = True

    auth_cookie_max_age: int | None = None
    auth_cookie_set_expires: bool = False
    auth_cookie_domain: str | None = None
    # Prefix for every auth cookie name (see AuthCookieName.cookie_name).
    # Portals that share a parent auth_cookie_domain MUST NOT share cookie
    # names: the browser sends every matching cookie to all of them, so a
    # session on one silently overwrites and is replayed against the other.
    # Empty keeps the historical unprefixed names.
    auth_cookie_prefix: str = ""
    auth_cookie_path: str = "/"
    auth_cookie_httponly: bool = True
    auth_cookie_secure: bool = True

    auth_transaction_store_backend: Literal["memory", "redis"] = "memory"
    auth_redis_url: str = "redis://localhost:6379/0"
    # Beneficiary profile cache. Its own Redis
    auth_beneficiary_profile_redis_url: str | None = None
    auth_refresh_token_ttl_seconds: int = 1800

    auth_default_id_token_verify_at_hash: bool = True

    # e.g. http://localhost:8000/api/v1/iam-staff
    auth_provider_api_url: str | None = None
    keycloak_client_id: str | None = None
    # Confidential-client secret for authorization-code exchange and refresh
    # when the login-provider row (or the public provider API) has none.
    # Each service's env prefix applies, e.g. IAM_STAFF_AUTH_OIDC_CLIENT_SECRET.
    auth_oidc_client_id: str | None = None
    auth_oidc_client_secret: str | None = None

    # Client-side cache for role→permissions resolution (ResolvePermissionMiddleware).
    # Same roles share one entry across users; short TTL so IAM role mapping changes propagate.
    auth_permissions_cache_ttl_seconds: int = 60

    # Process-wide caches for IdP discovery (OidcClient / JWKS).
    # ContextVar cannot be used here — it is request-scoped and would refetch every call.
    auth_oidc_metadata_cache_ttl_seconds: int = 60 * 5
    auth_jwks_cache_ttl_seconds: int = 60 * 5
