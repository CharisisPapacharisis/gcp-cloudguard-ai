import os
from functools import lru_cache

from google.api_core.client_options import ClientOptions
from google.cloud import dlp_v2

from app.core.config import get_settings


class PIIService:
    """Detect and redact configured PII through Sensitive Data Protection."""

    def __init__(self):
        """Configure the EU processing parent and regional DLP endpoint."""
        settings = get_settings()

        if not settings.gcp_project_id:
            raise ValueError("GCP_PROJECT_ID is required")

        location = os.getenv("DLP_LOCATION", "europe")

        if location != "europe":
            raise ValueError("This lab requires EU processing")

        self.parent = f"projects/{settings.gcp_project_id}/locations/{location}"

        self.client = dlp_v2.DlpServiceClient(
            client_options=ClientOptions(api_endpoint="dlp.eu.rep.googleapis.com")
        )

    def inspect(self, text: str) -> list[dict]:
        """Return metadata for configured PII types without exposing quotes."""
        response = self.client.inspect_content(
            request={
                "parent": self.parent,
                "item": {"value": text},
                "inspect_config": {
                    "info_types": [
                        {"name": "EMAIL_ADDRESS"},
                        {"name": "PHONE_NUMBER"},
                        {"name": "PERSON_NAME"},
                    ],
                    "include_quote": False,
                },
            },
            timeout=20,
        )

        return [
            {
                "info_type": finding.info_type.name,
                "likelihood": dlp_v2.Likelihood(finding.likelihood).name,
            }
            for finding in response.result.findings
        ]

    def redact(self, text: str) -> str:
        """Replace configured PII values with their information-type labels."""
        response = self.client.deidentify_content(
            request={
                "parent": self.parent,
                "item": {"value": text},
                "inspect_config": {
                    "info_types": [
                        {"name": "EMAIL_ADDRESS"},
                        {"name": "PHONE_NUMBER"},
                        {"name": "PERSON_NAME"},
                    ],
                },
                "deidentify_config": {
                    "info_type_transformations": {
                        "transformations": [
                            {
                                "primitive_transformation": {
                                    "replace_with_info_type_config": {}
                                }
                            }
                        ]
                    }
                },
            },
            timeout=20,
        )

        return response.item.value


@lru_cache
def get_pii_service() -> PIIService:
    """Return the process-wide cached PII inspection service."""
    return PIIService()
