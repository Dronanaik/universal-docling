"""Unit tests for Phase 1 foundation: models, config, exceptions, registry, local storage."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from universal_docling import (
    CollisionPolicy,
    ContentUnit,
    DocumentExtractionError,
    ExtractionConfig,
    LocalStorageProvider,
    ProviderConfigurationError,
    ProviderRegistry,
    StorageProviderError,
    VisionProviderConfig,
)
from universal_docling.observability.logging import redact_sensitive_text
from universal_docling.utils.hashing import compute_file_sha256


def test_no_leading_underscore_in_user_defined_symbols() -> None:
    """Enforce Section 12 naming rule: no user-defined function, method, or class starts with '_'."""
    package_root = Path(__file__).resolve().parents[2] / "src" / "universal_docling"
    violations: list[str] = []
    for py_file in sorted(package_root.rglob("*.py")):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                name = node.name
                is_dunder = name.startswith("__") and name.endswith("__")
                if name.startswith("_") and not is_dunder:
                    violations.append(f"{py_file.name}:{node.lineno}:{name}")
    assert violations == [], f"Leading underscore violations found: {violations}"


def test_config_defaults_and_env_resolution(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TEST_VISION_KEY", "secret-vision-123")
    config = ExtractionConfig(
        output_directory="./custom_out",
        collision_policy=CollisionPolicy.RENAME,
        vision_config={
            "provider": "custom_endpoint",
            "base_url": "https://example.com/v1",
            "api_key": "${TEST_VISION_KEY}",
            "model": "vision-v1",
            "timeout": 90,
        },
    )
    assert config.output_directory == Path("./custom_out")
    assert config.vision_config is not None
    assert config.vision_config.timeout_seconds == 90.0
    assert config.vision_config.resolve_api_key() == "secret-vision-123"


def test_missing_env_var_raises_configuration_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MISSING_VISION_KEY", raising=False)
    vision_config = VisionProviderConfig(api_key="${MISSING_VISION_KEY}")
    with pytest.raises(ProviderConfigurationError):
        vision_config.resolve_api_key()


def test_exception_context_and_cause_preservation() -> None:
    root_cause = ValueError("corrupted stream")
    try:
        try:
            raise root_cause
        except ValueError as exc:
            raise DocumentExtractionError(
                "Extraction failed", filename="report.pdf", stage="docling"
            ) from exc
    except DocumentExtractionError as captured:
        assert "file=report.pdf" in str(captured)
        assert "stage=docling" in str(captured)
        assert captured.__cause__ is root_cause


def test_local_storage_provider_operations(tmp_path: Path) -> None:
    sample_file = tmp_path / "sample.txt"
    sample_file.write_text("hello universal docling", encoding="utf-8")

    provider = LocalStorageProvider()
    assert provider.supports_source(str(sample_file))
    assert provider.supports_source(sample_file.as_uri())
    assert not provider.supports_source("gs://bucket/file.pdf")
    assert provider.exists(str(sample_file))
    assert provider.resolve_filename(str(sample_file)) == "sample.txt"

    metadata = provider.get_metadata(str(sample_file))
    assert metadata.provider_name == "local"
    assert metadata.size_bytes == len("hello universal docling")

    assert provider.read_bytes(str(sample_file)) == b"hello universal docling"
    copied_path = provider.download_to_path(str(sample_file), tmp_path / "copy" / "sample.txt")
    assert copied_path.read_text(encoding="utf-8") == "hello universal docling"
    assert len(compute_file_sha256(copied_path)) == 64


def test_local_storage_missing_file_raises_storage_error(tmp_path: Path) -> None:
    provider = LocalStorageProvider()
    missing = tmp_path / "does_not_exist.pdf"
    assert not provider.exists(str(missing))
    with pytest.raises(StorageProviderError):
        provider.read_bytes(str(missing))


def test_registry_storage_resolution() -> None:
    registry = ProviderRegistry()
    registry.register_storage_provider("local", LocalStorageProvider())
    resolved = registry.resolve_storage_provider("./sample.pdf")
    assert resolved.provider_name == "local"
    with pytest.raises(StorageProviderError):
        registry.resolve_storage_provider("s3://bucket/key.pdf")


def test_content_unit_meaningful_content_and_redaction() -> None:
    empty_unit = ContentUnit(unit_key="page-1", unit_type="page", unit_index=1, text="   ")
    assert not empty_unit.has_meaningful_content()
    populated_unit = ContentUnit(unit_key="page-2", unit_type="page", unit_index=2, text="Hello")
    assert populated_unit.has_meaningful_content()

    redacted = redact_sensitive_text("Authorization: Bearer sk-1234567890abcdef api_key=mysecret")
    assert "sk-1234567890abcdef" not in redacted
    assert "mysecret" not in redacted
    assert "[REDACTED]" in redacted
