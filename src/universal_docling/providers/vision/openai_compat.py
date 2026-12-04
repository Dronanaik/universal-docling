"""OpenAI-compatible vision adapter (OpenAI, Azure OpenAI, vLLM, Ollama)."""

from __future__ import annotations

import base64
from typing import Any

import httpx

from universal_docling.config import VisionProviderConfig
from universal_docling.exceptions import ProviderConfigurationError, VisionProviderError
from universal_docling.providers.base import VisionRequest, VisionResponse
from universal_docling.providers.http_client import RetryingHttpClient
from universal_docling.providers.vision.base_adapter import BaseVisionProvider


class OpenAiCompatibleVisionProvider(BaseVisionProvider):
    """Vision adapter for OpenAI, Azure OpenAI, vLLM, Ollama, and compatible REST APIs."""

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
        return self.config.provider or "openai_compatible"

    def resolve_endpoint_url(self) -> str:
        """Build the chat completions endpoint URL from base_url."""
        base_url = (self.config.base_url or "https://api.openai.com/v1").rstrip("/")
        if base_url.endswith("/chat/completions"):
            return base_url
        return f"{base_url}/chat/completions"

    def build_headers(self) -> dict[str, str]:
        """Build request headers using the configured authentication method."""
        headers = {"Content-Type": "application/json", **self.config.headers}
        api_key = self.config.resolve_api_key()
        if api_key:
            if self.config.auth_method == "bearer":
                headers[self.config.api_key_header] = f"Bearer {api_key}"
            elif self.config.auth_method == "api_key_header":
                headers[self.config.api_key_header] = api_key
        return headers

    def invoke_vision_model(self, request: VisionRequest) -> VisionResponse:
        if not self.config.model:
            raise ProviderConfigurationError(
                "Vision provider requires a non-empty 'model' name.",
                filename=request.filename,
                stage="vision",
            )

        encoded_image = base64.b64encode(request.image_bytes).decode("ascii")
        data_url = f"data:{request.mime_type};base64,{encoded_image}"
        payload: dict[str, Any] = {
            "model": self.config.model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": request.prompt},
                        {"type": "image_url", "image_url": {"url": data_url}},
                    ],
                }
            ],
            **self.config.extra_params,
            **request.extra_params,
        }

        response_json = self.http_client.send_json_post(
            url=self.resolve_endpoint_url(),
            payload=payload,
            headers=self.build_headers(),
            filename=request.filename,
            stage=f"vision:{self.provider_name}",
        )
        content_text = self.extract_response_text(response_json, request.filename)
        return VisionResponse(
            provider_name=self.provider_name,
            model=self.config.model,
            description=content_text,
            extracted_text=content_text,
            raw_metadata={"usage": response_json.get("usage", {})},
        )

    def extract_response_text(self, response_json: dict[str, Any], filename: str | None) -> str:
        """Extract assistant text from an OpenAI-style chat completions payload."""
        choices = response_json.get("choices")
        if not isinstance(choices, list) or not choices:
            raise VisionProviderError(
                "Vision endpoint returned no choices in response.",
                filename=filename,
                stage=f"vision:{self.provider_name}",
            )
        message = choices[0].get("message", {})
        content = message.get("content", "")
        if isinstance(content, list):
            parts = [
                str(item.get("text", ""))
                for item in content
                if isinstance(item, dict) and item.get("text")
            ]
            return "\n".join(parts).strip()
        return str(content).strip()
