from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_auth_context
from app.core.ids import parse_uuid
from app.db.session import get_db
from app.models import ChatMessage, Conversation, ROLE_ADMIN
from app.schemas.chat import (
    AskRequest,
    AskResponse,
    ConversationDetailOut,
    ConversationOut,
    MessageOut,
)
from app.schemas.common import MessageResponse
from app.services import rag_service

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/ask", response_model=AskResponse)
def ask(payload: AskRequest, context=Depends(get_auth_context), db: Session = Depends(get_db)):
    user, membership = context
    return rag_service.ask(
        db,
        user=user,
        membership=membership,
        question=payload.question,
        conversation_id=payload.conversation_id,
    )


@router.get("/conversations", response_model=list[ConversationOut])
def list_conversations(
    scope: str | None = None,
    context=Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    user, membership = context
    stmt = (
        select(Conversation)
        .options(selectinload(Conversation.messages))
        .where(Conversation.organization_id == membership.organization_id)
        .order_by(Conversation.updated_at.desc())
    )
    if not (scope == "org" and membership.role == ROLE_ADMIN):
        stmt = stmt.where(Conversation.user_id == user.id)
    rows = db.scalars(stmt).all()
    return [
        ConversationOut(
            id=row.id,
            title=row.title,
            created_at=row.created_at,
            updated_at=row.updated_at,
            message_count=len(row.messages),
        )
        for row in rows
    ]


def _get_conversation_or_404(db: Session, conversation_id, membership) -> Conversation:
    convo = rag_service.get_conversation(db, conversation_id)
    if convo is None or convo.organization_id != membership.organization_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found")
    if convo.user_id != membership.user_id and membership.role != ROLE_ADMIN:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found")
    return convo


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailOut)
def get_conversation(
    conversation_id,
    context=Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    _, membership = context
    convo = _get_conversation_or_404(db, conversation_id, membership)
    messages = db.scalars(
        select(ChatMessage)
        .where(ChatMessage.conversation_id == convo.id)
        .order_by(ChatMessage.created_at, ChatMessage.id)
    ).all()
    return ConversationDetailOut(
        id=convo.id,
        title=convo.title,
        created_at=convo.created_at,
        updated_at=convo.updated_at,
        message_count=len(messages),
        messages=[
            MessageOut(
                id=m.id,
                role=m.role,
                content=m.content,
                citations=m.citations,
                created_at=m.created_at,
            )
            for m in messages
        ],
    )


@router.delete("/conversations/{conversation_id}", response_model=MessageResponse)
def delete_conversation(
    conversation_id,
    context=Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    _, membership = context
    convo = _get_conversation_or_404(db, conversation_id, membership)
    db.delete(convo)
    db.commit()
    return {"message": "Conversation deleted"}
