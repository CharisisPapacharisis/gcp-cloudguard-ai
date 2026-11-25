from enum import StrEnum


class Role(StrEnum):
    """Enumerate trusted application roles."""

    EMPLOYEE = "employee"
    RISK_ANALYST = "risk_analyst"
    COMPLIANCE_OFFICER = "compliance_officer"


class Classification(StrEnum):
    """Enumerate supported document sensitivity classifications."""

    INTERNAL = "internal"
    CONFIDENTIAL_RISK = "confidential_risk"
    COMPLIANCE = "compliance"


ROLE_PERMISSIONS = {
    Role.EMPLOYEE: {
        Classification.INTERNAL,
    },
    Role.RISK_ANALYST: {
        Classification.INTERNAL,
        Classification.CONFIDENTIAL_RISK,
    },
    Role.COMPLIANCE_OFFICER: {
        Classification.INTERNAL,
        Classification.COMPLIANCE,
    },
}


def can_access(
    role: Role,
    classification: Classification,
) -> bool:
    """Return whether a role may access a document classification."""
    return classification in ROLE_PERMISSIONS.get(role, set())
