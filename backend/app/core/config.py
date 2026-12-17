import os

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration, loaded from environment variables / .env files."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    PROJECT_NAME: str = "DocuMind"
    API_PREFIX: str = "/api"
    ENVIRONMENT: str = "development"

    # Database
    DATABASE_URL: str = "postgresql+psycopg2://documind:documind@localhost:5432/documind"

    # Auth
    JWT_SECRET: str = "dev-secret-change-me"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24

    # Document storage
    STORAGE_DIR: str = "storage"
    MAX_UPLOAD_MB: int = 20

    # Chunking / retrieval
    CHUNK_SIZE: int = 1000
    CHUNK_OVERLAP: int = 150
    RETRIEVAL_TOP_K: int = 5

    # Embeddings provider ("local" deterministic fallback or "openai" compatible)
    EMBEDDING_PROVIDER: str = "local"
    EMBEDDING_MODEL: str = "text-embedding-3-small"
    EMBEDDING_DIM: int = 1536
    EMBEDDING_BASE_URL: str = "https://api.openai.com/v1"
    EMBEDDING_API_KEY: str = ""

    # LLM provider ("none" disables AI answer generation) or "openai" compatible
    LLM_PROVIDER: str = "none"
    LLM_MODEL: str = "gpt-4o-mini"
    LLM_BASE_URL: str = "https://api.openai.com/v1"
    LLM_API_KEY: str = ""

    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:4173"

    # ----- Derived helpers -----
    @property
    def embedding_api_key(self) -> str:
        return self.EMBEDDING_API_KEY or os.getenv("OPENAI_API_KEY", "")

    @property
    def llm_api_key(self) -> str:
        return self.LLM_API_KEY or os.getenv("OPENAI_API_KEY", "")

    @property
    def embedding_provider_effective(self) -> str:
        """openai when a key is configured, otherwise the deterministic local fallback."""
        if self.EMBEDDING_PROVIDER == "openai" and self.embedding_api_key:
            return "openai"
        return "local"

    @property
    def llm_configured(self) -> bool:
        return self.LLM_PROVIDER not in ("none", "") and bool(self.llm_api_key)

    @property
    def cors_origins_list(self):
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_MB * 1024 * 1024


settings = Settings()
