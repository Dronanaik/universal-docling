"""Base vision adapter implementing task-specific visual extraction methods."""

from __future__ import annotations

from abc import ABC, abstractmethod

from universal_docling.providers.base import VisionRequest, VisionResponse

TASK_PROMPTS: dict[str, str] = {
    "analyze": (
        "Analyze this image thoroughly. Describe the visual content and transcribe all visible text."
    ),
    "describe": (
        "Provide a clear, accurate description of this image suitable for Markdown documentation."
    ),
    "diagram": (
        "Interpret this diagram. List all components, labels, relationships, and directional flows."
    ),
    "chart": (
        "Interpret this chart or graph. Include the title, axes, legend, data series, and key trends."
    ),
    "visual_extraction": (
        "Extract all visible text, tables, labels, and structured visual details from this image."
    ),
}


class BaseVisionProvider(ABC):
    """Abstract base class shared by built-in HTTP vision adapters."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Return the unique identifier for this vision provider."""

    @abstractmethod
    def invoke_vision_model(self, request: VisionRequest) -> VisionResponse:
        """Send a normalized VisionRequest to the backing model endpoint."""

    def analyze_image(self, request: VisionRequest) -> VisionResponse:
        """Perform general image understanding and extraction."""
        enriched = request.model_copy(
            update={"task_type": "analyze", "prompt": request.prompt or TASK_PROMPTS["analyze"]}
        )
        return self.invoke_vision_model(enriched)

    def describe_image(self, request: VisionRequest) -> VisionResponse:
        """Generate a concise, accurate description of an image."""
        enriched = request.model_copy(
            update={"task_type": "describe", "prompt": TASK_PROMPTS["describe"]}
        )
        return self.invoke_vision_model(enriched)

    def interpret_diagram(self, request: VisionRequest) -> VisionResponse:
        """Interpret flowcharts, architecture diagrams, or schematic figures."""
        enriched = request.model_copy(
            update={"task_type": "diagram", "prompt": TASK_PROMPTS["diagram"]}
        )
        return self.invoke_vision_model(enriched)

    def interpret_chart(self, request: VisionRequest) -> VisionResponse:
        """Interpret charts, graphs, axes, legends, and numeric series."""
        enriched = request.model_copy(
            update={"task_type": "chart", "prompt": TASK_PROMPTS["chart"]}
        )
        return self.invoke_vision_model(enriched)

    def extract_visual_content(self, request: VisionRequest) -> VisionResponse:
        """Extract all meaningful visual content and text from an image."""
        enriched = request.model_copy(
            update={
                "task_type": "visual_extraction",
                "prompt": request.prompt or TASK_PROMPTS["visual_extraction"],
            }
        )
        return self.invoke_vision_model(enriched)
