import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

PERM_ORG = "org"
PERM_ROLE = "role"
PERM_USER = "user"
PERM_LEVELS = (PERM_ORG, PERM_ROLE, PERM_USER)


class DocumentPermission(Base):
    """Document level access grant.

    Levels:
      - ``org``  : every member of the organization can read the document.
      - ``role`` : members holding ``role`` (ADMIN/MANAGER/EMPLOYEE) can read it.
      - ``user`` : only the referenced user can read it.

    Precedence: grants are additive (any matching grant grants access). ADMIN
    members and the document owner always have access regardless of rows.
    When no permission rows exist the document is readable only by admins and
    its owner.
    """

    __tablename__ = "document_permissions"
    __mapper_args__ = {"confirm_deleted_rows": False}
    __table_args__ = (
        CheckConstraint("level IN ('org','role','user')", name="level_values"),
        UniqueConstraint(
            "document_id", "level", "role", "user_id", name="uq_permission_doc_level_value"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True, nullable=False
    )
    level: Mapped[str] = mapped_column(String(8), nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    document = relationship("Document", back_populates="permissions")
