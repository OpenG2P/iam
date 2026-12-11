import httpx
from jose import jwt as jose_jwt
from openg2p_fastapi_common.errors.http_exceptions import UnauthorizedError

from iam_core.services.provider_repository import ProviderRepository
from iam_core.user_auth.config import Settings
from iam_core.user_auth.oidc_client import decode_userinfo_jwt

_config = Settings.get_config(strict=False)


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
    """Keep the userinfo claims and rename individual_id to foundational_id."""
    profile = {key: _plain(value) for key, value in userinfo.items()}
    if "individual_id" in profile:
        profile["foundational_id"] = (
            str(profile["individual_id"]) if profile["individual_id"] is not None else None
        )
        del profile["individual_id"]
    return profile
