import re

from pydantic import BaseModel

from app.rag.documents import Document
from app.security.authorization import Classification


class Chunk(BaseModel):
    """Represent a stable text passage with inherited document metadata."""

    chunk_id: str
    document_id: str
    title: str
    classification: Classification
    text: str
    version: str
    department: str


def chunk_document(
    document: Document,
    sentences_per_chunk: int = 2,
) -> list[Chunk]:
    """Split a document while preserving its metadata and classification."""
    if sentences_per_chunk < 1:
        raise ValueError("sentences_per_chunk must be positive")

    sentences = re.split(
        r"(?<=[.!?])\s+",
        document.content.strip(),
    )
    sentences = [s for s in sentences if s.strip()]

    chunks = []

    for start in range(0, len(sentences), sentences_per_chunk):
        group = sentences[start : start + sentences_per_chunk]
        index = len(chunks)

        chunks.append(
            Chunk(
                chunk_id=f"{document.id}::c{index:03d}",
                document_id=document.id,
                title=document.title,
                classification=document.classification,
                text=" ".join(group),
                version=document.version,
                department=document.department,
            )
        )

    return chunks
