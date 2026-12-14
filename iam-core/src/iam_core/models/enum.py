from enum import StrEnum


class DataPolicyTypeEnum(StrEnum):
    ALLOW = "ALLOW"
    DISALLOW = "DISALLOW"


class PolicyTargetEnum(StrEnum):
    REGISTER_RECORD = "REGISTER_RECORD"
    GEO = "GEO"
    ATTRIBUTE = "ATTRIBUTE"


class UserType(StrEnum):
    """Whose landing page lists the application."""

    staff = "staff"
    agent = "agent"
    bene = "bene"


class ApplicationType(StrEnum):
    """What kind of application it is."""

    SPA_Registry = "SPA-Registry"
    IB_Registry = "IB-Registry"
    Domain_Registry = "Domain-Registry"
    PBMS = "PBMS"
    Bridge = "Bridge"


# Keycloak realm names stored on users. Distinct from UserType.
class Realm(StrEnum):
    STAFF = "STAFF"
    AGENT = "AGENT"
    BENEFICIARY = "BENEFICIARY"


AGENT_USER_TYPES = frozenset({UserType.agent.value})
REGISTRY_APPLICATION_TYPES = frozenset(
    {
        ApplicationType.SPA_Registry.value,
        ApplicationType.IB_Registry.value,
        ApplicationType.Domain_Registry.value,
    }
)


class SyncStatus(StrEnum):
    PENDING = "PENDING"
    SYNCING = "SYNCING"
    SYNCED = "SYNCED"
    FAILED = "FAILED"


class SyncAction(StrEnum):
    CREATE = "CREATE"
    DELETE = "DELETE"
    UPDATE_ROLES = "UPDATE_ROLES"
