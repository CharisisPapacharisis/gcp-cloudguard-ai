"""Prepare document chunks and embeddings and replace the BigQuery rows."""

import json
import os

from dotenv import load_dotenv
from google.cloud import bigquery, storage

load_dotenv()

from app.core.config import get_settings
from app.rag.chunking import chunk_document
from app.rag.documents import Document
from app.security.pii import get_pii_service
from app.services.embeddings import get_embedding_service

CHUNK_TABLE_SCHEMA = [
    bigquery.SchemaField("chunk_id", "STRING", mode="REQUIRED"),
    bigquery.SchemaField("document_id", "STRING", mode="REQUIRED"),
    bigquery.SchemaField("title", "STRING", mode="REQUIRED"),
    bigquery.SchemaField("classification", "STRING", mode="REQUIRED"),
    bigquery.SchemaField("version", "STRING", mode="NULLABLE"),
    bigquery.SchemaField("department", "STRING", mode="NULLABLE"),
    bigquery.SchemaField("text", "STRING", mode="REQUIRED"),
    bigquery.SchemaField("embedding", "FLOAT64", mode="REPEATED"),
]


def main():
    """Replace the BigQuery chunk table with freshly embedded source data."""
    settings = get_settings()

    if not settings.gcp_project_id:
        raise ValueError("GCP_PROJECT_ID is required")

    project_id = settings.gcp_project_id
    bucket_name = os.environ["GCP_BUCKET"]
    dataset_id = settings.bigquery_dataset

    storage_client = storage.Client(project=project_id)

    blob = storage_client.bucket(bucket_name).blob("source/documents.json")

    documents_json = json.loads(blob.download_as_text())

    documents = [Document.model_validate(item) for item in documents_json]

    if os.getenv("INGEST_REDACT_PII", "0") == "1":
        pii = get_pii_service()
        documents = [
            document.model_copy(update={"content": pii.redact(document.content)})
            for document in documents
        ]

    embedding_service = get_embedding_service()
    rows = []

    for document in documents:
        chunks = chunk_document(document)

        for chunk in chunks:
            embedding = embedding_service.embed_document(chunk.text)

            rows.append(
                {
                    "chunk_id": chunk.chunk_id,
                    "document_id": chunk.document_id,
                    "title": chunk.title,
                    "classification": chunk.classification.value,
                    "version": chunk.version,
                    "department": chunk.department,
                    "text": chunk.text,
                    "embedding": embedding,
                }
            )

            print(f"Embedded {chunk.chunk_id}")

    table_id = f"{project_id}.{dataset_id}.document_chunks"

    client = bigquery.Client(
        project=project_id,
        location=settings.bigquery_location,
    )

    job = client.load_table_from_json(
        rows,
        table_id,
        job_config=bigquery.LoadJobConfig(
            schema=CHUNK_TABLE_SCHEMA,
            write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
        ),
        location=settings.bigquery_location,
    )

    job.result()

    print(f"Loaded {len(rows)} chunks into {table_id}")


if __name__ == "__main__":
    main()
