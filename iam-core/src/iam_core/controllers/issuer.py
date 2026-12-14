from openg2p_fastapi_common.controller import BaseController

from iam_core.schemas.login_provider import LoginProviderByIssuerResponse
from iam_core.services import AuthService


class IdentityProviderController(BaseController):
    def __init__(self, user_type: str | list[str], **kwargs):
        super().__init__(**kwargs)
        self.user_types = [user_type] if isinstance(user_type, str) else list(user_type)
        self.router.prefix += "/identity-providers"
        self.router.tags += ["/identity-providers"]
        self.auth_service = AuthService()
        self.router.add_api_route(
            "/get_provider_by_issuer",
            self.get_provider_by_issuer,
            methods=["GET"],
        )

    async def get_provider_by_issuer(self, issuer: str) -> LoginProviderByIssuerResponse:
        provider = await self.auth_service.get_provider_by_issuer(issuer, self.user_types)
        return LoginProviderByIssuerResponse(**provider)
