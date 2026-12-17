"""Document-level authorization.

All checks here are server-side and are the single source of truth. Frontend
UI never gates access on its own.
"""

import uuid

from fastapi import HTTPException, status
from sqlalchemy import exists, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models import (
    Document,
    DocumentPermission,
    OrganizationMembership,
    PERM_ORG,
    PERM_ROLE,
    PERM_USER,
    ROLE_ADMIN,
    ROLE_MANAGER,
    ROLES,
    User,
)


def assert_admin(membership: OrganizationMembership) -> None:
    if membership.role != ROLE_ADMIN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin role required")


def assert_can_upload(membership: OrganizationMembership) -> None:
    if membership.role not in (ROLE_ADMIN, ROLE_MANAGER):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only admins and managers can upload documents")


def permitted_document_ids(
    db: Session, membership: OrganizationMembership
) -> set[uuid.UUID]:
    """IDs of documents in the caller's organization the user may read.

    Rules:
      * ADMIN: every document in the organization.
      * Everyone: documents they own, plus documents with a permission row that
        matches (org-wide row, a role row equal to the member role, or a user
        row naming the member).
    Access is additive: any single matching grant is sufficient.
    """
    if membership.role == ROLE_ADMIN:
        rows = db.scalars(
            select(Document.id).where(Document.organization_id == membership.organization_id)
        ).all()
        return set(rows)

    stmt = select(Document.id).where(
        Document.organization_id == membership.organization_id,
        Document.owner_user_id == membership.user_id,
    )
    ids = set(db.scalars(stmt).all())

    stmt = (
        select(DocumentPermission.document_id)
        .join(Document, Document.id == DocumentPermission.document_id)
        .where(
            Document.organization_id == membership.organization_id,
            or_(
                DocumentPermission.level == PERM_ORG,
                (DocumentPermission.level == PERM_ROLE)
                & (DocumentPermission.role == membership.role),
                (DocumentPermission.level == PERM_USER)
                & (DocumentPermission.user_id == membership.user_id),
            ),
        )
    )
    ids.update(db.scalars(stmt).all())
    return ids


def can_view_document(
    db: Session, doc: Document, membership: OrganizationMembership
) -> bool:
    if doc.organization_id != membership.organization_id:
        return False
    if membership.role == ROLE_ADMIN or doc.owner_user_id == membership.user_id:
        return True
    granted = db.scalar(
        select(exists(DocumentPermission.id)).where(
            DocumentPermission.document_id == doc.id,
            or_(
                DocumentPermission.level == PERM_ORG,
                (DocumentPermission.level == PERM_ROLE)
                & (DocumentPermission.role == membership.role),
                (DocumentPermission.level == PERM_USER)
                & (DocumentPermission.user_id == membership.user_id),
            ),
        )
    )
    return bool(granted)


def assert_can_view(db: Session, doc: Document, membership: OrganizationMembership) -> None:
    # Cross-tenant documents are reported as 404 so existence is not leaked.
    if doc.organization_id != membership.organization_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found")
    if not can_view_document(db, doc, membership):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You do not have access to this document")


def assert_can_delete(doc: Document, membership: OrganizationMembership) -> None:
    if doc.organization_id != membership.organization_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found")
    if membership.role != ROLE_ADMIN and doc.owner_user_id != membership.user_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only admins or the document owner can delete")


def list_document_permissions(db: Session, document_id: uuid.UUID):
    return db.scalars(
        select(DocumentPermission)
        .options(selectinload(DocumentPermission.document))
        .where(DocumentPermission.document_id == document_id)
        .order_by(DocumentPermission.id)
    ).all()


def replace_permissions(db: Session, doc: Document, items, acting_membership) -> list:
    """Replace the full permission set of a document (admin only)."""
    assert_admin(acting_membership)
    if doc.organization_id != acting_membership.organization_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found")

    normalized = []
    for item in items:
        if item.level not in (PERM_ORG, PERM_ROLE, PERM_USER):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Invalid permission level")
        if item.level == PERM_ROLE:
            if item.role not in ROLES:
                raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Invalid role permission")
            normalized.append((PERM_ROLE, item.role, None))
        elif item.level == PERM_USER:
            if item.user_id is None:
                raise HTTPException(
                    status.HTTP_422_UNPROCESSABLE_ENTITY, "user permission requires user_id"
                )
            member = db.scalar(
                select(OrganizationMembership).where(
                    OrganizationMembership.user_id == item.user_id,
                    OrganizationMembership.organization_id == doc.organization_id,
                )
            )
            if not member:
                raise HTTPException(
                    status.HTTP_422_UNPROCESSABLE_ENTITY,
                    "User is not a member of this organization",
                )
            normalized.append((PERM_USER, None, item.user_id))
        else:
            normalized.append((PERM_ORG, None, None))

    db.query(DocumentPermission).filter(
        DocumentPermission.document_id == doc.id
    ).delete(synchronize_session=False)
    for level, role, user_id in normalized:
        db.add(
            DocumentPermission(document_id=doc.id, level=level, role=role, user_id=user_id)
        )
    db.flush()
    return list_document_permissions(db, doc.id)
