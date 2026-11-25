"""Run a live DLP inspection and redaction experiment on synthetic text."""

from dotenv import load_dotenv

load_dotenv()

from app.security.pii import get_pii_service


def main():
    """Exercise cloud PII inspection and redaction with synthetic data."""
    service = get_pii_service()

    text = (
        "Customer Jane Doe, email jane.doe@example.com, "
        "phone +1-415-555-2671, has requested "
        "a review of her mortgage application."
    )

    print("\n--- ORIGINAL TEXT ---")
    print(text)

    findings = service.inspect(text)

    print("\n--- DETECTED INFORMATION TYPES ---")
    for finding in findings:
        print(f"{finding['info_type']}: {finding['likelihood']}")

    redacted = service.redact(text)

    print("\n--- REDACTED TEXT ---")
    print(redacted)

    assert "jane.doe@example.com" not in redacted
    assert "EMAIL_ADDRESS" in redacted
    assert "mortgage application" in redacted

    print("\nRESULT: PASS")


if __name__ == "__main__":
    main()
