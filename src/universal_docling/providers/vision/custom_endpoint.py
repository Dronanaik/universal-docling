"""Schema-agnostic custom HTTP vision endpoint adapter."""

from __future__ import annotations

import base64
from collections.abc import Callable
from typing import Any

import httpx

from universal_docling.config import VisionProviderConfig
from universal_docling.exceptions import ProviderConfigurationError, VisionProviderError
from universal_docling.providers.base import VisionRequest, VisionResponse
from universal_docling.providers.http_client import RetryingHttpClient
from universal_docling.providers.vision.base_adapter import BaseVisionProvider


def default_custom_request_mapper(
    request: VisionRequest, config: VisionProviderConfig
) -> dict[str, Any]:
    """Default JSON request payload builder for custom vision endpoints."""
    return {
        "model": config.model,
        "prompt": request.prompt,
        "task_type": request.task_type,
        "mime_type": request.mime_type,
        "image_base64": base64.b64encode(request.image_bytes).decode("ascii"),
        **config.extra_params,
        **request.extra_params,
    }


def default_custom_response_mapper(
    response_json: dict[str, Any], config: VisionProviderConfig
) -> VisionResponse:
    """Default JSON response parser supporting common custom endpoint schemas."""
    if "choices" in response_json and isinstance(response_json["choices"], list):
        choices = response_json["choices"]
        if choices:
            content = str(choices[0].get("message", {}).get("content", "")).strip()
            return VisionResponse(
                provider_name=config.provider,
                model=config.model,
                description=content,
                extracted_text=content,
            )

    description = (
        response_json.get("description")
        or response_json.get("text")
        or response_json.get("output")
        or response_json.get("result")
    )
    if description is None:
        raise VisionProviderError(
            "Unable to parse custom vision endpoint response; provide a custom response_mapper.",
            stage=f"vision:{config.provider}",
        )
    extracted_text = response_json.get("extracted_text")
    return VisionResponse(
        provider_name=config.provider,
        model=config.model,
        description=str(description).strip(),
        extracted_text=str(extracted_text).strip() if extracted_text is not None else str(description).strip(),
    )


class CustomEndpointVisionProvider(BaseVisionProvider):
    """Flexible REST adapter for arbitrary self-hosted or non-OpenAI vision endpoints."""

    def __init__(
        self,
        config: VisionProviderConfig,
        request_mapper: Callable[[VisionRequest, VisionProviderConfig], dict[str, Any]] | None = None,
        response_mapper: Callable[[dict[str, Any], VisionProviderConfig], VisionResponse] | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.config = config
        self.request_mapper = request_mapper or default_custom_request_mapper
        self.response_mapper = response_mapper or default_custom_response_mapper
        self.http_client = RetryingHttpClient(
            timeout_seconds=config.timeout_seconds,
            retry_config=config.retry,
            transport=transport,
        )

    @property
    def provider_name(self) -> str:
        return self.config.provider or "custom_endpoint"

    def build_headers_and_params(self) -> tuple[dict[str, str], dict[str, str]]:
        """Build authentication headers and query parameters from configuration."""
        headers = {"Content-Type": "application/json", **self.config.headers}
        params: dict[str, str] = {}
        api_key = self.config.resolve_api_key()
        if api_key:
            if self.config.auth_method == "bearer":
                headers[self.config.api_key_header] = f"Bearer {api_key}"
            elif self.config.auth_method == "api_key_header":
                headers[self.config.api_key_header] = api_key
            elif self.config.auth_method == "basic":
                headers[self.config.api_key_header] = f"Basic {api_key}"
            elif self.config.auth_method == "query_param":
                params["api_key"] = api_key
        return headers, params

    def invoke_vision_model(self, request: VisionRequest) -> VisionResponse:
        if not self.config.base_url:
            raise ProviderConfigurationError(
                "Custom vision endpoint requires a non-empty 'base_url'.",
                filename=request.filename,
                stage=f"vision:{self.provider_name}",
            )
        headers, params = self.build_headers_and_params()
        payload = self.request_mapper(request, self.config)
        response_json = self.http_client.send_json_post(
            url=self.config.base_url,
            payload=payload,
            headers=headers,
            params=params,
            filename=request.filename,
            stage=f"vision:{self.provider_name}",
        )
        return self.response_mapper(response_json, self.config)
