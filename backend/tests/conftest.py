import os
import sys
from pathlib import Path

import mongomock
import pytest
from fastapi.testclient import TestClient

# Ensure backend/ is importable
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core import config, database  # noqa: E402
from app.core.security import auth_rate_limiter  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture(autouse=True)
def reset_rate_limiter():
    auth_rate_limiter._hits.clear()
    yield
    auth_rate_limiter._hits.clear()


@pytest.fixture()
def test_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    uploads = tmp_path / "uploads"
    reports = tmp_path / "reports"
    ml_dir = tmp_path / "ml_artifacts"
    uploads.mkdir()
    reports.mkdir()
    ml_dir.mkdir()

    monkeypatch.setenv("UPLOAD_DIR", str(uploads))
    monkeypatch.setenv("REPORTS_DIR", str(reports))
    monkeypatch.setenv("ML_ARTIFACTS_DIR", str(ml_dir))
    monkeypatch.setenv("MONGODB_URI", "mongomock://localhost")
    monkeypatch.setenv("MONGODB_DB_NAME", "vaultsense_test")
    monkeypatch.setenv("LLM_API_KEY", "")
    config.get_settings.cache_clear()

    # Reset singleton classifier for isolated test dir
    from app.services import categorisation_service
    categorisation_service._classifier_singleton = None

    mock_client = mongomock.MongoClient()
    database.db_manager.connect(client_override=mock_client, db_name_override="vaultsense_test")
    yield database.db_manager.get_db()
    database.db_manager.close()
    config.get_settings.cache_clear()


@pytest.fixture()
def client(test_env):
    app = create_app()
    with TestClient(app) as c:
        yield c


def register_and_login(client: TestClient, email: str, password: str = "VaultPass123", full_name: str = "Test User") -> dict:
    resp = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": password,
            "full_name": full_name,
            "occupation": "Salaried",
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return {"user": data["user"], "csrf_token": data["csrf_token"]}
