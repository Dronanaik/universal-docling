"""Tests for Phase 4 AI vision providers (Gemini, OpenAI-compatible, custom endpoints, retries)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from universal_docling import (
    DocumentClient,
    ExtractionConfig,
    FallbackConfig,
    RetryConfig,
    VisionProviderConfig,
    VisionProviderError,
    VisionRequest,
    VisionResponse,
)
from universal_docling.core.docling_engine import DoclingEngine
from universal_docling.providers.vision import (
    CustomEndpointVisionProvider,
    GeminiVisionProvider,
    OpenAiCompatibleVisionProvider,
    create_vision_provider,
)


def test_gemini_vision_provider_request_and_response() -> None:
    captured_headers: dict[str, str] = {}
    captured_body: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured_headers.update(dict(request.headers))
        captured_body.update(json.loads(request.content.decode("utf-8")))
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [{"text": "Architecture diagram showing API gateway -> Service."}]
                        }
                    }
                ]
            },
        )

    config = VisionProviderConfig(
        provider="gemini",
        model="gemini-2.0-flash",
        api_key="fake-gemini-key",
    )
    provider = GeminiVisionProvider(config=config, transport=httpx.MockTransport(handler))
    response = provider.interpret_diagram(
        VisionRequest(image_bytes=b"\x89PNG\r\n\x1a\nimg", mime_type="image/png", filename="arch.png")
    )
    assert response.provider_name == "gemini"
    assert "API gateway" in response.description
    assert captured_headers.get("x-goog-api-key") == "fake-gemini-key"
    assert "contents" in captured_body


def test_openai_compatible_vision_provider_retries_transient_503() -> None:
    call_counter = {"count": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        call_counter["count"] += 1
        if call_counter["count"] == 1:
            return httpx.Response(503, json={"error": "temporary overload"})
        return httpx.Response(
            200,
            json={
                "choices": [
                    {"message": {"content": "Bar chart showing Q1=10, Q2=20, Q3=35."}}
                ]
            },
        )

    config = VisionProviderConfig(
        provider="azure_openai",
        base_url="https://my-azure.openai.azure.com/openai/deployments/gpt4o/chat/completions",
        api_key="fake-azure-key",
        model="gpt-4o",
        auth_method="api_key_header",
        api_key_header="api-key",
        retry=RetryConfig(max_attempts=3, initial_delay_seconds=0.01, backoff_multiplier=1.0),
    )
    provider = OpenAiCompatibleVisionProvider(config=config, transport=httpx.MockTransport(handler))
    response = provider.interpret_chart(
        VisionRequest(image_bytes=b"pngbytes", mime_type="image/png", filename="chart.png")
    )
    assert call_counter["count"] == 2
    assert "Q1=10" in response.description


def test_custom_endpoint_with_non_openai_schema_mappers() -> None:
    def custom_request_mapper(
        req: VisionRequest, cfg: VisionProviderConfig
    ) -> dict[str, Any]:
        return {"input_model": cfg.model, "instruction": req.prompt, "size": len(req.image_bytes)}

    def custom_response_mapper(
        payload: dict[str, Any], cfg: VisionProviderConfig
    ) -> VisionResponse:
        return VisionResponse(
            provider_name=cfg.provider,
            model=cfg.model,
            description=payload["nested"]["caption"],
            extracted_text=payload["nested"]["ocr_text"],
        )

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        assert body["input_model"] == "internal-vl-2"
        return httpx.Response(
            200,
            json={"nested": {"caption": "Scanned receipt", "ocr_text": "Total: $99.00"}},
        )

    config = VisionProviderConfig(
        provider="my_internal_vl",
        base_url="https://internal-vl.local/infer",
        api_key="internal-token",
        model="internal-vl-2",
        auth_method="bearer",
    )
    provider = CustomEndpointVisionProvider(
        config=config,
        request_mapper=custom_request_mapper,
        response_mapper=custom_response_mapper,
        transport=httpx.MockTransport(handler),
    )
    result = provider.extract_visual_content(
        VisionRequest(image_bytes=b"abc", mime_type="image/png")
    )
    assert result.description == "Scanned receipt"
    assert result.extracted_text == "Total: $99.00"


def test_vision_provider_http_error_raises_vision_provider_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "unauthorized"})

    config = VisionProviderConfig(
        provider="openai",
        model="gpt-4o",
        api_key="bad-key",
        retry=RetryConfig(max_attempts=1),
    )
    provider = create_vision_provider(config=config, transport=httpx.MockTransport(handler))
    with pytest.raises(VisionProviderError):
        provider.describe_image(VisionRequest(image_bytes=b"abc"))


def test_document_client_with_registered_custom_vision_provider(tmp_path: Path) -> None:
    png_path = tmp_path / "diagram.png"
    png_path.write_bytes(b"\x89PNG\r\n\x1a\nfakeimage")

    class FailingConverter:
        def convert(self, source_path: str) -> Any:
            raise RuntimeError("Docling unavailable")

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"description": "Sequence diagram of payment flow", "extracted_text": "Pay -> OK"},
        )

    vision_cfg = VisionProviderConfig(
        provider="my_custom_vision",
        base_url="https://vision.example.com/analyze",
        model="custom-vl",
        auth_method="none",
    )
    custom_provider = CustomEndpointVisionProvider(
        config=vision_cfg, transport=httpx.MockTransport(handler)
    )

    client = DocumentClient(
        config=ExtractionConfig(
            output_directory=tmp_path / "out",
            enable_vision=True,
            vision_config=vision_cfg,
            fallback_config=FallbackConfig(priorities={"image": ["vision"]}),
        ),
        docling_engine=DoclingEngine(converter_factory=FailingConverter),
    )
    client.register_vision_provider("my_custom_vision", custom_provider)

    result = client.extract(png_path)
    assert "Sequence diagram of payment flow" in result.markdown_content
    assert "Pay -> OK" in result.markdown_content
    assert "vision:my_custom_vision" in result.extraction_report.fallback_engines_used
