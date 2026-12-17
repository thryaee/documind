import uuid
from datetime import datetime

from pydantic import BaseModel


class AuditLogOut(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID | None = None
    user_id: uuid.UUID | None = None
    user_email: str | None = None
    event_type: str
    resource_type: str | None = None
    resource_id: str | None = None
    detail: str | None = None
    created_at: datetime
