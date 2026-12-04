"""Universal Docling: Provider-agnostic document extraction SDK."""

from universal_docling.client import DocumentClient
from universal_docling.config import (
    ExtractionConfig,
    FallbackConfig,
    OcrConfig,
    RetryConfig,
    StorageConfig,
    VisionProviderConfig,
)
from universal_docling.core.registry import ProviderRegistry
from universal_docling.exceptions import (
    DocumentExtractionError,
    DocumentValidationError,
    ExtractionTimeoutError,
    FallbackExtractionError,
    MarkdownGenerationError,
    OcrExtractionError,
    ProviderConfigurationError,
    StorageAuthenticationError,
    StorageProviderError,
    UnsupportedFormatError,
    VisionProviderError,
)
from universal_docling.models import (
    BatchExtractionResult,
    CollisionPolicy,
    ContentUnit,
    DocumentFormat,
    DocumentSource,
    ExtractionOutput,
    ExtractionResult,
    ExtractionStatus,
    FormatGroup,
    StorageMetadata,
    TableData,
    ValidationResult,
    VisualDescription,
)
from universal_docling.observability.extraction_report import ExtractionReport
from universal_docling.observability.metrics import BatchMetrics
from universal_docling.providers.base import (
    OcrProvider,
    OcrRequest,
    OcrResponse,
    VisionProvider,
    VisionRequest,
    VisionResponse,
)
from universal_docling.storage.base import StorageProvider
from universal_docling.storage.local import LocalStorageProvider

__all__ = [
    "BatchExtractionResult",
    "BatchMetrics",
    "CollisionPolicy",
    "ContentUnit",
    "DocumentClient",
    "DocumentExtractionError",
    "DocumentFormat",
    "DocumentSource",
    "DocumentValidationError",
    "ExtractionConfig",
    "ExtractionOutput",
    "ExtractionReport",
    "ExtractionResult",
    "ExtractionStatus",
    "ExtractionTimeoutError",
    "FallbackConfig",
    "FallbackExtractionError",
    "FormatGroup",
    "LocalStorageProvider",
    "MarkdownGenerationError",
    "OcrConfig",
    "OcrExtractionError",
    "OcrProvider",
    "OcrRequest",
    "OcrResponse",
    "ProviderConfigurationError",
    "ProviderRegistry",
    "RetryConfig",
    "StorageAuthenticationError",
    "StorageConfig",
    "StorageMetadata",
    "StorageProvider",
    "StorageProviderError",
    "TableData",
    "UnsupportedFormatError",
    "ValidationResult",
    "VisionProvider",
    "VisionProviderConfig",
    "VisionProviderError",
    "VisionRequest",
    "VisionResponse",
    "VisualDescription",
]
