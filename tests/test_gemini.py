import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app
from app.services.gemini import (
    ModelResult,
    get_gemini_service,
)

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_model_test_state():
    """Reset cached settings and dependency overrides after every model test."""
    yield
    app.dependency_overrides.clear()
    get_settings.cache_clear()


class FakeGeminiService:
    """Provide deterministic Gemini output for endpoint tests."""

    def generate(self, prompt: str) -> ModelResult:
        """Return deterministic inference metadata for endpoint tests."""
        assert "least-privilege" in prompt

        return ModelResult(
            answer="Least privilege reduces unauthorized access.",
            model="fake-gemini",
            latency_ms=12.5,
            input_tokens=15,
            output_tokens=8,
            total_tokens=23,
        )


def test_model_endpoint_success(monkeypatch):
    """An enabled model endpoint returns the injected service result."""
    monkeypatch.setenv("ENABLE_MODEL_TEST", "1")
    get_settings.cache_clear()

    app.dependency_overrides[get_gemini_service] = lambda: FakeGeminiService()

    response = client.post("/model-test")

    assert response.status_code == 200

    body = response.json()

    assert body["model"] == "fake-gemini"
    assert body["input_tokens"] == 15
    assert body["output_tokens"] == 8
    assert body["answer"].startswith("Least privilege")


def test_model_endpoint_hides_provider_failure(monkeypatch):
    """The model endpoint maps provider failures to a safe response."""
    monkeypatch.setenv("ENABLE_MODEL_TEST", "1")
    get_settings.cache_clear()

    class FailingGeminiService:
        """Represent a provider that fails during generation."""

        def generate(self, prompt: str) -> ModelResult:
            """Simulate a provider failure without exposing its details."""
            raise RuntimeError("provider details must not leak")

    app.dependency_overrides[get_gemini_service] = FailingGeminiService

    response = client.post("/model-test")

    assert response.status_code == 502
    assert response.json() == {"detail": "Model inference failed"}


def test_model_endpoint_disabled(monkeypatch):
    """A disabled model endpoint rejects before constructing its service."""
    monkeypatch.setenv("ENABLE_MODEL_TEST", "0")
    get_settings.cache_clear()

    def fail_if_service_is_created():
        """Fail the test if the disabled route resolves Gemini."""
        raise AssertionError("disabled endpoint must not create GeminiService")

    app.dependency_overrides[get_gemini_service] = fail_if_service_is_created

    response = client.post("/model-test")

    assert response.status_code == 404
