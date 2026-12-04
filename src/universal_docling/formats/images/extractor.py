"""Image format extraction strategy."""

from __future__ import annotations

from universal_docling.core.docling_engine import DoclingEngine
from universal_docling.formats.base import DoclingFormatExtractor
from universal_docling.models import FormatGroup


class ImageFormatExtractor(DoclingFormatExtractor):
    """Primary extractor for PNG, JPG, JPEG, TIFF, BMP, WEBP, and GIF images."""

    def __init__(self, docling_engine: DoclingEngine) -> None:
        super().__init__(format_group=FormatGroup.IMAGE, docling_engine=docling_engine)
