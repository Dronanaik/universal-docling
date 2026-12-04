"""Storage adapters for universal-docling."""

from universal_docling.storage.azure_blob import AzureBlobStorageProvider
from universal_docling.storage.base import StorageProvider
from universal_docling.storage.gcs import GcsStorageProvider
from universal_docling.storage.http import HttpStorageProvider
from universal_docling.storage.local import LocalStorageProvider
from universal_docling.storage.s3 import S3StorageProvider

__all__ = [
    "AzureBlobStorageProvider",
    "GcsStorageProvider",
    "HttpStorageProvider",
    "LocalStorageProvider",
    "S3StorageProvider",
    "StorageProvider",
]
