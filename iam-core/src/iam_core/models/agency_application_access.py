from openg2p_fastapi_common.models import BaseORMModelWithTimes
from sqlalchemy import String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column


class AgencyApplicationAccess(BaseORMModelWithTimes):
    """Agent applications an agency is allowed to use. Mnemonics only, no foreign keys."""

    __tablename__ = "agency_application_access"
    __table_args__ = (UniqueConstraint("agency_mnemonic", "application_mnemonic"),)

    agency_mnemonic: Mapped[str] = mapped_column(String, nullable=False)
    application_mnemonic: Mapped[str] = mapped_column(String, nullable=False)
