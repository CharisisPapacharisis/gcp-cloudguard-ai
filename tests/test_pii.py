from types import SimpleNamespace

from app.security.pii import PIIService


class FakeDLPClient:
    """Provide deterministic Sensitive Data Protection responses."""

    def inspect_content(self, request, timeout):
        """Return metadata for a synthetic email finding."""
        assert request["parent"].endswith("/locations/europe")
        assert request["inspect_config"]["include_quote"] is False

        finding = SimpleNamespace(
            info_type=SimpleNamespace(name="EMAIL_ADDRESS"),
            likelihood=5,
        )

        return SimpleNamespace(result=SimpleNamespace(findings=[finding]))

    def deidentify_content(self, request, timeout):
        """Return a synthetic redacted value."""
        assert request["parent"].endswith("/locations/europe")
        assert request["item"]["value"]

        return SimpleNamespace(item=SimpleNamespace(value="Email: EMAIL_ADDRESS"))


def test_inspect_returns_metadata_only():
    """Inspection returns finding metadata without exposing source PII."""
    service = PIIService.__new__(PIIService)
    service.parent = "projects/test/locations/europe"
    service.client = FakeDLPClient()

    findings = service.inspect("Email: jane@example.com")

    assert findings[0]["info_type"] == "EMAIL_ADDRESS"
    assert "jane@example.com" not in str(findings)


def test_redact_returns_transformed_text():
    """Redaction replaces the sensitive value in returned text."""
    service = PIIService.__new__(PIIService)
    service.parent = "projects/test/locations/europe"
    service.client = FakeDLPClient()

    result = service.redact("Email: jane@example.com")

    assert result == "Email: EMAIL_ADDRESS"
    assert "jane@example.com" not in result
