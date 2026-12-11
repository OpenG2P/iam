from fastapi import Request
from fastapi.responses import RedirectResponse
from openg2p_fastapi_common.controller import BaseController
from openg2p_fastapi_common.errors.http_exceptions import UnauthorizedError
from iam_core.schemas import LoginProviderHttpResponse, StartAuthTransactionResponse
from iam_core.services import AuthService
from iam_core.services.provider_repository import ProviderRepository
from iam_core.user_auth.decorators import requires_auth
from iam_core.user_auth.helpers import clear_auth_cookies, set_auth_cookies


class AuthController(BaseController):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.router.prefix += "/auth"
        self.router.tags += ["auth"]
        self.auth_service = AuthService()

        self.router.add_api_route("/get_user_profile", self.get_user_profile, methods=["GET"])
        self.router.add_api_route("/logout", self.logout, methods=["GET"])
        self.router.add_api_route(
            "/get_login_providers",
            self.get_login_providers,
            responses={200: {"model": LoginProviderHttpResponse}},
            methods=["GET"],
        )
        self.router.add_api_route(
            "/start_authentication_transaction",
            self.start_authentication_transaction,
            responses={200: {"model": StartAuthTransactionResponse}},
            methods=["POST"],
        )
        self.router.add_api_route(
            "/get_login_provider_redirect/{id}",
            self.get_login_provider_redirect,
            methods=["GET"],
        )
        self.router.add_api_route("/callback", self.oauth_callback, methods=["GET"])

    @requires_auth
    async def get_user_profile(self, request: Request):
        profile = getattr(request.state, "beneficiary", None)
        if not profile:
            raise UnauthorizedError("G2P-AUT-401", "Beneficiary profile is not available.")
        return profile

    async def logout(self, request: Request) -> RedirectResponse:
        repository = ProviderRepository.get_component() or ProviderRepository()
        login_provider = await repository.get_by_client_id("iam-bene-portal")
        redirect_uri = getattr(login_provider, "default_redirect_uri", None) or "/docs"
        response = RedirectResponse(url=redirect_uri)
        clear_auth_cookies(response)
        return response

    async def get_login_providers(self):
        return await self.auth_service.get_login_providers()

    async def start_authentication_transaction(self, id: int, redirect_uri: str = "/"):
        return await self.auth_service.start_authentication_transaction(
            provider_id=id,
            redirect_uri=redirect_uri,
        )

    async def get_login_provider_redirect(self, id: int, redirect_uri: str = "/"):
        response = await self.auth_service.start_authentication_transaction(
            provider_id=id,
            redirect_uri=redirect_uri,
        )
        return RedirectResponse(response.redirectUrl)

    async def oauth_callback(self, request: Request):
        result = await self.auth_service.complete_authentication_transaction(
            state_value=request.query_params.get("state"),
            code=request.query_params.get("code"),
        )
        token_response = result["token_response"]
        redirect_uri = result["redirect_uri"]
        refresh_token = self.auth_service.store_refresh_token(
            token_response=token_response,
            login_provider=result.get("login_provider"),
        )
        session_id = refresh_token.session_id if refresh_token else None
        response = RedirectResponse(redirect_uri)
        set_auth_cookies(response, token_response, session_id=session_id)
        return response
