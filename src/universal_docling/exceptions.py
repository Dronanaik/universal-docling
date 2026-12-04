"""Exception hierarchy for universal-docling."""

from __future__ import annotations


class DocumentExtractionError(Exception):
    """Base exception for all document extraction failures."""

    def __init__(
        self,
        message: str,
        filename: str | None = None,
        stage: str | None = None,
    ) -> None:
        self.filename = filename
        self.stage = stage
        context_parts: list[str] = []
        if filename:
            context_parts.append(f"file={filename}")
        if stage:
            context_parts.append(f"stage={stage}")
        formatted_message = f"[{' | '.join(context_parts)}] {message}" if context_parts else message
        super().__init__(formatted_message)


class UnsupportedFormatError(DocumentExtractionError):
    """Raised when a document format is not supported by any registered extractor."""


class StorageProviderError(DocumentExtractionError):
    """Raised when reading, downloading, or inspecting a file from storage fails."""


class StorageAuthenticationError(StorageProviderError):
    """Raised when authentication or authorization with a storage provider fails."""


class ProviderConfigurationError(DocumentExtractionError):
    """Raised when provider or extraction configuration is invalid or incomplete."""


class VisionProviderError(DocumentExtractionError):
    """Raised when an AI vision provider call fails."""


class OcrExtractionError(DocumentExtractionError):
    """Raised when an OCR engine fails to extract text."""


class FallbackExtractionError(DocumentExtractionError):
    """Raised when all configured fallback extraction engines fail."""


class MarkdownGenerationError(DocumentExtractionError):
    """Raised when generating or writing the output Markdown file fails."""


class DocumentValidationError(DocumentExtractionError):
    """Raised when document input or extraction output fails validation."""


class ExtractionTimeoutError(DocumentExtractionError):
    """Raised when an extraction task or remote provider call exceeds its timeout."""
