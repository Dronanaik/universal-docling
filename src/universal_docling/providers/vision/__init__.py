"""Vision provider adapters and configuration factory."""

from __future__ import annotations

import httpx

from universal_docling.config import VisionProviderConfig
from universal_docling.providers.base import VisionProvider
from universal_docling.providers.vision.base_adapter import BaseVisionProvider
from universal_docling.providers.vision.custom_endpoint import (
    CustomEndpointVisionProvider,
    default_custom_request_mapper,
    default_custom_response_mapper,
)
from universal_docling.providers.vision.gemini import GeminiVisionProvider
from universal_docling.providers.vision.openai_compat import (
    OpenAiCompatibleVisionProvider,
)


def create_vision_provider(
    config: VisionProviderConfig,
    transport: httpx.BaseTransport | None = None,
) -> VisionProvider:
    """Instantiate a built-in VisionProvider adapter from VisionProviderConfig."""
    provider_key = config.provider.lower().strip()
    if provider_key == "gemini":
        return GeminiVisionProvider(config=config, transport=transport)
    if provider_key in ("openai", "azure_openai", "openai_compatible", "vllm", "ollama"):
        return OpenAiCompatibleVisionProvider(config=config, transport=transport)
    return CustomEndpointVisionProvider(config=config, transport=transport)


__all__ = [
    "BaseVisionProvider",
    "CustomEndpointVisionProvider",
    "GeminiVisionProvider",
    "OpenAiCompatibleVisionProvider",
    "create_vision_provider",
    "default_custom_request_mapper",
    "default_custom_response_mapper",
]
