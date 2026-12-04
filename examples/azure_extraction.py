"""Example: Azure Blob Storage (azure://) document extraction."""

from __future__ import annotations

from pathlib import Path

from universal_docling import DocumentClient, ExtractionConfig


def run_azure_extraction(azure_uri: str, output_dir: str = "./output") -> None:
    """Extract a document from Azure Blob Storage using Managed Identity or env vars."""
    config = ExtractionConfig(output_directory=Path(output_dir), enable_fallback=True)
    client = DocumentClient(config=config)
    result = client.extract(source=azure_uri)

    print(f"Status: {result.status.value}")
    print(f"Output: {result.output_path}")
    print(f"Provider: {result.extraction_report.source_provider}")


if __name__ == "__main__":
    run_azure_extraction("azure://my-container/documents/report.docx")
