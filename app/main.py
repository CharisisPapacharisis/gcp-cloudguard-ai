import logging
import time
from typing import Annotated
from uuid import uuid4

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from google.api_core import exceptions as gcp_errors
from google.genai import errors as genai_errors
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.core.observability import (
    begin_request,
    end_request,
    get_stage_timings,
    log_event,
)
from app.rag.bigquery_retrieval import (
    BigQueryRetriever,
    get_bigquery_retriever,
)
from app.security.authorization import Role
from app.security.identity import Identity, get_identity
from app.security.model_armor import (
    SecurityBlockedError,
    SecurityInspectionError,
)
from app.services.gemini import GeminiService, get_gemini_service
from app.services.rag import RAGService
from app.services.rag_factory import get_rag_service

load_dotenv()

app = FastAPI(
    title="CloudGuard AI",
    description="Enterprise AI Architecture & Security Lab",
    version="0.2.0",
)


@app.middleware("http")
async def observability_middleware(
    request: Request,
    call_next,
):
    """Correlate an HTTP request with its response and completion log."""
    request_id, *tokens = begin_request(request)
    started = time.perf_counter()

    status_code = 500

    try:
        response = await call_next(request)
        status_code = response.status_code

        response.headers["X-Request-ID"] = request_id

        return response

    except Exception:
        status_code = 500
        raise

    finally:
        total_ms = round(
            (time.perf_counter() - started) * 1000,
            2,
        )

        timings = get_stage_timings()

        log_event(
            "http_request_completed",
            status=(
                "success"
                if status_code < 400
                else "rejected"
                if status_code < 500
                else "error"
            ),
            status_code=status_code,
            duration_ms=total_ms,
            timings_ms=timings,
        )

        end_request(tokens)


@app.exception_handler(genai_errors.APIError)
async def gemini_error_handler(
    request: Request,
    exc: genai_errors.APIError,
):
    """Log the Gemini error category and return a generic service failure."""
    log_event(
        "downstream_service_error",
        level="error",
        stage="gemini",
        error_type=type(exc).__name__,
    )

    return JSONResponse(
        status_code=503,
        content={"detail": ("AI inference is temporarily unavailable")},
    )


@app.exception_handler(gcp_errors.GoogleAPICallError)
async def google_cloud_error_handler(
    request: Request,
    exc: gcp_errors.GoogleAPICallError,
):
    """Log a Google Cloud dependency failure and return HTTP 503."""
    log_event(
        "downstream_service_error",
        level="error",
        stage="google_cloud",
        error_type=type(exc).__name__,
    )

    return JSONResponse(
        status_code=503,
        content={"detail": ("A required Google Cloud service is unavailable")},
    )


class QueryRequest(BaseModel):
    """Validate one end-user RAG question."""

    question: str = Field(min_length=1, max_length=2000)


class Source(BaseModel):
    """Identify one retrieved source exposed in an API response."""

    document_id: str
    chunk_id: str
    title: str


class QueryResponse(BaseModel):
    """Return a grounded answer and its retrieved sources."""

    answer: str
    sources: list[Source]


@app.get("/health")
def health():
    """Report that the API process is running."""
    return {
        "status": "healthy",
        "service": "cloudguard-ai",
    }


@app.post("/query", response_model=QueryResponse)
def query(
    request: QueryRequest,
    identity: Annotated[Identity, Depends(get_identity)],
    rag: Annotated[RAGService, Depends(get_rag_service)],
):
    """Answer an authenticated question using authorized RAG context."""

    try:
        result = rag.answer(
            question=request.question,
            role=identity.role,
        )

    except SecurityBlockedError:
        raise HTTPException(
            status_code=403,
            detail="Request blocked by security policy",
        ) from None

    except (SecurityInspectionError, PermissionError):
        raise HTTPException(
            status_code=503,
            detail="Request could not be processed securely",
        ) from None

    return QueryResponse(
        answer=result.answer,
        sources=[
            Source(
                document_id=chunk.document_id,
                chunk_id=chunk.chunk_id,
                title=chunk.title,
            )
            for chunk in result.sources
        ],
    )


logger = logging.getLogger(__name__)

SMOKE_TEST_PROMPT = (
    "Explain in two short sentences why least-privilege "
    "IAM is important for an enterprise AI application."
)


class ModelTestResponse(BaseModel):
    """Describe the result and usage of a model connectivity test."""

    request_id: str
    answer: str
    model: str
    latency_ms: float
    input_tokens: int | None
    output_tokens: int | None
    total_tokens: int | None


def require_test_endpoints_enabled() -> None:
    """Hide model-backed test endpoints unless explicitly enabled."""
    if not get_settings().enable_model_test:
        raise HTTPException(
            status_code=404,
            detail="Not found",
        )


@app.post(
    "/model-test",
    response_model=ModelTestResponse,
    dependencies=[Depends(require_test_endpoints_enabled)],
)
def model_test(
    service: Annotated[
        GeminiService,
        Depends(get_gemini_service),
    ],
):
    """Run a fixed-prompt Gemini smoke test and return usage metadata."""
    request_id = str(uuid4())

    try:
        result = service.generate(SMOKE_TEST_PROMPT)

    # Translate failures from the external model SDK into a stable API response.
    except Exception as exc:  # noqa: BLE001
        logger.error(
            "model_test_failed request_id=%s error_type=%s",
            request_id,
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=502,
            detail="Model inference failed",
        ) from None

    logger.info(
        "model_test_success request_id=%s model=%s "
        "latency_ms=%.2f input_tokens=%s output_tokens=%s",
        request_id,
        result.model,
        result.latency_ms,
        result.input_tokens,
        result.output_tokens,
    )

    return ModelTestResponse(
        request_id=request_id,
        answer=result.answer,
        model=result.model,
        latency_ms=result.latency_ms,
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
        total_tokens=result.total_tokens,
    )


RAG_TEST_QUESTION = "How many days per week can employees work remotely?"


class RAGTestResponse(BaseModel):
    """Describe the result of the fixed cloud RAG smoke test."""

    question: str
    answer: str
    sources: list[Source]
    model: str | None
    input_tokens: int | None
    output_tokens: int | None


@app.post(
    "/rag-test",
    response_model=RAGTestResponse,
    dependencies=[Depends(require_test_endpoints_enabled)],
)
def rag_test(
    retriever: Annotated[
        BigQueryRetriever,
        Depends(get_bigquery_retriever),
    ],
    gemini: Annotated[
        GeminiService,
        Depends(get_gemini_service),
    ],
):
    """Exercise the cloud retrieval and generation path with a fixed question."""
    service = RAGService(
        retriever=retriever,
        gemini=gemini,
    )

    result = service.answer(
        question=RAG_TEST_QUESTION,
        role=Role.EMPLOYEE,
    )

    return RAGTestResponse(
        question=RAG_TEST_QUESTION,
        answer=result.answer,
        sources=[
            Source(
                document_id=chunk.document_id,
                chunk_id=chunk.chunk_id,
                title=chunk.title,
            )
            for chunk in result.sources
        ],
        model=(result.model_result.model if result.model_result else None),
        input_tokens=(
            result.model_result.input_tokens if result.model_result else None
        ),
        output_tokens=(
            result.model_result.output_tokens if result.model_result else None
        ),
    )
