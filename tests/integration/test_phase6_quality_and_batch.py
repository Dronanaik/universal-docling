"""Integration and edge-case tests for Phase 6: batching, directory extraction, corrupted/large/duplicate files."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from universal_docling import (
    CollisionPolicy,
    DocumentClient,
    DocumentExtractionError,
    ExtractionConfig,
    VisionProviderConfig,
)
from universal_docling.core.docling_engine import DoclingEngine


class FailingConverter:
    def convert(self, source_path: str) -> Any:
        raise RuntimeError("Docling error")


def test_corrupted_office_files_never_silently_succeed(tmp_path: Path) -> None:
    corrupted_docx = tmp_path / "broken.docx"
    corrupted_docx.write_bytes(b"not-a-valid-zip-docx-payload")

    corrupted_xlsx = tmp_path / "broken.xlsx"
    corrupted_xlsx.write_bytes(b"not-a-valid-xlsx-payload")

    client = DocumentClient(
        config=ExtractionConfig(output_directory=tmp_path / "out"),
        docling_engine=DoclingEngine(converter_factory=FailingConverter),
    )

    with pytest.raises(DocumentExtractionError):
        client.extract(corrupted_docx)

    with pytest.raises(DocumentExtractionError):
        client.extract(corrupted_xlsx)


def test_large_csv_extracts_without_silent_truncation(tmp_path: Path) -> None:
    csv_path = tmp_path / "large_ledger.csv"
    row_count = 1500
    lines = ["id,account,amount"] + [f"{i},acct_{i},{i * 10}" for i in range(1, row_count + 1)]
    csv_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    client = DocumentClient(
        config=ExtractionConfig(output_directory=tmp_path / "out"),
        docling_engine=DoclingEngine(converter_factory=FailingConverter),
    )
    result = client.extract(csv_path)
    assert result.output_path == tmp_path / "out" / "large_ledger.md"
    assert "acct_1" in result.markdown_content
    assert f"acct_{row_count}" in result.markdown_content


def test_directory_and_batch_extraction_with_mixed_outcomes_and_md_only_artifacts(
    tmp_path: Path,
) -> None:
    input_dir = tmp_path / "docs"
    nested_dir = input_dir / "nested"
    nested_dir.mkdir(parents=True)

    (input_dir / "alpha.txt").write_text("Alpha document body.", encoding="utf-8")
    (nested_dir / "beta.txt").write_text("Beta nested body.", encoding="utf-8")
    (input_dir / "empty.txt").write_text("", encoding="utf-8")
    (input_dir / "unknown.binext").write_bytes(b"\x01\x02\x03")

    out_dir = tmp_path / "out"
    client = DocumentClient(config=ExtractionConfig(output_directory=out_dir))
    batch_result = client.extract_directory(input_dir, recursive=True, continue_on_error=True)

    assert batch_result.metrics.total_documents == 4
    assert batch_result.metrics.succeeded == 2
    assert batch_result.metrics.failed == 2

    generated_files = list(out_dir.iterdir())
    assert len(generated_files) == 2
    assert all(path.suffix == ".md" for path in generated_files)


def test_duplicate_filenames_with_rename_policy(tmp_path: Path) -> None:
    dir_a = tmp_path / "a"
    dir_b = tmp_path / "b"
    dir_a.mkdir()
    dir_b.mkdir()
    file_a = dir_a / "report.txt"
    file_b = dir_b / "report.txt"
    file_a.write_text("Report A content", encoding="utf-8")
    file_b.write_text("Report B content", encoding="utf-8")

    out_dir = tmp_path / "out"
    client = DocumentClient(
        config=ExtractionConfig(
            output_directory=out_dir,
            collision_policy=CollisionPolicy.RENAME,
        )
    )
    batch = client.extract_batch([file_a, file_b], max_workers=1)
    assert batch.metrics.succeeded == 2
    produced_names = sorted(path.name for path in out_dir.iterdir())
    assert produced_names == ["report.md", "report_1.md"]


def test_invalid_configurations_raise_validation_error() -> None:
    with pytest.raises(ValidationError):
        VisionProviderConfig(auth_method="unsupported_scheme")

    with pytest.raises(ValidationError):
        ExtractionConfig(extraction_timeout_seconds=-5)
