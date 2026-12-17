from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.schemas.meta import AIConfigStatus, ConfigResponse, HealthResponse
from app.services import embedding_service, llm_service

router = APIRouter(tags=["meta"])


def _ai_status() -> AIConfigStatus:
    return AIConfigStatus(
        embedding_provider=embedding_service.provider_status()["embedding_provider"],
        embedding_model=embedding_service.provider_status()["embedding_model"],
        embedding_dim=embedding_service.provider_status()["embedding_dim"],
        llm_configured=llm_service.is_configured(),
        llm_model=settings.LLM_MODEL if llm_service.is_configured() else None,
    )


@router.get("/health", response_model=HealthResponse)
def health(db: Session = Depends(get_db)):
    database_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        database_ok = False
    return HealthResponse(
        status="ok" if database_ok else "degraded",
        database=database_ok,
        ai=_ai_status(),
    )


@router.get("/config", response_model=ConfigResponse)
def config():
    return ConfigResponse(
        project_name=settings.PROJECT_NAME,
        max_upload_mb=settings.MAX_UPLOAD_MB,
        ai=_ai_status(),
    )
