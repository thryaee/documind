import os
import sys
import tempfile

_BACKEND = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _BACKEND not in sys.path:
    sys.path.insert(0, _BACKEND)

_TMP = tempfile.mkdtemp(prefix="documind-tests-")
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP.replace(os.sep, '/')}/documind-test.db"
os.environ["STORAGE_DIR"] = os.path.join(_TMP, "storage")
os.environ["JWT_SECRET"] = "test-jwt-secret"
os.environ["EMBEDDING_PROVIDER"] = "local"
os.environ["EMBEDDING_DIM"] = "256"
os.environ["LLM_PROVIDER"] = "none"
os.environ["CORS_ORIGINS"] = "http://localhost:5173"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


@pytest.fixture(scope="session")
def client():
    from app.db.session import engine
    from app.models import Base

    Base.metadata.create_all(bind=engine)
    from app.main import app

    with TestClient(app) as test_client:
        yield test_client

    Base.metadata.drop_all(bind=engine)
    engine.dispose()
