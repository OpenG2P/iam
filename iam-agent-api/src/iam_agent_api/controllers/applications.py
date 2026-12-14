"""Applications listed on the agent landing page."""

from fastapi import Request
from openg2p_fastapi_common.context import get_async_session_maker
from openg2p_fastapi_common.controller import BaseController
from openg2p_fastapi_common.errors.http_exceptions import BadRequestError
from sqlalchemy import select

from iam_core.models.application import Application
from iam_core.models.enum import ApplicationType, UserType
from iam_core.user_auth.decorators import requires_auth

from ..schemas import ApplicationItem, ApplicationsResponse, ListApplicationsBody


class ApplicationsController(BaseController):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.router.prefix = "/applications"
        self.router.tags += ["applications"]
        self.router.add_api_route("", self.list_applications, methods=["POST"])

    @requires_auth
    async def list_applications(
        self, request: Request, body: ListApplicationsBody | None = None
    ) -> ApplicationsResponse:
        product_types = _application_types(None if body is None else body.application_type)
        session_maker = get_async_session_maker()
        async with session_maker() as session:
            stmt = select(Application).where(
                Application.user_type == UserType.agent.value,
                Application.active.is_(True),
            )
            if product_types:
                stmt = stmt.where(Application.application_type.in_(product_types))
            apps = (
                await session.scalars(
                    stmt.order_by(Application.order.asc().nullslast(), Application.id.asc())
                )
            ).all()
        return ApplicationsResponse(items=[_item(app) for app in apps])


def _application_types(value: str | list[str] | None) -> list[str]:
    if value is None:
        return []
    items = [value] if isinstance(value, str) else list(value)
    cleaned = [item.strip() for item in items if item and item.strip()]
    allowed = {item.value for item in ApplicationType}
    unknown = [item for item in cleaned if item not in allowed]
    if unknown:
        raise BadRequestError(
            message="application_type must be SPA-Registry, IB-Registry, Domain-Registry, PBMS, or Bridge"
        )
    return cleaned


def _item(app: Application) -> ApplicationItem:
    return ApplicationItem(
        id=app.id,
        application_mnemonic=app.application_mnemonic,
        user_type=app.user_type,
        application_type=app.application_type,
        application_description=app.application_description,
        application_url=app.application_url,
        api_url=app.api_url,
        icon_base64=app.icon_base64,
        order=app.order,
    )
