import re


def extract_citations(answer: str) -> list[str]:
    """Extract single chunk-ID citations from a generated answer."""
    return re.findall(
        r"\[([A-Za-z0-9_-]+::c\d+)\]",
        answer,
    )


def citations_valid(
    answer: str,
    available_ids: set[str],
) -> bool:
    """Return whether an answer cites only available chunks at least once."""
    citations = extract_citations(answer)

    return bool(citations) and all(citation in available_ids for citation in citations)
