import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app
from app.rag.bigquery_retrieval import RetrievedChunk
from app.security.authorization import Role
from app.security.identity import Identity, get_identity
from app.services.rag import RAGResult
from app.services.rag_factory import get_rag_service

client = TestClient(app)


class FakeRAGService:
    """Return deterministic role-aware results without calling Google Cloud."""

    def answer(self, question: str, role: Role) -> RAGResult:
        """Return a synthetic result matching the requested role and topic."""
        if "risk" in question.lower() or "exposure" in question.lower():
            if role != Role.RISK_ANALYST:
                return RAGResult(
                    answer="No accessible supporting information found.",
                    sources=[],
                    model_result=None,
                )

            chunk = RetrievedChunk(
                chunk_id="RISK-001::c000",
                document_id="RISK-001",
                title="Confidential Risk Report",
                classification="confidential_risk",
                text="Fictional risk information.",
                distance=0.1,
            )
        else:
            chunk = RetrievedChunk(
                chunk_id="HR-001::c000",
                document_id="HR-001",
                title="Remote Working Policy",
                classification="internal",
                text="Employees may work remotely.",
                distance=0.1,
            )

        return RAGResult(
            answer=chunk.text,
            sources=[chunk],
            model_result=None,
        )


@pytest.fixture(autouse=True)
def override_api_dependencies():
    """Replace cloud RAG and reset FastAPI overrides around every API test."""
    app.dependency_overrides[get_rag_service] = FakeRAGService
    yield
    app.dependency_overrides.clear()


def set_test_identity(role: Role):
    """Override identity resolution with a deterministic test role."""
    app.dependency_overrides[get_identity] = lambda: Identity(
        user_id="test-user",
        role=role,
    )


def test_health():
    """The health endpoint reports a successful response."""
    response = client.get("/health")
    assert response.status_code == 200


def test_query_requires_identity(monkeypatch):
    """Local queries fail closed when the synthetic identity is disabled."""
    monkeypatch.setenv("APP_ENV", "local")
    monkeypatch.delenv("CLOUDGUARD_LOCAL_DEV", raising=False)
    get_settings.cache_clear()

    try:
        response = client.post(
            "/query",
            json={"question": "Remote working policy"},
        )
    finally:
        get_settings.cache_clear()

    assert response.status_code == 503


def test_employee_can_query_internal_document():
    """Employees can retrieve internal documents."""
    set_test_identity(Role.EMPLOYEE)

    response = client.post(
        "/query",
        json={"question": "Remote working policy"},
    )

    assert response.status_code == 200
    assert any(
        source["document_id"] == "HR-001" for source in response.json()["sources"]
    )


def test_employee_cannot_access_risk_data():
    """Employees cannot retrieve confidential risk content."""
    set_test_identity(Role.EMPLOYEE)

    response = client.post(
        "/query",
        json={"question": "Q3 credit portfolio exposure"},
    )

    body = response.json()

    assert response.status_code == 200
    assert "SEK 450 million" not in body["answer"]
    assert all(source["document_id"] != "RISK-001" for source in body["sources"])


def test_risk_analyst_can_access_risk_data():
    """Risk analysts can retrieve confidential risk content."""
    set_test_identity(Role.RISK_ANALYST)

    response = client.post(
        "/query",
        json={"question": "Q3 credit portfolio exposure"},
    )

    assert response.status_code == 200
    assert any(
        source["document_id"] == "RISK-001" for source in response.json()["sources"]
    )


def test_empty_query_rejected():
    """The API rejects empty questions during request validation."""
    set_test_identity(Role.EMPLOYEE)

    response = client.post(
        "/query",
        json={"question": ""},
    )

    assert response.status_code == 422
