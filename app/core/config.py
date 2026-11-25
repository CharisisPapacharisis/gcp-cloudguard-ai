import os
from functools import lru_cache
from typing import Literal

from pydantic import BaseModel


class Settings(BaseModel):
    """Typed runtime settings loaded from environment variables."""

    app_env: Literal["local", "cloud"] = "cloud"
    cloudguard_local_dev: bool = False
    gcp_project_id: str | None = None
    gcp_region: str = "europe-north1"
    gemini_model: str = "gemini-3.8-flash"
    gemini_location: str = "eu"
    enable_model_test: bool = False
    bigquery_dataset: str = "cloudguard_rag"
    bigquery_location: str = "EU"
    embedding_model: str = "gemini-embedding-2"
    embedding_location: str = "eu"
    embedding_dimensions: int = 768


@lru_cache
def get_settings() -> Settings:
    """Build and cache application settings from environment variables."""
    return Settings(
        app_env=os.getenv("APP_ENV", "cloud"),
        cloudguard_local_dev=(os.getenv("CLOUDGUARD_LOCAL_DEV", "0") == "1"),
        gcp_project_id=os.getenv("GCP_PROJECT_ID") or None,
        gcp_region=os.getenv("GCP_REGION", "europe-north1"),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
        gemini_location=os.getenv("GEMINI_LOCATION", "eu"),
        enable_model_test=(os.getenv("ENABLE_MODEL_TEST", "0") == "1"),
        bigquery_dataset=os.getenv("BIGQUERY_DATASET", "cloudguard_rag"),
        bigquery_location=os.getenv("BIGQUERY_LOCATION", "EU"),
        embedding_model=os.getenv("EMBEDDING_MODEL", "gemini-embedding-2"),
        embedding_location=os.getenv("EMBEDDING_LOCATION", "eu"),
        embedding_dimensions=os.getenv("EMBEDDING_DIMENSIONS", "768"),
    )
