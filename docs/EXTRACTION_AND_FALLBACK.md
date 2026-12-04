# Extraction, Validation & Fallbacks

The primary goal of `universal-docling` is **minimizing content loss** across heterogeneous document formats without making the SDK fragile when a single engine struggles.

---

## 1. Supported Format Groups

Format detection combines **file extension**, **MIME content-type hints**, and **magic-byte inspection** (`%PDF-`, PNG, JPEG, TIFF, BMP, GIF, WEBP, RTF):

| Format Group | Extensions | Primary Engine | Default Fallback Chain |
| :--- | :--- | :--- | :--- |
| `pdf` | `.pdf` | IBM Docling | `pymupdf` → `pdfplumber` → `pypdf` → `ocr` |
| `image` | `.png`, `.jpg`, `.jpeg`, `.tiff`, `.bmp`, `.webp`, `.gif` | IBM Docling | `tesseract` → `rapidocr` → `easyocr` → `vision` |
| `word` | `.docx`, `.doc`, `.odt`, `.rtf` | IBM Docling | `python_docx` → `libreoffice` |
| `excel` | `.xlsx`, `.xls`, `.csv`, `.ods` | IBM Docling | `openpyxl` → `pandas` |
| `powerpoint` | `.pptx`, `.ppt`, `.odp` | IBM Docling | `python_pptx` → `ocr` |
| `text` | `.txt`, `.md`, `.html`, `.htm`, `.xhtml`, `.xml` | Stdlib / Docling | `stdlib_text` → `beautifulsoup` |
| `other` | `.epub`, `.eml`, `.msg`, audio & video | Stdlib Email / Docling | `stdlib_text` |

---

## 2. Multi-Stage Structural Validation

`ExtractionValidator` and `QualityChecker` inspect both the **source document** and the **extracted units** before deciding whether fallbacks are needed:

- **PDF**: Compares source page count (via PyMuPDF / pypdf / pypdfium2) against extracted pages, detects empty pages, and flags pages below `min_chars_per_page` (default `25`) as potential scanned pages.
- **Excel**: Compares total worksheet count—including hidden sheets—against processed sheets.
- **PowerPoint**: Compares source slide count against extracted slides.
- **Images**: Checks for empty extraction and triggers OCR or configured Vision enrichment.
- **Empty Inputs**: Zero-byte files raise `DocumentValidationError` immediately instead of silently succeeding.

---

## 3. Unit-Level Reconciliation (Zero Blind Concatenation)

When Docling succeeds partially (for example, page 1 of a PDF is digital text and page 2 is a scanned image), `FallbackManager` reconciles results **by `unit_key`** (`page-1`, `page-2`, `sheet-1`, `slide-1`):

1. Good units from the primary engine are **preserved untouched**.
2. Missing, empty, or low-quality units are **replaced** by the first fallback engine that recovers meaningful content.
3. Visual descriptions from Vision/OCR enrich existing units without duplicating text.
4. Every `ContentUnit` records its `engine_name`, exposed in `ExtractionReport.section_engine_map`:
   ```json
   {
     "page-1": "docling",
     "page-2": "ocr:tesseract"
   }
   ```

---

## 4. Configuring Fallback Priorities

Reorder, restrict, or disable fallbacks per format using `FallbackConfig`:

```python
from universal_docling import DocumentClient, ExtractionConfig, FallbackConfig

config = ExtractionConfig(
    enable_fallback=True,
    fallback_config=FallbackConfig(
        min_chars_per_page=30,
        enable_reconciliation=True,
        priorities={
            "pdf": ["pdfplumber", "pymupdf", "ocr"],
            "excel": ["openpyxl", "pandas"],
            "image": ["rapidocr", "vision"],
        },
    ),
)

client = DocumentClient(config=config)
```

To disable fallbacks completely (and propagate primary Docling errors immediately):

```python
config = ExtractionConfig(enable_fallback=False)
```

---

## 5. Format-Specific Preservation Rules

- **PDF**: Emits `<!-- Page N -->` and `## Page N` markers plus GFM tables.
- **Excel (`openpyxl` fallback)**: Preserves all sheets (including `(Hidden)` markers), expands merged cells cleanly, and retains formulas alongside evaluated values (`350 [formula: =100+250]`).
- **Word (`python-docx` fallback)**: Preserves heading levels (`#`–`######`), bullet lists, and Markdown tables.
- **PowerPoint (`python-pptx` fallback)**: Preserves slide order (`## Slide N: <Title>`), text frames, tables, `> **Speaker Notes:** ...`, and optional OCR on embedded slide images.
- **Images**: Represents visual content inline via `### Visual Content (...)` sections and extracted text—no external image files are emitted.
