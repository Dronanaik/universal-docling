"""Google Gemini REST vision provider adapter (via httpx, no vendor SDK coupling)."""

from __future__ import annotations

import base64
from typing import Any

import httpx

from universal_docling.config import VisionProviderConfig
from universal_docling.exceptions import ProviderConfigurationError, VisionProviderError
from universal_docling.providers.base import VisionRequest, VisionResponse
from universal_docling.providers.http_client import RetryingHttpClient
from universal_docling.providers.vision.base_adapter import BaseVisionProvider


class GeminiVisionProvider(BaseVisionProvider):
    """Vision adapter calling the Google Gemini REST generateContent endpoint via httpx."""

    def __init__(
        self,
        config: VisionProviderConfig,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.config = config
        self.http_client = RetryingHttpClient(
            timeout_seconds=config.timeout_seconds,
            retry_config=config.retry,
            transport=transport,
        )

    @property
    def provider_name(self) -> str:
        return "gemini"

    def resolve_endpoint_url(self) -> str:
        """Build the Gemini generateContent URL."""
        base_url = (
            self.config.base_url or "https://generativelanguage.googleapis.com/v1beta"
        ).rstrip("/")
        model_name = self.config.model or "gemini-2.0-flash"
        return f"{base_url}/models/{model_name}:generateContent"

    def invoke_vision_model(self, request: VisionRequest) -> VisionResponse:
        api_key = self.config.resolve_api_key()
        if not api_key:
            raise ProviderConfigurationError(
                "Gemini vision provider requires an API key configured via 'api_key' or '${ENV_VAR}'.",
                filename=request.filename,
                stage="vision:gemini",
            )

        encoded_image = base64.b64encode(request.image_bytes).decode("ascii")
        payload: dict[str, Any] = {
            "contents": [
                {
                    "parts": [
                        {"text": request.prompt},
                        {
                            "inline_data": {
                                "mime_type": request.mime_type,
                                "data": encoded_image,
                            }
                        },
                    ]
                }
            ]
        }
        if self.config.extra_params:
            payload["generationConfig"] = self.config.extra_params

        headers = {"Content-Type": "application/json", "x-goog-api-key": api_key, **self.config.headers}
        response_json = self.http_client.send_json_post(
            url=self.resolve_endpoint_url(),
            payload=payload,
            headers=headers,
            filename=request.filename,
            stage="vision:gemini",
        )
        content_text = self.extract_gemini_text(response_json, request.filename)
        return VisionResponse(
            provider_name=self.provider_name,
            model=self.config.model or "gemini-2.0-flash",
            description=content_text,
            extracted_text=content_text,
            raw_metadata={"usageMetadata": response_json.get("usageMetadata", {})},
        )

    def extract_gemini_text(self, response_json: dict[str, Any], filename: str | None) -> str:
        """Extract generated text from a Gemini generateContent JSON payload."""
        candidates = response_json.get("candidates")
        if not isinstance(candidates, list) or not candidates:
            raise VisionProviderError(
                "Gemini vision endpoint returned no candidates.",
                filename=filename,
                stage="vision:gemini",
            )
        parts = candidates[0].get("content", {}).get("parts", [])
        text_parts = [str(part.get("text", "")) for part in parts if isinstance(part, dict) and part.get("text")]
        return "\n".join(text_parts).strip()
