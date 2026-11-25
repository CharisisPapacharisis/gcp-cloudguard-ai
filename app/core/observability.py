import json
import logging
import os
import re
import sys
import time
from contextlib import contextmanager
from contextvars import ContextVar
from uuid import uuid4

from fastapi import Request

_request_id = ContextVar(
    "cloudguard_request_id",
    default=None,
)
_trace_id = ContextVar(
    "cloudguard_trace_id",
    default=None,
)
_stage_timings = ContextVar(
    "cloudguard_stage_timings",
    default=None,
)

_TRACE_PATTERN = re.compile(r"^[0-9a-fA-F]{32}$")

# This is an allowlist: do not log arbitrary fields
# supplied by application code.
_ALLOWED_FIELDS = {
    "event",
    "request_id",
    "stage",
    "duration_ms",
    "status",
    "status_code",
    "role",
    "source_count",
    "error_type",
    "model",
    "input_tokens",
    "output_tokens",
    "total_tokens",
    "attempt",
    "timings_ms",
}


class JsonFormatter(logging.Formatter):
    """Format application events as single-line JSON for Cloud Logging."""

    def format(self, record):
        """Serialize allowed fields and attach the current request and trace identifiers."""
        payload = {
            "severity": record.levelname,
            "message": record.getMessage(),
        }

        for field in _ALLOWED_FIELDS:
            value = getattr(record, field, None)
            if value is not None:
                payload[field] = value

        request_id = _request_id.get()
        if request_id:
            payload.setdefault(
                "request_id",
                request_id,
            )

        trace_id = _trace_id.get()
        project_id = os.getenv("GCP_PROJECT_ID")

        if trace_id and project_id:
            payload["logging.googleapis.com/trace"] = (
                f"projects/{project_id}/traces/{trace_id}"
            )

        return json.dumps(payload, default=str)


def configure_logging():
    """Configure the application logger and its stdout handler once."""
    logger = logging.getLogger("cloudguard")
    logger.setLevel(logging.INFO)
    logger.propagate = False

    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)

    return logger


logger = configure_logging()


def log_event(event, level="info", **fields):
    """Emit a structured event with allowlisted extra fields."""
    allowed = {key: value for key, value in fields.items() if key in _ALLOWED_FIELDS}

    allowed["event"] = event

    getattr(logger, level)(
        event,
        extra=allowed,
    )


def begin_request(request: Request):
    """Create request-local identifiers and an empty timing map."""
    request_id = str(uuid4())

    header = request.headers.get(
        "X-Cloud-Trace-Context",
        "",
    )

    candidate = header.split("/", 1)[0]

    trace_id = candidate if _TRACE_PATTERN.fullmatch(candidate) else None

    request_token = _request_id.set(request_id)
    trace_token = _trace_id.set(trace_id)
    timing_token = _stage_timings.set({})

    return (
        request_id,
        request_token,
        trace_token,
        timing_token,
    )


def end_request(tokens):
    """Restore the previous request context."""
    request_token, trace_token, timing_token = tokens

    _request_id.reset(request_token)
    _trace_id.reset(trace_token)
    _stage_timings.reset(timing_token)


def get_stage_timings():
    """Return a snapshot of stage durations for the current request."""
    return dict(_stage_timings.get() or {})


@contextmanager
def measure_stage(stage):
    """Record elapsed time for a stage even when it raises."""
    start = time.perf_counter()

    try:
        yield
    finally:
        duration_ms = round(
            (time.perf_counter() - start) * 1000,
            2,
        )

        timings = _stage_timings.get()

        if timings is not None:
            timings[stage] = timings.get(stage, 0) + duration_ms

        log_event(
            "rag_stage_completed",
            stage=stage,
            duration_ms=duration_ms,
        )
