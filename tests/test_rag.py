from app.rag.bigquery_retrieval import RetrievedChunk
from app.security.authorization import Role
from app.services.gemini import ModelResult
from app.services.rag import RAGService


class FakeRetriever:
    """Provide deterministic authorized retrieval results."""

    def retrieve(self, question, role, limit=3):
        """Return one authorized chunk for a deterministic RAG test."""
        assert role == Role.EMPLOYEE

        return [
            RetrievedChunk(
                chunk_id="HR-001::c000",
                document_id="HR-001",
                title="Remote Working Policy",
                classification="internal",
                text="Employees may work remotely three days per week.",
                distance=0.1,
            )
        ]


class FakeGemini:
    """Provide deterministic grounded generation results."""

    def generate(self, prompt):
        """Return a grounded answer when the expected chunk is present."""
        assert "HR-001::c000" in prompt

        return ModelResult(
            answer=("Employees can work remotely three days per week [HR-001::c000]."),
            model="fake-gemini",
            latency_ms=10.0,
            input_tokens=100,
            output_tokens=20,
            total_tokens=120,
        )


def test_rag_answer_uses_retrieved_context():
    """RAG generation receives and cites retrieved context."""
    service = RAGService(
        retriever=FakeRetriever(),
        gemini=FakeGemini(),
    )

    result = service.answer(
        "How many days can employees work remotely?",
        Role.EMPLOYEE,
    )

    assert "three days" in result.answer
    assert result.sources[0].document_id == "HR-001"
    assert result.model_result.input_tokens == 100


def test_no_retrieval_means_no_llm_call():
    """RAG skips model inference when retrieval returns no chunks."""

    class EmptyRetriever:
        """Represent retrieval with no relevant evidence."""

        def retrieve(self, question, role, limit=3):
            """Return no context for an unsupported question."""
            return []

    class FailingGemini:
        """Detect an incorrect model call after empty retrieval."""

        def generate(self, prompt):
            """Fail if generation runs without retrieved evidence."""
            raise AssertionError("Gemini should not be called")

    service = RAGService(
        retriever=EmptyRetriever(),
        gemini=FailingGemini(),
    )

    result = service.answer(
        "Unknown company policy",
        Role.EMPLOYEE,
    )

    assert result.sources == []
    assert result.model_result is None


def test_rag_answer_forwards_configurable_top_k():
    """RAG forwards each configured retrieval limit to the retriever."""

    class RecordingRetriever(FakeRetriever):
        """Record the retrieval limit forwarded by the RAG service."""

        def __init__(self):
            """Initialize without a recorded retrieval limit."""
            self.limit = None

        def retrieve(self, question, role, limit=3):
            """Record the limit before returning deterministic context."""
            self.limit = limit
            return super().retrieve(question, role, limit)

    for top_k in (1, 3, 5):
        retriever = RecordingRetriever()
        service = RAGService(
            retriever=retriever,
            gemini=FakeGemini(),
        )

        service.answer(
            "How many days can employees work remotely?",
            Role.EMPLOYEE,
            top_k=top_k,
        )

        assert retriever.limit == top_k


def test_distance_threshold_removes_context_before_generation(monkeypatch):
    """RAG skips Gemini when every authorized chunk exceeds the threshold."""

    class FailingGemini:
        """Detect an incorrect model call after distance filtering."""

        def generate(self, prompt):
            """Fail if filtered context is sent to Gemini."""
            raise AssertionError("Gemini should not receive filtered context")

    monkeypatch.setenv("RAG_MAX_DISTANCE", "0.05")

    service = RAGService(
        retriever=FakeRetriever(),
        gemini=FailingGemini(),
    )

    result = service.answer(
        "How many days can employees work remotely?",
        Role.EMPLOYEE,
    )

    assert result.sources == []
    assert result.model_result is None


def test_invalid_distance_threshold_fails_closed(monkeypatch):
    """RAG rejects an invalid threshold instead of silently disabling it."""
    monkeypatch.setenv("RAG_MAX_DISTANCE", "2.1")

    service = RAGService(
        retriever=FakeRetriever(),
        gemini=FakeGemini(),
    )

    try:
        service.answer(
            "How many days can employees work remotely?",
            Role.EMPLOYEE,
        )
    except ValueError as exc:
        assert str(exc) == "RAG_MAX_DISTANCE must be between 0 and 2"
    else:
        raise AssertionError("Invalid threshold should fail closed")
