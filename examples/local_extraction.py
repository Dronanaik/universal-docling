"""Example: Local filesystem document extraction to Markdown."""

from __future__ import annotations

from pathlib import Path

from universal_docling import CollisionPolicy, DocumentClient, ExtractionConfig


def run_local_extraction(input_file: str, output_dir: str = "./output") -> None:
    """Extract a local document to Markdown and print the extraction report."""
    config = ExtractionConfig(
        output_directory=Path(output_dir),
        collision_policy=CollisionPolicy.RENAME,
        enable_ocr=True,
        enable_fallback=True,
    )
    client = DocumentClient(config=config)
    result = client.extract(source=input_file)

    print(f"Status: {result.status.value}")
    print(f"Output: {result.output_path}")
    print(f"Report: {result.extraction_report.model_dump_json(indent=2)}")


if __name__ == "__main__":
    run_local_extraction("./documents/report.pdf")
