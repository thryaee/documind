from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_auth_context
from app.core.ids import parse_uuid
from app.db.session import get_db
from app.models import Document, Organization, OrganizationMembership, ROLE_ADMIN, User
from app.schemas.common import MessageResponse
from app.schemas.organization import (
    MemberCreateRequest,
    MemberOut,
    MemberUpdateRequest,
    OrganizationOut,
)
from app.services import audit_service, permission_service

router = APIRouter(prefix="/organizations", tags=["organizations"])


@router.get("/current", response_model=OrganizationOut)
def current_organization(context=Depends(get_auth_context), db: Session = Depends(get_db)):
    user, membership = context
    org = db.get(Organization, membership.organization_id)
    members = db.scalar(
        select(func.count(OrganizationMembership.id)).where(
            OrganizationMembership.organization_id == org.id
        )
    )
    documents = db.scalar(
        select(func.count(Document.id)).where(Document.organization_id == org.id)
    )
    return OrganizationOut(
        id=org.id,
        name=org.name,
        invite_code=org.invite_code if membership.role == ROLE_ADMIN else None,
        created_at=org.created_at,
        member_count=members or 0,
        document_count=documents or 0,
    )


@router.get("/members", response_model=list[MemberOut])
def list_members(context=Depends(get_auth_context), db: Session = Depends(get_db)):
    _, membership = context
    rows = db.scalars(
        select(OrganizationMembership)
        .options(joinedload(OrganizationMembership.user))
        .where(OrganizationMembership.organization_id == membership.organization_id)
        .order_by(OrganizationMembership.created_at)
    ).all()
    return [
        MemberOut(
            membership_id=row.id,
            user_id=row.user_id,
            email=row.user.email,
            full_name=row.user.full_name,
            role=row.role,
            created_at=row.created_at,
        )
        for row in rows
    ]


@router.post("/members", response_model=MemberOut, status_code=status.HTTP_201_CREATED)
def add_member(
    payload: MemberCreateRequest,
    context=Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    user, membership = context
    permission_service.assert_admin(membership)
    if not payload.valid_role:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Invalid role")
    target = db.scalar(select(User).where(User.email == payload.email.lower()))
    if not target:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No account exists with that email")
    existing = db.scalar(
        select(OrganizationMembership).where(OrganizationMembership.user_id == target.id)
    )
    if existing:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "This user already belongs to an organization (single-org MVP)",
        )
    row = OrganizationMembership(
        organization_id=membership.organization_id, user_id=target.id, role=payload.role
    )
    db.add(row)
    audit_service.log(
        db,
        "member.added",
        organization_id=membership.organization_id,
        user_id=user.id,
        resource_type="membership",
        resource_id=row.id,
        detail=target.email,
    )
    db.commit()
    db.refresh(row)
    return MemberOut(
        membership_id=row.id,
        user_id=target.id,
        email=target.email,
        full_name=target.full_name,
        role=row.role,
        created_at=row.created_at,
    )


@router.patch("/members/{member_id}", response_model=MemberOut)
def update_member(
    member_id,
    payload: MemberUpdateRequest,
    context=Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    acting_user, membership = context
    permission_service.assert_admin(membership)
    if not payload.valid_role:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Invalid role")
    member_uuid = parse_uuid(member_id)
    stmt = select(OrganizationMembership).options(joinedload(OrganizationMembership.user))
    if member_uuid is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Member not found")
    row = db.scalar(
        stmt.where(
            OrganizationMembership.id == member_uuid,
            OrganizationMembership.organization_id == membership.organization_id,
        )
    )
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Member not found")
    if row.role == ROLE_ADMIN and payload.role != ROLE_ADMIN:
        admins = db.scalar(
            select(func.count(OrganizationMembership.id)).where(
                OrganizationMembership.organization_id == membership.organization_id,
                OrganizationMembership.role == ROLE_ADMIN,
            )
        )
        if (admins or 0) <= 1:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST, "Organization must keep at least one admin"
            )
    row.role = payload.role
    audit_service.log(
        db,
        "member.role_changed",
        organization_id=membership.organization_id,
        user_id=acting_user.id,
        resource_type="membership",
        resource_id=row.id,
        detail=f"{row.user.email} -> {payload.role}",
    )
    db.commit()
    db.refresh(row)
    return MemberOut(
        membership_id=row.id,
        user_id=row.user_id,
        email=row.user.email,
        full_name=row.user.full_name,
        role=row.role,
        created_at=row.created_at,
    )
