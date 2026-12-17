import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

EV_LOGIN = "user.login"
EV_REGISTER = "user.register"
EV_ORG_CREATED = "organization.created"
EV_DOC_UPLOAD = "document.upload"
EV_DOC_DELETE = "document.delete"
EV_DOC_VIEW = "document.view"
EV_DOC_PROCESS_FAILED = "document.process_failed"
EV_PERM_UPDATE = "document.permission_update"
EV_MEMBER_ADDED = "member.added"
EV_MEMBER_ROLE_CHANGED = "member.role_changed"
EV_QUESTION_ASKED = "chat.question"


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("organizations.id", ondelete="SET NULL"), index=True, nullable=True
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True
    )
    event_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    resource_type: Mapped[str] = mapped_column(String(32), nullable=True)
    resource_id: Mapped[str] = mapped_column(String(64), nullable=True)
    detail: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True, nullable=False
    )
