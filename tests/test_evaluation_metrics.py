import pytest

from app.evaluation.metrics import (
    precision_at_k,
    precision_at_returned,
    recall_at_k,
    reciprocal_rank,
)


def test_recall_at_three():
    """Recall includes every expected document found in the first three."""
    actual = ["HR-001", "SEC-001", "HR-002"]
    expected = ["HR-001", "HR-002"]

    assert recall_at_k(actual, expected, 3) == 1.0


def test_precision_at_three():
    """Precision reflects the relevant share of the first three results."""
    actual = ["HR-001", "SEC-001", "HR-002"]
    expected = ["HR-001", "HR-002"]

    assert precision_at_k(actual, expected, 3) == pytest.approx(2 / 3)


def test_precision_over_returned_documents():
    """Document precision should not penalize an intentionally short list."""
    assert precision_at_returned(["HR-001"], ["HR-001"]) == 1.0
    assert precision_at_returned(["HR-001", "SEC-001"], ["HR-001"]) == 0.5


def test_precision_over_empty_result():
    """An empty returned list has no relevant documents."""
    assert precision_at_returned([], ["HR-001"]) == 0.0


def test_reciprocal_rank():
    """Reciprocal rank rewards an expected document in second position."""
    actual = ["SEC-001", "HR-001"]
    expected = ["HR-001"]

    assert reciprocal_rank(actual, expected) == 0.5


def test_missing_relevant_document():
    """Reciprocal rank is zero when no expected document is retrieved."""
    assert reciprocal_rank(["SEC-001"], ["HR-001"]) == 0.0
