"""MIME type and extension mappings for supported document formats."""

from __future__ import annotations

from universal_docling.models import DocumentFormat, FormatGroup

EXTENSION_TO_FORMAT: dict[str, DocumentFormat] = {
    ".png": DocumentFormat.PNG,
    ".jpg": DocumentFormat.JPG,
    ".jpeg": DocumentFormat.JPEG,
    ".tif": DocumentFormat.TIFF,
    ".tiff": DocumentFormat.TIFF,
    ".bmp": DocumentFormat.BMP,
    ".webp": DocumentFormat.WEBP,
    ".gif": DocumentFormat.GIF,
    ".pdf": DocumentFormat.PDF,
    ".docx": DocumentFormat.DOCX,
    ".doc": DocumentFormat.DOC,
    ".odt": DocumentFormat.ODT,
    ".rtf": DocumentFormat.RTF,
    ".xlsx": DocumentFormat.XLSX,
    ".xls": DocumentFormat.XLS,
    ".csv": DocumentFormat.CSV,
    ".ods": DocumentFormat.ODS,
    ".pptx": DocumentFormat.PPTX,
    ".ppt": DocumentFormat.PPT,
    ".odp": DocumentFormat.ODP,
    ".html": DocumentFormat.HTML,
    ".htm": DocumentFormat.HTML,
    ".xhtml": DocumentFormat.HTML,
    ".xml": DocumentFormat.XML,
    ".md": DocumentFormat.MARKDOWN,
    ".markdown": DocumentFormat.MARKDOWN,
    ".txt": DocumentFormat.TXT,
    ".log": DocumentFormat.TXT,
    ".epub": DocumentFormat.EPUB,
    ".eml": DocumentFormat.EML,
    ".msg": DocumentFormat.MSG,
    ".mp3": DocumentFormat.AUDIO,
    ".wav": DocumentFormat.AUDIO,
    ".m4a": DocumentFormat.AUDIO,
    ".flac": DocumentFormat.AUDIO,
    ".ogg": DocumentFormat.AUDIO,
    ".mp4": DocumentFormat.VIDEO,
    ".mkv": DocumentFormat.VIDEO,
    ".mov": DocumentFormat.VIDEO,
    ".webm": DocumentFormat.VIDEO,
}

MIME_TO_FORMAT: dict[str, DocumentFormat] = {
    "image/png": DocumentFormat.PNG,
    "image/jpeg": DocumentFormat.JPEG,
    "image/tiff": DocumentFormat.TIFF,
    "image/bmp": DocumentFormat.BMP,
    "image/webp": DocumentFormat.WEBP,
    "image/gif": DocumentFormat.GIF,
    "application/pdf": DocumentFormat.PDF,
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": DocumentFormat.DOCX,
    "application/msword": DocumentFormat.DOC,
    "application/vnd.oasis.opendocument.text": DocumentFormat.ODT,
    "application/rtf": DocumentFormat.RTF,
    "text/rtf": DocumentFormat.RTF,
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": DocumentFormat.XLSX,
    "application/vnd.ms-excel": DocumentFormat.XLS,
    "text/csv": DocumentFormat.CSV,
    "application/vnd.oasis.opendocument.spreadsheet": DocumentFormat.ODS,
    "application/vnd.openxmlformats-officedocument.presentationml.presentation": DocumentFormat.PPTX,
    "application/vnd.ms-powerpoint": DocumentFormat.PPT,
    "application/vnd.oasis.opendocument.presentation": DocumentFormat.ODP,
    "text/html": DocumentFormat.HTML,
    "application/xhtml+xml": DocumentFormat.HTML,
    "application/xml": DocumentFormat.XML,
    "text/xml": DocumentFormat.XML,
    "text/markdown": DocumentFormat.MARKDOWN,
    "text/plain": DocumentFormat.TXT,
    "application/epub+zip": DocumentFormat.EPUB,
    "message/rfc822": DocumentFormat.EML,
    "application/vnd.ms-outlook": DocumentFormat.MSG,
}

FORMAT_TO_GROUP: dict[DocumentFormat, FormatGroup] = {
    DocumentFormat.PNG: FormatGroup.IMAGE,
    DocumentFormat.JPG: FormatGroup.IMAGE,
    DocumentFormat.JPEG: FormatGroup.IMAGE,
    DocumentFormat.TIFF: FormatGroup.IMAGE,
    DocumentFormat.BMP: FormatGroup.IMAGE,
    DocumentFormat.WEBP: FormatGroup.IMAGE,
    DocumentFormat.GIF: FormatGroup.IMAGE,
    DocumentFormat.PDF: FormatGroup.PDF,
    DocumentFormat.DOCX: FormatGroup.WORD,
    DocumentFormat.DOC: FormatGroup.WORD,
    DocumentFormat.ODT: FormatGroup.WORD,
    DocumentFormat.RTF: FormatGroup.WORD,
    DocumentFormat.XLSX: FormatGroup.EXCEL,
    DocumentFormat.XLS: FormatGroup.EXCEL,
    DocumentFormat.CSV: FormatGroup.EXCEL,
    DocumentFormat.ODS: FormatGroup.EXCEL,
    DocumentFormat.PPTX: FormatGroup.POWERPOINT,
    DocumentFormat.PPT: FormatGroup.POWERPOINT,
    DocumentFormat.ODP: FormatGroup.POWERPOINT,
    DocumentFormat.HTML: FormatGroup.TEXT,
    DocumentFormat.XML: FormatGroup.TEXT,
    DocumentFormat.MARKDOWN: FormatGroup.TEXT,
    DocumentFormat.TXT: FormatGroup.TEXT,
    DocumentFormat.EPUB: FormatGroup.OTHER,
    DocumentFormat.EML: FormatGroup.OTHER,
    DocumentFormat.MSG: FormatGroup.OTHER,
    DocumentFormat.AUDIO: FormatGroup.OTHER,
    DocumentFormat.VIDEO: FormatGroup.OTHER,
}

FORMAT_TO_MIME: dict[DocumentFormat, str] = {
    DocumentFormat.PNG: "image/png",
    DocumentFormat.JPG: "image/jpeg",
    DocumentFormat.JPEG: "image/jpeg",
    DocumentFormat.TIFF: "image/tiff",
    DocumentFormat.BMP: "image/bmp",
    DocumentFormat.WEBP: "image/webp",
    DocumentFormat.GIF: "image/gif",
    DocumentFormat.PDF: "application/pdf",
}


def resolve_format_group(doc_format: DocumentFormat) -> FormatGroup | None:
    """Return the FormatGroup for a DocumentFormat, or None if unknown."""
    return FORMAT_TO_GROUP.get(doc_format)


def resolve_mime_type(doc_format: DocumentFormat) -> str:
    """Return a MIME type for the given DocumentFormat."""
    return FORMAT_TO_MIME.get(doc_format, "application/octet-stream")
