"""Example: Custom AI vision endpoint integration."""

from __future__ import annotations

from pathlib import Path

from universal_docling import DocumentClient, ExtractionConfig, VisionProviderConfig
from universal_docling.providers.vision import CustomEndpointVisionProvider


def run_custom_vision_extraction(image_path: str, output_dir: str = "./output") -> None:
    """Extract visual content from an image using a custom REST vision endpoint."""
    vision_config = VisionProviderConfig(
        provider="custom_endpoint",
        base_url="https://my-model.example.com/v1/vision",
        api_key="${VISION_API_KEY}",
        model="my-vision-model",
        timeout_seconds=120.0,
    )
    config = ExtractionConfig(
        output_directory=Path(output_dir),
        enable_vision=True,
        enable_fallback=True,
        vision_config=vision_config,
    )
    client = DocumentClient(config=config)
    client.register_vision_provider(
        name="custom_endpoint",
        provider=CustomEndpointVisionProvider(config=vision_config),
    )

    result = client.extract(source=image_path)
    print(f"Status: {result.status.value}")
    print(f"Output: {result.output_path}")


if __name__ == "__main__":
    run_custom_vision_extraction("./documents/diagram.png")
