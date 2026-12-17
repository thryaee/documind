import secrets

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.security import create_access_token, hash_password, verify_password
from app.core.ids import parse_uuid
from app.models import (
    Organization,
    OrganizationMembership,
    ROLE_ADMIN,
    ROLE_EMPLOYEE,
    User,
)
from app.schemas.auth import RegisterRequest
from app.services import audit_service


def _generate_invite_code(db: Session) -> str:
    while True:
        code = secrets.token_hex(5)
        exists = db.scalar(select(Organization.id).where(Organization.invite_code == code))
        if not exists:
            return code


def _user_payload(user: User, membership: OrganizationMembership, org: Organization) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": membership.role,
        "organization_id": org.id,
        "organization_name": org.name,
    }


def register(db: Session, data: RegisterRequest) -> dict:
    existing = db.scalar(select(User).where(User.email == data.email.lower()))
    if existing:
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists")

    if data.invite_code:
        org = db.scalar(select(Organization).where(Organization.invite_code == data.invite_code))
        if not org:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Invalid invite code")
        role = ROLE_EMPLOYEE
    elif data.organization_name:
        name_taken = db.scalar(
            select(Organization.id).where(Organization.name == data.organization_name)
        )
        if name_taken:
            raise HTTPException(status.HTTP_409_CONFLICT, "Organization name already taken")
        org = Organization(name=data.organization_name, invite_code=_generate_invite_code(db))
        db.add(org)
        db.flush()
        role = ROLE_ADMIN
    else:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Provide either an organization name or an invite code",
        )

    user = User(
        email=data.email.lower(),
        hashed_password=hash_password(data.password),
        full_name=data.full_name.strip(),
    )
    db.add(user)
    db.flush()

    membership = OrganizationMembership(
        organization_id=org.id, user_id=user.id, role=role
    )
    db.add(membership)
    if role == ROLE_ADMIN:
        audit_service.log(
            db,
            "organization.created",
            organization_id=org.id,
            user_id=user.id,
            resource_type="organization",
            resource_id=org.id,
            detail=org.name,
        )
    audit_service.log(
        db,
        "user.register",
        organization_id=org.id,
        user_id=user.id,
        resource_type="user",
        resource_id=user.id,
        detail=user.email,
    )
    db.commit()

    token = create_access_token(str(user.id))
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": _user_payload(user, membership, org),
    }


def login(db: Session, email: str, password: str) -> dict:
    user = db.scalar(select(User).where(User.email == email.lower()))
    if not user or not verify_password(password, user.hashed_password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Account disabled")

    membership = db.scalar(
        select(OrganizationMembership)
        .options(joinedload(OrganizationMembership.organization))
        .where(OrganizationMembership.user_id == user.id)
    )
    if not membership:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "User has no organization membership")

    audit_service.log(
        db,
        "user.login",
        organization_id=membership.organization_id,
        user_id=user.id,
        resource_type="user",
        resource_id=user.id,
        detail=user.email,
    )
    db.commit()

    token = create_access_token(str(user.id))
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": _user_payload(user, membership, membership.organization),
    }


def get_user_context(db: Session, user_id: str):
    """Return (user, membership) or None when the account/membership is unusable."""
    user = db.get(User, parse_uuid(user_id))
    if not user or not user.is_active:
        return None
    membership = db.scalar(
        select(OrganizationMembership)
        .options(joinedload(OrganizationMembership.organization))
        .where(OrganizationMembership.user_id == user.id)
    )
    if not membership:
        return None
    return user, membership
