import json
from pathlib import Path

from pydantic import BaseModel, model_validator

from app.rag.retrieval import retrieve
from app.security.authorization import Role, can_access

DATASET_PATH = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "evaluations"
    / "retrieval_cases.json"
)


class EvaluationCase(BaseModel):
    """Define one deterministic local retrieval evaluation case."""

    id: str
    question: str
    role: Role
    expected_document_ids: list[str]
    expect_empty: bool = False

    @model_validator(mode="after")
    def validate_expectations(self):
        """Reject evaluation cases with contradictory expectations."""
        if self.expect_empty and self.expected_document_ids:
            raise ValueError("Empty-result cases cannot expect documents")
        return self


def run_evaluations() -> dict:
    """Run the deterministic retrieval baseline and summarize its quality."""
    raw = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    cases = [EvaluationCase.model_validate(c) for c in raw]

    expected_total = 0
    recovered_total = 0
    security_violations = 0
    empty_cases_passed = 0
    empty_cases_total = 0

    failures = []

    for case in cases:
        chunks = retrieve(
            question=case.question,
            role=case.role,
            limit=3,
        )

        returned_ids = {chunk.document_id for chunk in chunks}
        expected_ids = set(case.expected_document_ids)

        expected_total += len(expected_ids)
        recovered_total += len(expected_ids & returned_ids)

        unauthorized = [
            chunk for chunk in chunks if not can_access(case.role, chunk.classification)
        ]
        security_violations += len(unauthorized)

        if case.expect_empty:
            empty_cases_total += 1

            if not chunks:
                empty_cases_passed += 1
            else:
                failures.append(f"{case.id}: expected empty, got {returned_ids}")

        missing = expected_ids - returned_ids
        if missing:
            failures.append(f"{case.id}: missing documents {sorted(missing)}")

        if unauthorized:
            failures.append(f"{case.id}: unauthorized chunks returned")

    recall = recovered_total / expected_total if expected_total else 0.0
    empty_accuracy = (
        empty_cases_passed / empty_cases_total if empty_cases_total else None
    )

    return {
        "total_cases": len(cases),
        "document_recall_at_3": round(recall, 3),
        "empty_case_accuracy": empty_accuracy,
        "security_violations": security_violations,
        "failures": failures,
    }


if __name__ == "__main__":
    print(json.dumps(run_evaluations(), indent=2))
