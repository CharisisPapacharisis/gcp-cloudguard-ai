import os
from functools import lru_cache

from app.rag.bigquery_retrieval import get_bigquery_retriever
from app.security.model_armor import ModelArmorService
from app.services.gemini import get_gemini_service
from app.services.rag import RAGService


@lru_cache
def get_rag_service() -> RAGService:
    """Return a cached RAG service configured from runtime feature flags."""
    armor_enabled = os.getenv("MODEL_ARMOR_ENABLED", "0") == "1"

    return RAGService(
        retriever=get_bigquery_retriever(),
        gemini=get_gemini_service(),
        armor=(ModelArmorService() if armor_enabled else None),
    )
