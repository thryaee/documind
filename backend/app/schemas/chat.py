import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class CitationOut(BaseModel):
    document_id: uuid.UUID
    document_name: str
    page_number: int
    excerpt: str


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    conversation_id: uuid.UUID | None = None


class AskResponse(BaseModel):
    conversation_id: uuid.UUID
    answer: str
    citations: list[CitationOut]
    ai_configured: bool


class MessageOut(BaseModel):
    id: uuid.UUID
    role: str
    content: str
    citations: list[dict] | None = None
    created_at: datetime


class ConversationOut(BaseModel):
    id: uuid.UUID
    title: str
    created_at: datetime
    updated_at: datetime
    message_count: int = 0


class ConversationDetailOut(ConversationOut):
    messages: list[MessageOut] = []
