from functools import lru_cache

from google.cloud import bigquery
from pydantic import BaseModel

from app.core.config import get_settings
from app.security.authorization import (
    ROLE_PERMISSIONS,
    Role,
)
from app.services.embeddings import get_embedding_service


class RetrievedChunk(BaseModel):
    """Represent one authorized vector-search result."""

    chunk_id: str
    document_id: str
    title: str
    classification: str
    text: str
    distance: float


class BigQueryRetriever:
    """Retrieve role-authorized chunks through BigQuery vector search."""

    def __init__(self):
        """Configure BigQuery and embedding clients from application settings."""
        settings = get_settings()

        if not settings.gcp_project_id:
            raise ValueError("GCP_PROJECT_ID is required")

        project = settings.gcp_project_id
        dataset = settings.bigquery_dataset
        self.location = settings.bigquery_location

        self.table_id = f"{project}.{dataset}.document_chunks"

        self.client = bigquery.Client(
            project=project,
            location=self.location,
        )

        self.embedding_service = get_embedding_service()

    def retrieve(
        self,
        question: str,
        role: Role,
        limit: int = 3,
    ) -> list[RetrievedChunk]:
        """Return nearest authorized chunks from BigQuery vector search."""
        if limit < 1 or limit > 10:
            raise ValueError("limit must be between 1 and 10")

        allowed = sorted(
            classification.value for classification in ROLE_PERMISSIONS[role]
        )

        if not allowed:
            return []

        query_embedding = self.embedding_service.embed_query(question)

        sql = f"""
        SELECT
            base.chunk_id,
            base.document_id,
            base.title,
            base.classification,
            base.text,
            distance
        FROM VECTOR_SEARCH(
            (
                SELECT *
                FROM `{self.table_id}`
                WHERE classification IN UNNEST(@allowed)
            ),
            'embedding',
            (SELECT @query_embedding AS embedding),
            top_k => {limit},
            distance_type => 'COSINE',
            options => '{{"use_brute_force":true}}'
        )
        ORDER BY distance
        """

        job_config = bigquery.QueryJobConfig(
            query_parameters=[
                bigquery.ArrayQueryParameter(
                    "allowed",
                    "STRING",
                    allowed,
                ),
                bigquery.ArrayQueryParameter(
                    "query_embedding",
                    "FLOAT64",
                    query_embedding,
                ),
            ]
        )

        results = self.client.query(
            sql,
            job_config=job_config,
            location=self.location,
        ).result()

        return [
            RetrievedChunk(
                chunk_id=row.chunk_id,
                document_id=row.document_id,
                title=row.title,
                classification=row.classification,
                text=row.text,
                distance=float(row.distance),
            )
            for row in results
        ]


@lru_cache
def get_bigquery_retriever() -> BigQueryRetriever:
    """Return the process-wide cached BigQuery retriever."""
    return BigQueryRetriever()
