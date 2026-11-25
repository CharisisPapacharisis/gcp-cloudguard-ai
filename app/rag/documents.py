import json
from pathlib import Path

from pydantic import BaseModel, Field

from app.security.authorization import Classification

DOCUMENTS_PATH = (
    Path(__file__).resolve().parents[2] / "data" / "documents" / "documents.json"
)


class Document(BaseModel):
    """Validate one classified source document."""

    id: str
    title: str
    classification: Classification
    content: str = Field(min_length=1)
    version: str = "1.0"
    department: str = "general"


def load_documents() -> list[Document]:
    """Load and validate the bundled synthetic document collection."""
    raw = json.loads(DOCUMENTS_PATH.read_text(encoding="utf-8"))

    return [Document.model_validate(item) for item in raw]
