"""Agency-to-application grant lookup used by agent registries."""

from openg2p_fastapi_common.controller import BaseController
from openg2p_fastapi_common.errors.http_exceptions import ForbiddenError

from iam_core.helpers.agency_access import agency_can_access_application
from iam_core.schemas.access import (
    AgencyApplicationAccessRequest,
    AgencyApplicationAccessResponse,
)


class AgencyAccessController(BaseController):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.router.tags += ["access"]
        self.router.add_api_route(
            "/agencies/application-access",
            self.agency_application_access,
            methods=["POST"],
        )

    async def agency_application_access(
        self, body: AgencyApplicationAccessRequest
    ) -> AgencyApplicationAccessResponse:
        """Whether this agency was granted the registry application."""
        agency_id = body.agency_id.strip()
        application_mnemonic = body.application_mnemonic.strip()
        if not agency_id or not application_mnemonic:
            raise ForbiddenError(message="Agency is not allowed to access this application")
        if not await agency_can_access_application(agency_id, application_mnemonic):
            raise ForbiddenError(message=f"Agency is not allowed to access {application_mnemonic}")
        return AgencyApplicationAccessResponse(allowed=True)
