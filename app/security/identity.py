import os
from dataclasses import dataclass

from fastapi import Header, HTTPException
from google.auth.transport import requests
from google.oauth2 import id_token

from app.core.config import get_settings
from app.security.authorization import Role


@dataclass(frozen=True)
class Identity:
    """Carry a verified user identifier and trusted application role."""

    user_id: str
    role: Role


def verify_iap_token(token: str, audience: str) -> dict:
    """Verify an IAP assertion and return its authenticated identity claims."""
    claims = id_token.verify_token(
        token,
        requests.Request(),
        audience=audience,
        certs_url="https://www.gstatic.com/iap/verify/public_key",
    )

    if claims.get("iss") != "https://cloud.google.com/iap":
        raise ValueError("Invalid IAP issuer")

    if not claims.get("sub") or not claims.get("email"):
        raise ValueError("Missing identity claims")

    return claims


def _emails(name: str) -> set[str]:
    """Parse a comma-separated environment variable into normalized emails."""
    return {
        email.strip().lower()
        for email in os.getenv(name, "").split(",")
        if email.strip()
    }


def resolve_role(email: str) -> Role:
    """Resolve an email to exactly one configured application role."""
    email = email.lower()

    assignments = (
        ("IAP_EMPLOYEE_EMAILS", Role.EMPLOYEE),
        ("IAP_RISK_EMAILS", Role.RISK_ANALYST),
        ("IAP_COMPLIANCE_EMAILS", Role.COMPLIANCE_OFFICER),
    )

    roles = {role for variable, role in assignments if email in _emails(variable)}

    if len(roles) != 1:
        raise HTTPException(
            status_code=403,
            detail="User is not authorized",
        )

    return roles.pop()


def get_identity(
    x_goog_iap_jwt_assertion: str | None = Header(
        default=None,
    ),
) -> Identity:
    """Resolve a local development identity or a verified IAP identity."""
    settings = get_settings()

    if settings.app_env == "local":
        if not settings.cloudguard_local_dev or os.getenv("K_SERVICE"):
            raise HTTPException(
                status_code=503,
                detail="Local authentication disabled",
            )

        return Identity(
            user_id="local-employee",
            role=Role.EMPLOYEE,
        )

    audience = os.getenv("IAP_AUDIENCE")

    if not audience or not x_goog_iap_jwt_assertion:
        raise HTTPException(
            status_code=401,
            detail="Verified identity required",
        )

    try:
        claims = verify_iap_token(
            x_goog_iap_jwt_assertion,
            audience,
        )
    except Exception:  # noqa: BLE001
        raise HTTPException(
            status_code=401,
            detail="Invalid identity assertion",
        ) from None

    role = resolve_role(claims["email"])

    return Identity(
        user_id=claims["sub"],
        role=role,
    )
