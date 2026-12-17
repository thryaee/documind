from pydantic import BaseModel


class AIConfigStatus(BaseModel):
    embedding_provider: str
    embedding_model: str
    embedding_dim: int
    llm_configured: bool
    llm_model: str | None = None


class HealthResponse(BaseModel):
    status: str
    database: bool
    ai: AIConfigStatus


class ConfigResponse(BaseModel):
    project_name: str
    max_upload_mb: int
    ai: AIConfigStatus
