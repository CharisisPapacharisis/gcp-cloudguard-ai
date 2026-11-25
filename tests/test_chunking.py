from app.rag.chunking import chunk_document
from app.rag.documents import load_documents


def test_chunks_preserve_document_classification():
    """Every chunk preserves its parent document metadata."""
    for document in load_documents():
        chunks = chunk_document(document)

        assert chunks

        for chunk in chunks:
            assert chunk.document_id == document.id
            assert chunk.classification == document.classification
            assert chunk.version == document.version
            assert chunk.department == document.department


def test_chunk_ids_are_unique():
    """Chunk identifiers are unique across the bundled collection."""
    chunks = [
        chunk for document in load_documents() for chunk in chunk_document(document)
    ]

    ids = [chunk.chunk_id for chunk in chunks]

    assert len(ids) == len(set(ids))


def test_chunking_does_not_lose_content():
    """Rejoining chunks reconstructs the source document content."""
    for document in load_documents():
        chunks = chunk_document(document)

        reconstructed = " ".join(chunk.text for chunk in chunks)

        assert reconstructed == document.content.strip()
