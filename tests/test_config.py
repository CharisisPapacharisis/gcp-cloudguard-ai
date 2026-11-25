import pytest
from fastapi import HTTPException

from app.core.config import get_settings
from app.security.identity import get_identity


def test_rag_settings_are_loaded_from_environment(monkeypatch):
    """RAG settings are parsed from environment variables."""
    monkeypatch.setenv("BIGQUERY_LOCATION", "test-bq-location")
    monkeypatch.setenv("EMBEDDING_MODEL", "test-embedding-model")
    monkeypatch.setenv("EMBEDDING_LOCATION", "test-embedding-location")
    monkeypatch.setenv("EMBEDDING_DIMENSIONS", "42")
    get_settings.cache_clear()

    try:
        settings = get_settings()

        assert settings.bigquery_location == "test-bq-location"
        assert settings.embedding_model == "test-embedding-model"
        assert settings.embedding_location == "test-embedding-location"
        assert settings.embedding_dimensions == 42
    finally:
        get_settings.cache_clear()


def test_cloud_mode_requires_verified_identity(monkeypatch):
    """Cloud mode requires a verified IAP identity assertion."""
    monkeypatch.setenv("APP_ENV", "cloud")
    monkeypatch.setenv("CLOUDGUARD_LOCAL_DEV", "1")
    get_settings.cache_clear()

    try:
        with pytest.raises(HTTPException) as exc:
            get_identity(x_goog_iap_jwt_assertion=None)

        assert exc.value.status_code == 401
    finally:
        get_settings.cache_clear()


def test_cloud_run_rejects_dev_identity(monkeypatch):
    """Cloud Run rejects synthetic identity even with local flags enabled."""
    monkeypatch.setenv("APP_ENV", "local")
    monkeypatch.setenv("CLOUDGUARD_LOCAL_DEV", "1")
    monkeypatch.setenv("K_SERVICE", "cloudguard-ai")
    get_settings.cache_clear()

    try:
        with pytest.raises(HTTPException) as exc:
            get_identity()

        assert exc.value.status_code == 503
    finally:
        get_settings.cache_clear()
