import os

from google.api_core.client_options import ClientOptions
from google.cloud import modelarmor_v1

from app.core.config import get_settings


class SecurityBlockedError(Exception):
    """Content matched a configured security filter."""


class SecurityInspectionError(Exception):
    """Security inspection failed or was incomplete."""


class ModelArmorService:
    """Inspect prompts and responses with a configured Model Armor template."""

    def __init__(self):
        """Configure the regional Model Armor client and template name."""
        settings = get_settings()

        if not settings.gcp_project_id:
            raise ValueError("GCP_PROJECT_ID is required")

        location = os.getenv(
            "MODEL_ARMOR_LOCATION",
            "europe-west4",
        )

        template = os.getenv(
            "MODEL_ARMOR_TEMPLATE",
            "cloudguard-ai-security",
        )

        self.template_name = (
            f"projects/{settings.gcp_project_id}"
            f"/locations/{location}"
            f"/templates/{template}"
        )

        self.client = modelarmor_v1.ModelArmorClient(
            client_options=ClientOptions(
                api_endpoint=(f"modelarmor.{location}.rep.googleapis.com")
            )
        )

    @staticmethod
    def check_result(response) -> None:
        """Fail closed on blocked, incomplete, or unexpected inspection results."""
        result = response.sanitization_result

        invocation = result.invocation_result.name
        match = result.filter_match_state.name

        if invocation != "SUCCESS":
            raise SecurityInspectionError(f"Inspection incomplete: {invocation}")

        if match == "MATCH_FOUND":
            raise SecurityBlockedError("Content matched a security filter")

        if match != "NO_MATCH_FOUND":
            raise SecurityInspectionError(f"Unexpected filter state: {match}")

    def inspect_prompt(self, text: str) -> None:
        """Inspect user or retrieved text before it reaches Gemini."""
        request = modelarmor_v1.SanitizeUserPromptRequest(
            name=self.template_name,
            user_prompt_data=modelarmor_v1.DataItem(text=text),
        )

        try:
            response = self.client.sanitize_user_prompt(
                request=request,
                timeout=15,
            )
        except Exception as exc:
            raise SecurityInspectionError("Prompt inspection unavailable") from exc

        self.check_result(response)

    def inspect_response(self, text: str) -> None:
        """Inspect generated text before returning it to the caller."""
        request = modelarmor_v1.SanitizeModelResponseRequest(
            name=self.template_name,
            model_response_data=modelarmor_v1.DataItem(text=text),
        )

        try:
            response = self.client.sanitize_model_response(
                request=request,
                timeout=15,
            )
        except Exception as exc:
            raise SecurityInspectionError("Response inspection unavailable") from exc

        self.check_result(response)
