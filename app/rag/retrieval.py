import re

from app.rag.chunking import Chunk, chunk_document
from app.rag.documents import load_documents
from app.security.authorization import Role, can_access

STOP_WORDS = {
    "a",
    "an",
    "and",
    "are",
    "for",
    "how",
    "i",
    "in",
    "is",
    "me",
    "my",
    "of",
    "our",
    "the",
    "to",
    "what",
    "with",
}


def tokenize(text: str) -> set[str]:
    """Normalize text into unique searchable terms without stop words."""
    words = re.findall(r"[a-z0-9]+", text.lower())
    return set(words) - STOP_WORDS


def retrieve(
    question: str,
    role: Role,
    limit: int = 3,
) -> list[Chunk]:
    """Return ranked lexical chunks after enforcing role authorization."""
    if limit < 1:
        raise ValueError("limit must be positive")

    # Step 1: Load and authorize documents.
    authorized_documents = [
        document
        for document in load_documents()
        if can_access(role, document.classification)
    ]

    # Step 2: Only authorized documents enter chunking/search.
    chunks = [
        chunk for document in authorized_documents for chunk in chunk_document(document)
    ]

    # Step 3: Calculate lexical relevance.
    question_terms = tokenize(question)
    scored = []

    for chunk in chunks:
        content_score = len(question_terms & tokenize(chunk.text))
        title_score = len(question_terms & tokenize(chunk.title))

        score = content_score + 2 * title_score

        if score > 0:
            scored.append((score, chunk))

    # Deterministic ordering for repeatable evaluations.
    scored.sort(key=lambda item: (-item[0], item[1].chunk_id))

    return [chunk for _, chunk in scored[:limit]]
