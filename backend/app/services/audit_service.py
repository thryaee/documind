import uuid

from sqlalchemy.orm import Session

from app.models import AuditLog


def log(
    db: Session,
    event_type: str,
    *,
    organization_id: uuid.UUID | None = None,
    user_id: uuid.UUID | None = None,
    resource_type: str | None = None,
    resource_id: str | None = None,
    detail: str | None = None,
) -> None:
    """Record an audit event. Never logs passwords, tokens or document contents."""
    # detail is expected to contain only identifiers/short labels supplied by callers
    db.add(
        AuditLog(
            organization_id=organization_id,
            user_id=user_id,
            event_type=event_type,
            resource_type=resource_type,
            resource_id=str(resource_id) if resource_id else None,
            detail=(detail or "")[:500] or None,
        )
    )
