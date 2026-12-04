"""Core domain models for universal-docling."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from universal_docling.observability.extraction_report import ExtractionReport
from universal_docling.observability.metrics import BatchMetrics


class FormatGroup(str, Enum):
    """Logical format families supported by the extraction pipeline."""

    IMAGE = "image"
    PDF = "pdf"
    WORD = "word"
    EXCEL = "excel"
    POWERPOINT = "powerpoint"
    TEXT = "text"
    OTHER = "other"


class DocumentFormat(str, Enum):
    """Specific file formats recognized by universal-docling."""

    PNG = "png"
    JPG = "jpg"
    JPEG = "jpeg"
    TIFF = "tiff"
    BMP = "bmp"
    WEBP = "webp"
    GIF = "gif"
    PDF = "pdf"
    DOCX = "docx"
    DOC = "doc"
    ODT = "odt"
    RTF = "rtf"
    XLSX = "xlsx"
    XLS = "xls"
    CSV = "csv"
    ODS = "ods"
    PPTX = "pptx"
    PPT = "ppt"
    ODP = "odp"
    HTML = "html"
    XML = "xml"
    MARKDOWN = "markdown"
    TXT = "txt"
    EPUB = "epub"
    EML = "eml"
    MSG = "msg"
    AUDIO = "audio"
    VIDEO = "video"
    UNKNOWN = "unknown"


class ExtractionStatus(str, Enum):
    """Outcome classification for a document extraction job."""

    SUCCESS = "success"
    PARTIAL_SUCCESS = "partial_success"
    FAILED = "failed"


class CollisionPolicy(str, Enum):
    """Policy applied when the target Markdown output file already exists."""

    FAIL = "fail"
    RENAME = "rename"
    OVERWRITE = "overwrite"


class StorageMetadata(BaseModel):
    """Metadata retrieved from a storage provider for a document."""

    provider_name: str
    source_uri: str
    filename: str
    size_bytes: int | None = None
    content_type: str | None = None
    etag: str | None = None
    last_modified: datetime | None = None


class DocumentSource(BaseModel):
    """Normalized representation of a resolved file ready for extraction."""

    source_uri: str
    local_path: Path
    original_filename: str
    storage_provider: str
    size_bytes: int
    sha256_hash: str | None = None
    content_type: str | None = None
    is_temporary: bool = False
    detected_format: DocumentFormat = DocumentFormat.UNKNOWN
    format_group: FormatGroup | None = None


class TableData(BaseModel):
    """Structured table extracted from a document unit."""

    headers: list[str] = Field(default_factory=list)
    rows: list[list[str]] = Field(default_factory=list)
    caption: str | None = None


class VisualDescription(BaseModel):
    """Visual interpretation or OCR summary attached to a document unit."""

    label: str
    description: str
    provider_name: str
    extracted_text: str | None = None


class ContentUnit(BaseModel):
    """Atomic logical unit of extracted content (page, sheet, slide, image, or section)."""

    unit_key: str
    unit_type: str = "section"
    unit_index: int = 1
    title: str | None = None
    text: str = ""
    tables: list[TableData] = Field(default_factory=list)
    visual_descriptions: list[VisualDescription] = Field(default_factory=list)
    speaker_notes: str | None = None
    engine_name: str = "docling"
    is_hidden: bool = False
    warnings: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    def has_meaningful_content(self) -> bool:
        """Return True if this unit contains non-empty text, tables, visuals, or notes."""
        if self.text.strip():
            return True
        if self.tables:
            return True
        if self.visual_descriptions:
            return True
        return bool(self.speaker_notes and self.speaker_notes.strip())


class ExtractionOutput(BaseModel):
    """Normalized result produced by an extraction engine or strategy."""

    units: list[ContentUnit] = Field(default_factory=list)
    engine_name: str
    expected_unit_count: int | None = None
    warnings: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ValidationResult(BaseModel):
    """Outcome of structural and content-quality validation."""

    is_valid: bool = True
    needs_fallback: bool = False
    missing_unit_keys: list[str] = Field(default_factory=list)
    low_quality_unit_keys: list[str] = Field(default_factory=list)
    scanned_unit_keys: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    quality_indicators: dict[str, Any] = Field(default_factory=dict)


class ExtractionResult(BaseModel):
    """Public return value of a single document extraction."""

    status: ExtractionStatus
    output_path: Path | None = None
    markdown_content: str = ""
    extraction_report: ExtractionReport
    errors: list[str] = Field(default_factory=list)


class BatchExtractionResult(BaseModel):
    """Aggregated return value of a batch or directory extraction run."""

    results: list[ExtractionResult] = Field(default_factory=list)
    metrics: BatchMetrics = Field(default_factory=BatchMetrics)
