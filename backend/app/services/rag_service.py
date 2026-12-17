"""RAG orchestration: question -> embedding -> permission-aware retrieval -> LLM."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ROLE_ADMIN, ChatMessage, Conversation, OrganizationMembership, User
from app.core.ids import parse_uuid
from app.services import (
    audit_service,
    embedding_service,
    llm_service,
    permission_service,
    retrieval_service,
)

NO_CONTEXT_ANSWER = "I couldn't find sufficient information in the documents you have access to."
NOT_CONFIGURED_ANSWER = (
    "DocuMind's AI answer generation is not configured yet. Set LLM_PROVIDER and "
    "LLM_API_KEY (see .env.example) to enable generated answers. Retrieval is "
    "working and the most relevant permitted excerpts are attached as citations below."
)


def get_conversation(db: Session, conversation_id) -> Conversation | None:
    conversation_id = parse_uuid(conversation_id)
    if conversation_id is None:
        return None
    return db.scalar(select(Conversation).where(Conversation.id == conversation_id))


def _resolve_conversation(
    db: Session,
    membership: OrganizationMembership,
    user: User,
    conversation_id: uuid.UUID | None,
    question: str,
) -> Conversation:
    if conversation_id is not None:
        convo = get_conversation(db, conversation_id)
        # Cross-tenant or foreign conversations are hidden with 404.
        if convo is None or convo.organization_id != membership.organization_id:
            raise_permission()
        if convo.user_id != user.id and membership.role != ROLE_ADMIN:
            raise_permission()
        return convo
    title = question.strip()[:60] or "New conversation"
    convo = Conversation(
        organization_id=membership.organization_id,
        user_id=user.id,
        title=title,
    )
    db.add(convo)
    db.flush()
    return convo


def raise_permission():
    from fastapi import HTTPException

    raise HTTPException(404, "Conversation not found")


def ask(
    db: Session,
    *,
    user: User,
    membership: OrganizationMembership,
    question: str,
    conversation_id: uuid.UUID | None,
) -> dict:
    convo = _resolve_conversation(db, membership, user, conversation_id, question)
    db.add(ChatMessage(conversation_id=convo.id, role="user", content=question))

    query_embedding = embedding_service.embed_question(question)
    permitted_ids = permission_service.permitted_document_ids(db, membership)
    results = retrieval_service.search(
        db, membership.organization_id, permitted_ids, query_embedding
    )

    citations = [
        {
            "document_id": str(row["document_id"]),
            "document_name": row["document_name"],
            "page_number": row["page_number"],
            "excerpt": row["content"][:300],
        }
        for row in results
    ]

    if not results:
        answer = NO_CONTEXT_ANSWER
    else:
        answer = None
        try:
            answer = llm_service.generate_answer(
                question,
                [
                    {
                        "document_name": row["document_name"],
                        "page_number": row["page_number"],
                        "content": row["content"],
                    }
                    for row in results
                ],
            )
        except llm_service.LLMError as exc:
            answer = (
                "The configured AI provider failed while generating the answer. "
                "The retrieved document excerpts are attached as citations below. "
                f"Provider error: {str(exc)[:200]}"
            )
        if answer is None:
            answer = NOT_CONFIGURED_ANSWER

    db.add(
        ChatMessage(
            conversation_id=convo.id,
            role="assistant",
            content=answer,
            citations=citations if citations else None,
        )
    )
    audit_service.log(
        db,
        "chat.question",
        organization_id=membership.organization_id,
        user_id=user.id,
        resource_type="conversation",
        resource_id=convo.id,
        detail=question[:200],
    )
    db.commit()
    return {
        "conversation_id": convo.id,
        "answer": answer,
        "citations": citations,
        "ai_configured": llm_service.is_configured(),
    }
