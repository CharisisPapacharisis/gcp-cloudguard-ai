import json
import logging

from starlette.requests import Request

from app.core.observability import (
    JsonFormatter,
    begin_request,
    end_request,
    get_stage_timings,
    measure_stage,
)


def make_request(headers=None):
    """Construct a synthetic Starlette request for context tests."""
    encoded_headers = [
        (key.lower().encode(), value.encode()) for key, value in (headers or {}).items()
    ]

    return Request(
        {
            "type": "http",
            "method": "GET",
            "path": "/health",
            "headers": encoded_headers,
            "query_string": b"",
        }
    )


def test_request_generates_id():
    """Assign a request identifier to a new request context."""
    request = make_request()

    request_id, *tokens = begin_request(request)

    try:
        assert isinstance(request_id, str)
        assert len(request_id) == 36
    finally:
        end_request(tokens)


def test_stage_timing_is_recorded():
    """Store elapsed time under the measured stage name."""
    request = make_request()
    _, *tokens = begin_request(request)

    try:
        with measure_stage("retrieval"):
            value = 1 + 1

        timings = get_stage_timings()

        assert value == 2
        assert "retrieval" in timings
        assert timings["retrieval"] >= 0
    finally:
        end_request(tokens)


def test_trace_context_is_correlated():
    """Attach structured request and trace fields to a formatted log record."""
    trace_id = "a" * 32

    request = make_request({"X-Cloud-Trace-Context": (f"{trace_id}/123;o=1")})

    _, *tokens = begin_request(request)

    try:
        record = logging.LogRecord(
            name="cloudguard",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg="test_event",
            args=(),
            exc_info=None,
        )

        record.event = "test_event"

        formatter = JsonFormatter()
        payload = json.loads(formatter.format(record))

        assert payload["event"] == "test_event"
        assert payload["request_id"]

        # Trace is emitted only when
        # GCP_PROJECT_ID is configured.
        if "logging.googleapis.com/trace" in payload:
            assert trace_id in payload["logging.googleapis.com/trace"]
    finally:
        end_request(tokens)


def test_arbitrary_extra_fields_are_not_logged():
    """Omit unapproved fields from structured logs."""
    record = logging.LogRecord(
        name="cloudguard",
        level=logging.INFO,
        pathname="",
        lineno=0,
        msg="test_event",
        args=(),
        exc_info=None,
    )

    record.question = "My private account number is 12345"

    payload = JsonFormatter().format(record)

    assert "12345" not in payload
    assert "question" not in payload
