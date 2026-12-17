import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from app.models.membership import ROLES


class OrganizationOut(BaseModel):
    id: uuid.UUID
    name: str
    invite_code: str | None = None
    created_at: datetime
    member_count: int = 0
    document_count: int = 0


class MemberOut(BaseModel):
    membership_id: uuid.UUID
    user_id: uuid.UUID
    email: EmailStr
    full_name: str
    role: str
    created_at: datetime


class MemberCreateRequest(BaseModel):
    email: EmailStr
    role: str = Field(default="EMPLOYEE")

    @property
    def valid_role(self) -> bool:
        return self.role in ROLES


class MemberUpdateRequest(BaseModel):
    role: str = Field(min_length=1)

    @property
    def valid_role(self) -> bool:
        return self.role in ROLES
