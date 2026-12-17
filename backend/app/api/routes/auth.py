from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.api.deps import get_auth_context
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserOut
from app.schemas.common import MessageResponse
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    return auth_service.register(db, payload)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    return auth_service.login(db, payload.email, payload.password)


@router.get("/me", response_model=UserOut)
def me(context=Depends(get_auth_context)):
    user, membership = context
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=membership.role,
        organization_id=membership.organization_id,
        organization_name=membership.organization.name,
    )


@router.post("/logout", response_model=MessageResponse)
def logout():
    # Stateless JWTs: the client discards the token. The login event is audited.
    return {"message": "Logged out"}
