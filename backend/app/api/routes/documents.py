from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_auth_context
from app.core.ids import parse_uuid
from app.db.session import get_db
from app.models import Document, DocumentChunk, ROLE_ADMIN
from app.schemas.chat import CitationOut  # noqa: F401  (kept for API docs symmetry)
from app.schemas.common import MessageResponse
from app.schemas.document import (
    ChunkOut,
    DocumentDetailOut,
    DocumentOut,
    DocumentStats,
    PermissionOut,
    PermissionSetRequest,
)
from app.services import audit_service, document_service, permission_service

router = APIRouter(prefix="/documents", tags=["documents"])


def _serialize(doc: Document) -> dict:
    return {
        "id": doc.id,
        "filename": doc.filename,
        "status": doc.status,
        "page_count": doc.page_count,
        "chunk_count": doc.chunk_count,
        "size_bytes": doc.size_bytes,
        "owner_email": doc.owner.email if doc.owner else "",
        "created_at": doc.created_at,
        "updated_at": doc.updated_at,
        "error_message": doc.error_message,
    }


def _get_doc_or_404(db: Session, document_id) -> Document:
    doc = document_service.get_document(db, document_id)
    if doc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found")
    return doc

@router.post("/upload", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    context=Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    user, membership = context
    permission_service.assert_can_upload(membership)
    try:
        data = file.file.read()
    except OSError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Could not read uploaded file") from exc
    doc = document_service.create_document(
        db,
        org_id=membership.organization_id,
        owner_user_id=user.id,
        filename=file.filename or "upload.pdf",
        data=data,
    )
    background_tasks.add_task(document_service.process_document, doc.id)
    return _serialize(doc)


@router.get("", response_model=list[DocumentOut])
def list_documents(
    q: str | None = None,
    doc_status: str | None = None,
    context=Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    _, membership = context
    visible = (
        None
        if membership.role == ROLE_ADMIN
        else permission_service.permitted_document_ids(db, membership)
    )
    docs = document_service.list_documents(
        db, membership, visible_ids=visible, q=q, doc_status=doc_status
    )
    return [_serialize(doc) for doc in docs]


@router.get("/stats")
def document_stats(
    context=Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> DocumentStats:
    _, membership = context
    return document_service.organization_stats(db, membership.organization_id)


@router.get("/{document_id}", response_model=DocumentDetailOut)
def get_document(
    document_id,
    context=Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    user, membership = context
    doc = _get_doc_or_404(db, document_id)
    permission_service.assert_can_view(db, doc, membership)
    audit_service.log(
        db,
        "document.view",
        organization_id=membership.organization_id,
        user_id=user.id,
        resource_type="document",
        resource_id=doc.id,
        detail=doc.filename[:200],
    )
    db.commit()
    payload = _serialize(doc)
    payload["organization_id"] = doc.organization_id
    payload["permissions"] = document_service.document_permissions_payload(db, doc)
    return payload


@router.delete("/{document_id}", response_model=MessageResponse)
def delete_document(
    document_id,
    context=Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    _, membership = context
    doc = _get_doc_or_404(db, document_id)
    permission_service.assert_can_delete(doc, membership)
    document_service.delete_document(db, doc, membership)
    return {"message": "Document deleted"}


@router.get("/{document_id}/permissions", response_model=list[PermissionOut])
def get_permissions(
    document_id,
    context=Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    _, membership = context
    doc = _get_doc_or_404(db, document_id)
    permission_service.assert_can_view(db, doc, membership)
    return document_service.document_permissions_payload(db, doc)


@router.put("/{document_id}/permissions", response_model=list[PermissionOut])
def set_permissions(
    document_id,
    payload: PermissionSetRequest,
    context=Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    user, membership = context
    doc = _get_doc_or_404(db, document_id)
    # Only admins may change permissions; replace_permissions re-verifies org scope.
    permission_service.replace_permissions(db, doc, payload.permissions, membership)
    audit_service.log(
        db,
        "document.permission_update",
        organization_id=membership.organization_id,
        user_id=user.id,
        resource_type="document",
        resource_id=doc.id,
        detail=doc.filename[:200],
    )
    db.commit()
    return document_service.document_permissions_payload(db, doc)


@router.get("/{document_id}/chunks", response_model=list[ChunkOut])
def list_chunks(
    document_id,
    page_number: int | None = None,
    context=Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    _, membership = context
    doc = _get_doc_or_404(db, document_id)
    permission_service.assert_can_view(db, doc, membership)
    stmt = (
        select(DocumentChunk)
        .where(DocumentChunk.document_id == doc.id)
        .order_by(DocumentChunk.page_number, DocumentChunk.chunk_index)
    )
    if page_number:
        stmt = stmt.where(DocumentChunk.page_number == page_number)
    chunks = db.scalars(stmt).all()
    return [
        ChunkOut(
            id=chunk.id,
            page_number=chunk.page_number,
            chunk_index=chunk.chunk_index,
            content=chunk.content,
        )
        for chunk in chunks
    ]
