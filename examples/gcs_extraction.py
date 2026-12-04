"""Example: Google Cloud Storage (gs://) document extraction."""

from __future__ import annotations

from pathlib import Path

from universal_docling import DocumentClient, ExtractionConfig


def run_gcs_extraction(gcs_uri: str, output_dir: str = "./output") -> None:
    """Extract a document from GCS using Application Default Credentials."""
    config = ExtractionConfig(output_directory=Path(output_dir), enable_fallback=True)
    client = DocumentClient(config=config)
    result = client.extract(source=gcs_uri)

    print(f"Status: {result.status.value}")
    print(f"Output: {result.output_path}")
    print(f"Provider: {result.extraction_report.source_provider}")


if __name__ == "__main__":
    run_gcs_extraction("gs://my-bucket/documents/report.pdf")
