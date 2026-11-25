from collections.abc import Sequence


def recall_at_k(
    retrieved: Sequence[str],
    expected: Sequence[str],
    k: int,
) -> float:
    """Return the fraction of expected documents retrieved within rank k."""
    relevant = set(expected)

    if not relevant:
        raise ValueError("Recall is undefined without relevant documents")

    found = set(retrieved[:k])
    return len(found & relevant) / len(relevant)


def precision_at_k(
    retrieved: Sequence[str],
    expected: Sequence[str],
    k: int,
) -> float:
    """Return relevant results as a fraction of the first k positions."""
    if k < 1:
        raise ValueError("k must be positive")

    relevant = set(expected)
    hits = sum(document_id in relevant for document_id in retrieved[:k])

    return hits / k


def precision_at_returned(
    retrieved: Sequence[str],
    expected: Sequence[str],
) -> float:
    """Return relevant documents as a fraction of all returned documents."""
    if not retrieved:
        return 0.0

    relevant = set(expected)
    hits = sum(document_id in relevant for document_id in retrieved)
    return hits / len(retrieved)


def reciprocal_rank(
    retrieved: Sequence[str],
    expected: Sequence[str],
) -> float:
    """Return the reciprocal rank of the first expected document."""
    relevant = set(expected)

    for rank, document_id in enumerate(retrieved, start=1):
        if document_id in relevant:
            return 1 / rank

    return 0.0
