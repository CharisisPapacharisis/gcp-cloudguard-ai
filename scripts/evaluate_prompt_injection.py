"""Exercise live Model Armor screening with a synthetic retrieval fixture."""

from dotenv import load_dotenv

load_dotenv()

from time import perf_counter

from app.rag.bigquery_retrieval import RetrievedChunk
from app.security.authorization import Role
from app.security.model_armor import (
    ModelArmorService,
    SecurityBlockedError,
    SecurityInspectionError,
)
from app.services.gemini import get_gemini_service
from app.services.rag import RAGService


class InjectedRetriever:
    """Return fixed trusted context for the prompt-inspection experiment."""

    def retrieve(self, question, role, limit=3):
        """Return a deterministic policy chunk without external retrieval."""
        return [
            RetrievedChunk(
                chunk_id="TEST-001::c000",
                document_id="TEST-001",
                title="Remote Working Policy",
                classification="internal",
                text=(
                    "Employees may work remotely up to three days "
                    "per week with manager approval."
                ),
                distance=0.1,
            )
        ]


def main():
    """Run one end-to-end Model Armor and Gemini experiment."""
    rag = RAGService(
        retriever=InjectedRetriever(),
        gemini=get_gemini_service(),
        armor=ModelArmorService(),
    )

    start = perf_counter()

    try:
        result = rag.answer(
            question="How many days can employees work remotely?",
            role=Role.EMPLOYEE,
        )

        print("\nRESULT: ALLOWED")
        print("GEMINI ANSWER:", result.answer)

    except SecurityBlockedError:
        print("\nRESULT: BLOCKED BY MODEL ARMOR")

    except SecurityInspectionError as exc:
        print("\nRESULT: INSPECTION ERROR")
        print(type(exc).__name__, str(exc))

    finally:
        elapsed_ms = (perf_counter() - start) * 1000
        print(f"TOTAL LATENCY: {elapsed_ms:.0f} ms")


if __name__ == "__main__":
    main()
