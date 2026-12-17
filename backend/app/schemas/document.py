import uuid
from datetime import datetime

from pydantic import BaseModel

from app.models.permission import PERM_LEVELS


class DocumentOut(BaseModel):
    id: uuid.UUID
    filename: str
    status: str
    page_count: int
    chunk_count: int
    size_bytes: int
    owner_email: str
    created_at: datetime
    updated_at: datetime
    error_message: str | None = None


class PermissionOut(BaseModel):
    id: uuid.UUID
    level: str
    role: str | None = None
    user_id: uuid.UUID | None = None
    user_email: str | None = None


class DocumentDetailOut(DocumentOut):
    organization_id: uuid.UUID
    permissions: list[PermissionOut] = []


class PermissionItem(BaseModel):
    level: str
    role: str | None = None
    user_id: uuid.UUID | None = None

    @property
    def valid_level(self) -> bool:
        return self.level in PERM_LEVELS


class PermissionSetRequest(BaseModel):
    permissions: list[PermissionItem]


class ChunkOut(BaseModel):
    id: uuid.UUID
    page_number: int
    chunk_index: int
    content: str


class DocumentStats(BaseModel):
    total_documents: int
    processed_documents: int
    processing_documents: int
    failed_documents: int
    total_members: int
