from typing import Optional

from openg2p_fastapi_common.models import BaseORMModelWithTimes
from sqlalchemy import Boolean, Integer, String, Text, UniqueConstraint, and_
from sqlalchemy.orm import Mapped, mapped_column

from .enum import AGENT_USER_TYPES, REGISTRY_APPLICATION_TYPES, SyncStatus, UserType

# Staff / agent / bene registry mnemonics share a prefix and differ only by suffix.
STAFF_MNEMONIC_SUFFIX = "-staff"
AGENT_MNEMONIC_SUFFIX = "-agent"
BENE_MNEMONIC_SUFFIX = "-bene"


def agent_mnemonic_from_staff(staff_mnemonic: str | None) -> str | None:
    """Map a staff registry mnemonic such as farmer-registry-staff to farmer-registry-agent."""
    mnemonic = (staff_mnemonic or "").strip()
    if not mnemonic.endswith(STAFF_MNEMONIC_SUFFIX):
        return None
    prefix = mnemonic[: -len(STAFF_MNEMONIC_SUFFIX)]
    if not prefix:
        return None
    return f"{prefix}{AGENT_MNEMONIC_SUFFIX}"


class Application(BaseORMModelWithTimes):
    __tablename__ = "applications"
    __table_args__ = (
        UniqueConstraint("application_mnemonic", "user_type", name="uq_applications_mnemonic_user_type"),
    )

    application_mnemonic: Mapped[str] = mapped_column(String, nullable=False)
    # Audience: staff, agent, or bene.
    user_type: Mapped[str] = mapped_column(
        String,
        nullable=False,
        default=UserType.staff.value,
        server_default=UserType.staff.value,
    )
    # Product: SPA-Registry, IB-Registry, Domain-Registry, PBMS, Bridge.
    # Empty for staff portal tiles that are not one of those products.
    application_type: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    application_description: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    icon_base64: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    width: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    # UI URL.
    application_url: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    # API URL. Staff and agent each call the application that matches their user type.
    api_url: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    order: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    # True for rows pushed in by an application (e.g. a registry self-registering
    # via the API), False for rows seeded from the bundled dataset. Used so the
    # seed loader never overwrites self-registered rows.
    is_self_registered: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    # Agency rows (agent user type, no product) get a Keycloak client and a group.
    client_status: Mapped[str] = mapped_column(
        String, nullable=False, default=SyncStatus.SYNCED.value, server_default=SyncStatus.SYNCED.value
    )
    client_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    group_status: Mapped[str] = mapped_column(
        String, nullable=False, default=SyncStatus.SYNCED.value, server_default=SyncStatus.SYNCED.value
    )
    group_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    @property
    def is_agency(self) -> bool:
        return self.user_type in AGENT_USER_TYPES and not self.is_registry

    @property
    def is_registry(self) -> bool:
        return self.application_type in REGISTRY_APPLICATION_TYPES if self.application_type else False


def agency_row():
    """Agent audiences that are not registry products."""
    return and_(
        Application.user_type.in_(tuple(AGENT_USER_TYPES)),
        Application.application_type.notin_(tuple(REGISTRY_APPLICATION_TYPES)),
    )


def registry_row():
    return Application.application_type.in_(tuple(REGISTRY_APPLICATION_TYPES))


def agent_registry_row():
    """Agent applications whose product name contains Registry."""
    return and_(
        Application.user_type.in_(tuple(AGENT_USER_TYPES)),
        registry_row(),
    )


def staff_registry_row():
    return and_(
        Application.user_type == UserType.staff.value,
        registry_row(),
    )
