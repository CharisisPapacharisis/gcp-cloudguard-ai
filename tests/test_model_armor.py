import pytest

from app.security.model_armor import (
    ModelArmorService,
    SecurityBlockedError,
    SecurityInspectionError,
)


class FakeEnum:
    """Represent the named enum values returned by the cloud client."""

    def __init__(self, name):
        """Store the enum name used by the result checker."""
        self.name = name


class FakeResponse:
    """Build the minimal nested response consumed by Model Armor checks."""

    def __init__(self, match, invocation="SUCCESS"):
        """Create a response with configurable match and invocation states."""
        self.sanitization_result = type(
            "Result",
            (),
            {
                "invocation_result": FakeEnum(invocation),
                "filter_match_state": FakeEnum(match),
            },
        )()


def test_safe_content_allowed():
    """Allow content when Model Armor reports no filter match."""
    ModelArmorService.check_result(FakeResponse("NO_MATCH_FOUND"))


def test_detected_attack_blocked():
    """Block content when Model Armor reports a filter match."""
    with pytest.raises(SecurityBlockedError):
        ModelArmorService.check_result(FakeResponse("MATCH_FOUND"))


def test_partial_inspection_rejected():
    """Fail closed when Model Armor only partially inspects content."""
    with pytest.raises(SecurityInspectionError):
        ModelArmorService.check_result(
            FakeResponse(
                "NO_MATCH_FOUND",
                invocation="PARTIAL",
            )
        )


def test_unknown_state_rejected():
    """Fail closed when Model Armor returns an unspecified match state."""
    with pytest.raises(SecurityInspectionError):
        ModelArmorService.check_result(FakeResponse("FILTER_MATCH_STATE_UNSPECIFIED"))
