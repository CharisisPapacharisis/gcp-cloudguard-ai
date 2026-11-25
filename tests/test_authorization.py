import pytest

from app.security.authorization import (
    Classification,
    Role,
    can_access,
)


@pytest.mark.parametrize(
    "role,classification,expected",
    [
        (Role.EMPLOYEE, Classification.INTERNAL, True),
        (Role.EMPLOYEE, Classification.CONFIDENTIAL_RISK, False),
        (Role.EMPLOYEE, Classification.COMPLIANCE, False),
        (Role.RISK_ANALYST, Classification.CONFIDENTIAL_RISK, True),
        (Role.RISK_ANALYST, Classification.COMPLIANCE, False),
        (Role.COMPLIANCE_OFFICER, Classification.COMPLIANCE, True),
        (Role.COMPLIANCE_OFFICER, Classification.CONFIDENTIAL_RISK, False),
    ],
)
def test_permissions(role, classification, expected):
    """The role matrix permits only its declared classifications."""
    assert can_access(role, classification) is expected
