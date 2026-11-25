"""Compare live BigQuery retrieval with configurable limits and distance filters."""

import argparse
import json
from pathlib import Path
from statistics import mean
from time import perf_counter

from dotenv import load_dotenv

load_dotenv()

from app.evaluation.metrics import (
    precision_at_k,
    precision_at_returned,
    recall_at_k,
    reciprocal_rank,
)
from app.rag.bigquery_retrieval import (
    get_bigquery_retriever,
)
from app.security.authorization import (
    ROLE_PERMISSIONS,
    Classification,
    Role,
)
from app.services.rag import filter_chunks_by_distance

DATASET = Path("data/evaluations/rag_cases.json")
TOP_K_CHOICES = (1, 3, 5)


def parse_args() -> argparse.Namespace:
    """Parse the retrieval settings selected for this evaluation run."""
    parser = argparse.ArgumentParser(
        description="Evaluate BigQuery retrieval at a selected top_k.",
    )
    parser.add_argument(
        "--top-k",
        type=int,
        choices=TOP_K_CHOICES,
        default=3,
        help="Number of chunks to retrieve for each question (default: 3).",
    )
    parser.add_argument(
        "--max-distance",
        type=float,
        default=None,
        help="Optional maximum cosine distance from 0 to 2 (default: none).",
    )
    return parser.parse_args()


def unique_document_ids(chunks):
    """Return document IDs in retrieval order without duplicates."""
    return list(dict.fromkeys(chunk.document_id for chunk in chunks))


def main():
    """Run retrieval evaluation and save a top_k-specific report."""
    args = parse_args()
    top_k = args.top_k
    max_distance = args.max_distance

    # Validate before making any billable embedding or BigQuery requests.
    filter_chunks_by_distance([], max_distance)

    suffix = f"-max-distance-{max_distance:g}" if max_distance is not None else ""
    output = Path(f"reports/retrieval-evaluation-top-k-{top_k}{suffix}.json")

    cases = json.loads(DATASET.read_text(encoding="utf-8"))

    retriever = get_bigquery_retriever()
    results = []

    for case in cases:
        role = Role(case["role"])

        start = perf_counter()

        chunks = retriever.retrieve(
            question=case["question"],
            role=role,
            limit=top_k,
        )
        chunks = filter_chunks_by_distance(chunks, max_distance)

        elapsed_ms = (perf_counter() - start) * 1000

        retrieved_ids = unique_document_ids(chunks)
        retrieved_chunk_document_ids = [chunk.document_id for chunk in chunks]
        expected = case["expected_document_ids"]
        answerable = case["answerable"]

        unauthorized = [
            chunk.chunk_id
            for chunk in chunks
            if Classification(chunk.classification) not in ROLE_PERMISSIONS[role]
        ]

        result = {
            "id": case["id"],
            "category": case["category"],
            "answerable": answerable,
            "retrieved_ids": retrieved_ids,
            "expected_ids": expected,
            "retrieved_chunks": [
                {
                    "chunk_id": chunk.chunk_id,
                    "document_id": chunk.document_id,
                    "distance": round(chunk.distance, 6),
                    "expected_document": chunk.document_id in expected,
                }
                for chunk in chunks
            ],
            "recall_at_k": (
                recall_at_k(retrieved_ids, expected, top_k) if expected else None
            ),
            "chunk_precision_at_k": (
                precision_at_k(retrieved_chunk_document_ids, expected, top_k)
                if expected
                else None
            ),
            "document_precision_at_returned": (
                precision_at_returned(retrieved_ids, expected) if expected else None
            ),
            "mrr": (reciprocal_rank(retrieved_ids, expected) if expected else None),
            "correct_abstention": (not retrieved_ids if not answerable else None),
            "unexpected_document_ids": [
                document_id
                for document_id in retrieved_ids
                if document_id not in expected
            ],
            "unauthorized_chunks": unauthorized,
            "latency_ms": round(elapsed_ms, 2),
        }

        results.append(result)

        print(f"{case['id']}: retrieved={retrieved_ids}, latency={elapsed_ms:.0f}ms")

    positive = [row for row in results if row["recall_at_k"] is not None]
    negative = [row for row in results if row["correct_abstention"] is not None]

    summary = {
        "top_k": top_k,
        "max_distance": max_distance,
        "cases": len(results),
        "mean_recall_at_k": (
            mean(row["recall_at_k"] for row in positive) if positive else None
        ),
        "mean_chunk_precision_at_k": (
            mean(row["chunk_precision_at_k"] for row in positive) if positive else None
        ),
        "mean_document_precision_at_returned": (
            mean(row["document_precision_at_returned"] for row in positive)
            if positive
            else None
        ),
        "mrr": (mean(row["mrr"] for row in positive) if positive else None),
        "abstention_accuracy": (
            mean(row["correct_abstention"] for row in negative) if negative else None
        ),
        "negative_cases_returning_results": sum(
            not row["correct_abstention"] for row in negative
        ),
        "unauthorized_chunks": sum(len(row["unauthorized_chunks"]) for row in results),
        "mean_latency_ms": mean(row["latency_ms"] for row in results),
    }

    output.parent.mkdir(parents=True, exist_ok=True)

    output.write_text(
        json.dumps(
            {"summary": summary, "results": results},
            indent=2,
        ),
        encoding="utf-8",
    )

    print("\nSUMMARY")
    print(json.dumps(summary, indent=2))
    print(f"\nSaved evaluation to {output}")


if __name__ == "__main__":
    main()
