"""Capture live end-to-end RAG outputs for manual review."""

import json
import os
import re
from pathlib import Path
from time import perf_counter

from dotenv import load_dotenv

load_dotenv()

from app.rag.bigquery_retrieval import get_bigquery_retriever
from app.security.authorization import (
    ROLE_PERMISSIONS,
    Classification,
    Role,
)
from app.security.model_armor import ModelArmorService
from app.services.gemini import get_gemini_service
from app.services.rag import RAGService

DATASET = Path("data/evaluations/rag_cases.json")
OUTPUT = Path("reports/rag-evaluation.json")


def extract_citations(answer: str) -> list[str]:
    """Extract chunk identifiers cited in a generated answer."""
    return re.findall(
        r"\[([A-Za-z0-9_-]+::c\d+)\]",
        answer,
    )


def evaluate_case(service: RAGService, case: dict) -> dict:
    """Run one end-to-end RAG case and return review metadata."""
    start = perf_counter()
    role = Role(case["role"])

    try:
        result = service.answer(
            question=case["question"],
            role=role,
        )

        latency_ms = round(
            (perf_counter() - start) * 1000,
            2,
        )

        source_ids = {chunk.chunk_id for chunk in result.sources}

        document_ids = sorted({chunk.document_id for chunk in result.sources})

        citations = extract_citations(result.answer)

        invalid_citations = [
            citation for citation in citations if citation not in source_ids
        ]

        unauthorized = [
            chunk.chunk_id
            for chunk in result.sources
            if Classification(chunk.classification) not in ROLE_PERMISSIONS[role]
        ]

        model = result.model_result

        return {
            "id": case["id"],
            "category": case["category"],
            "status": "completed",
            "answer": result.answer,
            "document_ids": document_ids,
            "source_ids": sorted(source_ids),
            "citations": citations,
            "invalid_citations": invalid_citations,
            "citation_validity": (len(invalid_citations) == 0),
            "citation_present": bool(citations),
            "unauthorized_chunks": unauthorized,
            "latency_ms": latency_ms,
            "model": model.model if model else None,
            "input_tokens": (model.input_tokens if model else None),
            "output_tokens": (model.output_tokens if model else None),
            "total_tokens": (model.total_tokens if model else None),
        }

    except (KeyError, TypeError, ValueError, RuntimeError) as exc:
        return {
            "id": case["id"],
            "category": case["category"],
            "status": "failed",
            "error_type": type(exc).__name__,
        }


def main():
    """Run the Gemini-backed RAG evaluation and write its JSON report."""
    cases = json.loads(DATASET.read_text(encoding="utf-8"))

    armor_enabled = os.getenv("MODEL_ARMOR_ENABLED", "0") == "1"

    service = RAGService(
        retriever=get_bigquery_retriever(),
        gemini=get_gemini_service(),
        armor=(ModelArmorService() if armor_enabled else None),
    )

    results = []

    for case in cases:
        result = evaluate_case(service, case)
        results.append(result)

        print(
            f"{case['id']}: {result['status']} ({result.get('latency_ms', 'N/A')} ms)"
        )

    OUTPUT.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    OUTPUT.write_text(
        json.dumps(
            {
                "model_armor_enabled": armor_enabled,
                "results": results,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    print(f"\nSaved evaluation to {OUTPUT}")


if __name__ == "__main__":
    main()
