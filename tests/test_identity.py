import pytest
from fastapi import HTTPException

from app.security.authorization import Role
from app.security.identity import resolve_role


def test_employee_mapping(monkeypatch):
    """Map an allow-listed employee email to the employee role."""
    monkeypatch.setenv(
        "IAP_EMPLOYEE_EMAILS",
        "employee@example.com",
    )
    monkeypatch.setenv("IAP_RISK_EMAILS", "")
    monkeypatch.setenv("IAP_COMPLIANCE_EMAILS", "")

    assert resolve_role("employee@example.com") == Role.EMPLOYEE


def test_unknown_user_rejected(monkeypatch):
    """Reject an email absent from every application role list."""
    monkeypatch.setenv("IAP_EMPLOYEE_EMAILS", "")
    monkeypatch.setenv("IAP_RISK_EMAILS", "")
    monkeypatch.setenv("IAP_COMPLIANCE_EMAILS", "")

    with pytest.raises(HTTPException) as exc:
        resolve_role("unknown@example.com")

    assert exc.value.status_code == 403
