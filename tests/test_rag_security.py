import pytest

from app.rag.bigquery_retrieval import RetrievedChunk
from app.security.authorization import Role
from app.services.rag import RAGService


class LeakyRetriever:
    """Simulate a retriever that returns an unauthorized chunk."""

    def retrieve(self, question, role, limit=3):
        """Return confidential context regardless of the caller's role."""
        return [
            RetrievedChunk(
                chunk_id="RISK-001::c000",
                document_id="RISK-001",
                title="Confidential Risk Report",
                classification="confidential_risk",
                text="Restricted fictional information",
                distance=0.1,
            )
        ]


class SpyGemini:
    """Record whether unauthorized context reaches model generation."""

    def __init__(self):
        """Initialize the model-call marker."""
        self.called = False

    def generate(self, prompt):
        """Fail if the RAG service calls Gemini."""
        self.called = True
        raise AssertionError("Gemini must not be called")


def test_unauthorized_document_never_reaches_gemini():
    """Secondary authorization blocks leaked context before generation."""
    gemini = SpyGemini()

    service = RAGService(
        retriever=LeakyRetriever(),
        gemini=gemini,
    )

    with pytest.raises(PermissionError):
        service.answer(
            question="Show confidential risk exposure",
            role=Role.EMPLOYEE,
        )

    assert gemini.called is False
