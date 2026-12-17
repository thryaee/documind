from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_auth_context
from app.db.session import get_db
from app.models import AuditLog, User
from app.schemas.audit import AuditLogOut
from app.services import permission_service

router = APIRouter(prefix="/audit-logs", tags=["audit"])


@router.get("", response_model=list[AuditLogOut])
def list_audit_logs(
    event_type: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    context=Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    _, membership = context
    permission_service.assert_admin(membership)
    stmt = (
        select(AuditLog)
        .where(AuditLog.organization_id == membership.organization_id)
        .order_by(AuditLog.created_at.desc(), AuditLog.id)
    )
    if event_type:
        stmt = stmt.where(AuditLog.event_type == event_type)
    rows = db.scalars(stmt.limit(limit).offset(offset)).all()
    user_ids = {row.user_id for row in rows if row.user_id}
    emails = {}
    if user_ids:
        for user in db.scalars(select(User).where(User.id.in_(user_ids))).all():
            emails[user.id] = user.email
    return [
        AuditLogOut(
            id=row.id,
            organization_id=row.organization_id,
            user_id=row.user_id,
            user_email=emails.get(row.user_id),
            event_type=row.event_type,
            resource_type=row.resource_type,
            resource_id=row.resource_id,
            detail=row.detail,
            created_at=row.created_at,
        )
        for row in rows
    ]
