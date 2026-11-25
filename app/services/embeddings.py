from functools import lru_cache

from google import genai
from google.genai import types

from app.core.config import get_settings


class EmbeddingService:
    """Generate validated Vertex AI embeddings for documents and queries."""

    def __init__(self):
        """Configure a Vertex AI embedding client from application settings."""
        settings = get_settings()

        if not settings.gcp_project_id:
            raise ValueError("GCP_PROJECT_ID is required")

        self.model = settings.embedding_model
        self.dimensions = settings.embedding_dimensions

        self.client = genai.Client(
            vertexai=True,
            project=settings.gcp_project_id,
            location=settings.embedding_location,
            http_options=types.HttpOptions(api_version="v1"),
        )

    def embed(self, text: str, task_type: str) -> list[float]:
        """Generate and validate one embedding for the requested task type."""
        response = self.client.models.embed_content(
            model=self.model,
            contents=text,
            config=types.EmbedContentConfig(
                task_type=task_type,
                output_dimensionality=self.dimensions,
            ),
        )

        if not response.embeddings:
            raise RuntimeError("Embedding generation failed")

        values = response.embeddings[0].values

        if not values or len(values) != self.dimensions:
            raise RuntimeError("Invalid embedding dimensions")

        return [float(value) for value in values]

    def embed_document(self, text: str) -> list[float]:
        """Embed document text for storage and later retrieval."""
        return self.embed(text, "RETRIEVAL_DOCUMENT")

    def embed_query(self, question: str) -> list[float]:
        """Embed a user question for similarity search."""
        return self.embed(question, "RETRIEVAL_QUERY")


@lru_cache
def get_embedding_service() -> EmbeddingService:
    """Return the process-wide cached embedding service."""
    return EmbeddingService()
