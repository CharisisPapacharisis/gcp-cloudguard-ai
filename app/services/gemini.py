from dataclasses import dataclass
from functools import lru_cache
from time import perf_counter

from google import genai
from google.genai import types

from app.core.config import get_settings


@dataclass(frozen=True)
class ModelResult:
    """Capture generated text, model identity, latency, and token usage."""

    answer: str
    model: str
    latency_ms: float
    input_tokens: int | None
    output_tokens: int | None
    total_tokens: int | None


class GeminiService:
    """Generate bounded answers through the managed Gemini API."""

    def __init__(self):
        """Configure a Vertex AI Gemini client from application settings."""
        settings = get_settings()

        if not settings.gcp_project_id:
            raise ValueError("GCP_PROJECT_ID is not configured")

        self.model = settings.gemini_model

        self.client = genai.Client(
            vertexai=True,
            project=settings.gcp_project_id,
            location=settings.gemini_location,
            http_options=types.HttpOptions(
                api_version="v1",
                timeout=25_000,
                retry_options=types.HttpRetryOptions(
                    attempts=2,
                    initial_delay=1.0,
                    max_delay=2.0,
                    http_status_codes=[
                        408,
                        429,
                        500,
                        502,
                        503,
                        504,
                    ],
                ),
            ),
        )

    def generate(self, prompt: str) -> ModelResult:
        """Generate a bounded response and capture latency and token usage."""
        start = perf_counter()

        response = self.client.models.generate_content(
            model=self.model,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.2,
                max_output_tokens=2048,
            ),
        )

        latency_ms = (perf_counter() - start) * 1000

        if not response.text:
            raise RuntimeError("Gemini returned no text")

        usage = response.usage_metadata

        return ModelResult(
            answer=response.text,
            model=response.model_version or self.model,
            latency_ms=round(latency_ms, 2),
            input_tokens=(usage.prompt_token_count if usage else None),
            output_tokens=(usage.candidates_token_count if usage else None),
            total_tokens=(usage.total_token_count if usage else None),
        )


@lru_cache
def get_gemini_service() -> GeminiService:
    """Return the process-wide cached Gemini service."""
    return GeminiService()
