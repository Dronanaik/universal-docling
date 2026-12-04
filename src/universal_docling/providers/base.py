"""Provider protocols and request/response models for Vision and OCR adapters."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from pydantic import BaseModel, Field


class VisionRequest(BaseModel):
    """Normalized request sent to a VisionProvider adapter."""

    image_bytes: bytes
    mime_type: str = "image/png"
    prompt: str = "Describe this image accurately and extract all visible text and structured data."
    task_type: str = "visual_extraction"
    filename: str | None = None
    extra_params: dict[str, Any] = Field(default_factory=dict)


class VisionResponse(BaseModel):
    """Normalized response returned by a VisionProvider adapter."""

    provider_name: str
    model: str | None = None
    description: str
    extracted_text: str | None = None
    raw_metadata: dict[str, Any] = Field(default_factory=dict)


@runtime_checkable
class VisionProvider(Protocol):
    """Common interface implemented by all AI vision provider adapters."""

    @property
    def provider_name(self) -> str:
        """Return the unique identifier for this vision provider."""
        ...

    def analyze_image(self, request: VisionRequest) -> VisionResponse:
        """Perform general image understanding and extraction."""
        ...

    def describe_image(self, request: VisionRequest) -> VisionResponse:
        """Generate a concise, accurate description of an image."""
        ...

    def interpret_diagram(self, request: VisionRequest) -> VisionResponse:
        """Interpret flowcharts, architecture diagrams, or schematic figures."""
        ...

    def interpret_chart(self, request: VisionRequest) -> VisionResponse:
        """Interpret charts, graphs, axes, legends, and numeric series."""
        ...

    def extract_visual_content(self, request: VisionRequest) -> VisionResponse:
        """Extract all meaningful visual content and text from an image."""
        ...


class OcrRequest(BaseModel):
    """Normalized request sent to an OcrProvider adapter."""

    image_bytes: bytes
    mime_type: str = "image/png"
    languages: list[str] = Field(default_factory=lambda: ["en"])
    filename: str | None = None


class OcrResponse(BaseModel):
    """Normalized response returned by an OcrProvider adapter."""

    provider_name: str
    text: str
    confidence: float | None = None
    warnings: list[str] = Field(default_factory=list)


@runtime_checkable
class OcrProvider(Protocol):
    """Common interface implemented by all OCR engine adapters."""

    @property
    def provider_name(self) -> str:
        """Return the unique identifier for this OCR provider."""
        ...

    def is_available(self) -> bool:
        """Return True if the underlying OCR library and runtime dependencies are available."""
        ...

    def extract_text(self, request: OcrRequest) -> OcrResponse:
        """Extract text from image bytes."""
        ...
