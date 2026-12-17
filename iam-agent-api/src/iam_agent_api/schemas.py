from pydantic import BaseModel, Field


class CreateAgentBody(BaseModel):
    first_name: str
    last_name: str
    email: str
    roles: list[str] = []
    # Keycloak client id -> role mnemonics. agent-app holds AGC_/AGT_.
    # Registry agent applications hold their own roles.
    client_roles: dict[str, list[str]] | None = None


class AssignRolesBody(BaseModel):
    user_id: str
    roles: list[str] = []
    client_roles: dict[str, list[str]] | None = None


class ListUsersBody(BaseModel):
    current_page: int = Field(default=1, ge=1)
    page_size: int = Field(default=10, ge=1, le=100)


class AgentUserResponse(BaseModel):
    id: str
    email: str
    first_name: str
    last_name: str
    agency_id: str | None = None
    enabled: str
    sync_status: str
    roles: list[str] = []
    client_roles: dict[str, list[str]] = {}
    keycloak_user_id: str | None = None


class AgentUserListPagination(BaseModel):
    current_page: int
    page_size: int
    number_of_items: int
    number_of_pages: int


class AgentUserListResponse(BaseModel):
    agency_id: str
    users: list[AgentUserResponse]
    pagination: AgentUserListPagination


class CreateAgentResponse(BaseModel):
    id: str
    agency_id: str
    sync_status: str


class AgencyRoleItem(BaseModel):
    role_mnemonic: str
    sync_status: str | None = None


class AgencyRolesResponse(BaseModel):
    roles: list[AgencyRoleItem]


class AgencyPolicyItem(BaseModel):
    policy_id: str
    policy_mnemonic: str
    policy_description: str | None = None
    policy_target: str
    policy_type: str
    register_id: str | None = None
    register_subject: str | None = None
    policy_filter_expression: dict | None = None
    sync_status: str | None = None


class AgencyPoliciesResponse(BaseModel):
    policies: list[AgencyPolicyItem]


class AddAgentPolicyBody(BaseModel):
    policy_mnemonic: str
    policy_description: str | None = None
    policy_type: str = "ALLOW"
    policy_target: str = "ATTRIBUTE"
    register_id: str | None = None
    register_subject: str | None = None
    policy_filter_expression: dict | None = None
    registry_application_id: int | None = None
    registry_client_id: str | None = None


class RemoveAgentPolicyBody(BaseModel):
    policy_id: str


class AddAgentPolicyResponse(BaseModel):
    policy_id: str
    policy_mnemonic: str
    sync_status: str | None = None


class RemoveAgentPolicyResponse(BaseModel):
    policy_id: str


class AssignRolesResponse(BaseModel):
    user_id: str
    roles: list[str]


class AgencyResponse(BaseModel):
    agency_id: str
    name: str | None = None
    api_url: str | None = None


class RegistryApplicationItem(BaseModel):
    id: int
    application_mnemonic: str
    application_description: str | None = None
    api_url: str | None = None


class RegistryApplicationsResponse(BaseModel):
    items: list[RegistryApplicationItem] = []


class ApplicationRoleItem(BaseModel):
    role_mnemonic: str
    role_description: str | None = None


class ApplicationRolesItem(BaseModel):
    application_mnemonic: str
    application_description: str | None = None
    roles: list[ApplicationRoleItem] = []


class ApplicationRolesResponse(BaseModel):
    items: list[ApplicationRolesItem] = []


class ApplicationItem(BaseModel):
    id: int
    application_mnemonic: str
    user_type: str
    application_type: str
    application_description: str | None = None
    application_url: str | None = None
    api_url: str | None = None
    icon_base64: str | None = None
    order: int | None = None


class ApplicationsResponse(BaseModel):
    items: list[ApplicationItem] = []


class ListApplicationsBody(BaseModel):
    application_type: str | list[str] | None = None
