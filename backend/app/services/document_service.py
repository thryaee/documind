"""Document lifecycle: upload, processing pipeline, listing, deletion."""

import traceback
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.ids import parse_uuid
from app.db.session import SessionLocal
from app.models import (
    Document,
    DocumentChunk,
    DocumentPermission,
    OrganizationMembership,
    User,
    DOC_COMPLETED,
    DOC_FAILED,
    DOC_PENDING,
    DOC_PROCESSING,
)
from app.services import audit_service, embedding_service, pdf_service
from app.utils import storage


def create_document(
    db: Session,
    *,
    org_id: uuid.UUID,
    owner_user_id: uuid.UUID,
    filename: str,
    data: bytes,
) -> Document:
    storage.validate_pdf(data)
    stored_name = storage.save_bytes(data)
    doc = Document(
        organization_id=org_id,
        owner_user_id=owner_user_id,
        filename=filename[:300],
        stored_filename=stored_name,
        status=DOC_PENDING,
        size_bytes=len(data),
    )
    db.add(doc)
    db.flush()
    audit_service.log(
        db,
        "document.upload",
        organization_id=org_id,
        user_id=owner_user_id,
        resource_type="document",
        resource_id=doc.id,
        detail=filename[:200],
    )
    db.commit()
    db.refresh(doc)
    return doc


def process_document(document_id: uuid.UUID) -> None:
    """Background pipeline: extract -> chunk -> embed -> store -> mark complete.

    Uses its own session because it runs after the request has finished.
    Failures are recorded on the document row with an error message, never as a
    silent COMPLETED status.
    """
    db = SessionLocal()
    try:
        doc = db.get(Document, parse_uuid(document_id))
        if doc is None or doc.status != DOC_PENDING:
            return
        doc.status = DOC_PROCESSING
        db.commit()

        path = storage.stored_path(doc.stored_filename)
        pages = pdf_service.extract_pages(path)
        chunks = pdf_service.build_chunks(pages)

        texts = [content for _, _, content in chunks]
        vectors = embedding_service.embed_texts(texts)

        for (page_number, chunk_index, content), vector in zip(chunks, vectors):
            db.add(
                DocumentChunk(
                    document_id=doc.id,
                    organization_id=doc.organization_id,
                    page_number=page_number,
                    chunk_index=chunk_index,
                    content=content,
                    embedding=vector,
                )
            )
        doc.page_count = len(pages)
        doc.chunk_count = len(chunks)
        doc.status = DOC_COMPLETED
        doc.error_message = None
        db.commit()
    except Exception as exc:  # noqa: BLE001 - recorded for the operator/user
        db.rollback()
        try:
            doc = db.get(Document, document_id)
            if doc is not None:
                doc.status = DOC_FAILED
                doc.error_message = f"{type(exc).__name__}: {str(exc)[:400]}"
                org_id = doc.organization_id
                owner_id = doc.owner_user_id
                doc_id = doc.id
                db.commit()
                audit = True
            else:
                org_id = owner_id = doc_id = None
                audit = False
        except Exception:
            org_id = owner_id = doc_id = None
            audit = False
        if audit and org_id:
            db2 = SessionLocal()
            try:
                audit_service.log(
                    db2,
                    "document.process_failed",
                    organization_id=org_id,
                    user_id=owner_id,
                    resource_type="document",
                    resource_id=doc_id,
                    detail=str(exc)[:200],
                )
                db2.commit()
            finally:
                db2.close()
        traceback.print_exc()
    finally:
        db.close()


def get_document(db: Session, document_id) -> Document | None:
    document_id = parse_uuid(document_id)
    if document_id is None:
        return None
    return db.scalar(
        select(Document)
        .options(selectinload(Document.permissions), selectinload(Document.owner))
        .where(Document.id == document_id)
    )


def list_documents(
    db: Session,
    membership: OrganizationMembership,
    *,
    visible_ids: set | None = None,
    q: str | None = None,
    doc_status: str | None = None,
):
    stmt = (
        select(Document)
        .options(selectinload(Document.owner), selectinload(Document.permissions))
        .where(Document.organization_id == membership.organization_id)
        .order_by(Document.created_at.desc())
    )
    if visible_ids is not None:
        if not visible_ids:
            return []
        stmt = stmt.where(Document.id.in_(list(visible_ids)))
    if q:
        stmt = stmt.where(Document.filename.ilike(f"%{q}%"))
    if doc_status:
        stmt = stmt.where(Document.status == doc_status)
    return db.scalars(stmt).all()


def delete_document(db: Session, doc: Document, membership: OrganizationMembership) -> None:
    org_id = doc.organization_id
    user_id = membership.user_id
    doc_id = doc.id
    filename = doc.filename
    stored_filename = doc.stored_filename
    # Chunks and permission rows are removed by cascade rules; explicit deletion
    # of chunks guarantees no orphaned embeddings survive on any dialect.
    db.query(DocumentChunk).filter(DocumentChunk.document_id == doc.id).delete(
        synchronize_session=False
    )
    db.query(DocumentPermission).filter(DocumentPermission.document_id == doc.id).delete(
        synchronize_session=False
    )
    db.delete(doc)
    audit_service.log(
        db,
        "document.delete",
        organization_id=org_id,
        user_id=user_id,
        resource_type="document",
        resource_id=doc_id,
        detail=filename[:200],
    )
    db.commit()
    storage.remove_stored(stored_filename)


def organization_stats(db: Session, org_id) -> dict:
    total = db.scalar(
        select(func.count(Document.id)).where(Document.organization_id == org_id)
    )
    processed = db.scalar(
        select(func.count(Document.id)).where(
            Document.organization_id == org_id, Document.status == DOC_COMPLETED
        )
    )
    failed = db.scalar(
        select(func.count(Document.id)).where(
            Document.organization_id == org_id, Document.status == DOC_FAILED
        )
    )
    members = db.scalar(
        select(func.count(OrganizationMembership.id)).where(
            OrganizationMembership.organization_id == org_id
        )
    )
    processing = (total or 0) - (processed or 0) - (failed or 0)
    return {
        "total_documents": total or 0,
        "processed_documents": processed or 0,
        "processing_documents": max(processing, 0),
        "failed_documents": failed or 0,
        "total_members": members or 0,
    }


def document_permissions_payload(db: Session, doc: Document) -> list[dict]:
    rows = permission_rows(db, doc.id)
    user_ids = [row.user_id for row in rows if row.user_id]
    emails = {}
    if user_ids:
        for user in db.scalars(select(User).where(User.id.in_(user_ids))).all():
            emails[user.id] = user.email
    return [
        {
            "id": row.id,
            "level": row.level,
            "role": row.role,
            "user_id": row.user_id,
            "user_email": emails.get(row.user_id),
        }
        for row in rows
    ]


def permission_rows(db: Session, document_id):
    return db.scalars(
        select(DocumentPermission).where(
            DocumentPermission.document_id == document_id
        )
    ).all()
