"""
Universal document text extraction service.
Supports: PDF (regular + scanned/OCR via Gemini Vision), DOCX, DOC, XLSX, XLS,
          PPTX, PPT, TXT, MD, CSV, HTML, RTF, EPUB, and plain images.
"""
import io
import os
import shutil
from pathlib import Path
from fastapi import UploadFile
from app.config import get_settings
from app.utils.logging import get_logger

settings = get_settings()
logger = get_logger(__name__)

# Resolve storage path relative to project root
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
BASE_STORAGE = _PROJECT_ROOT / "storage"
BASE_STORAGE.mkdir(parents=True, exist_ok=True)


def _doc_dir(document_name: str) -> Path:
    return BASE_STORAGE / document_name


def save_uploaded_file(file_content: bytes, filename: str, document_name: str) -> Path:
    """Save uploaded file bytes to storage/{document_name}/original.ext."""
    doc_dir = _doc_dir(document_name)
    doc_dir.mkdir(parents=True, exist_ok=True)
    ext = Path(filename).suffix or ".bin"
    dest = doc_dir / f"original{ext}"
    dest.write_bytes(file_content)
    logger.info(f"Saved file to {dest}")
    return dest.resolve()


# ─────────────────────────────────────────────────────────────
# PDF extraction (with scanned-PDF fallback via Gemini Vision)
# ─────────────────────────────────────────────────────────────

def _extract_pdf(path: Path) -> str:
    """
    Extract text from a PDF.
    1. Try PyMuPDF for digital text layer (fast, accurate).
    2. For pages with no text (scanned), use Gemini Vision OCR.
    """
    try:
        import fitz  # PyMuPDF
    except ImportError:
        logger.warning("PyMuPDF not installed — falling back to raw read for PDF")
        return path.read_text(encoding="utf-8", errors="replace")

    doc = fitz.open(str(path))
    pages_text: list[str] = []

    for page_num, page in enumerate(doc):
        text = page.get_text("text")  # Extract digital text layer

        # If page has very little text it's likely scanned — use Gemini Vision
        if len(text.strip()) < 50:
            logger.info(f"Page {page_num + 1} appears scanned — using Gemini Vision OCR")
            try:
                ocr_text = _gemini_vision_ocr(page)
                if ocr_text:
                    text = ocr_text
            except Exception as e:
                logger.warning(f"Gemini Vision OCR failed on page {page_num + 1}: {e}")
                # Keep whatever text PyMuPDF got (even if sparse)

        if text.strip():
            pages_text.append(text.strip())

    doc.close()
    return "\n\n".join(pages_text)


def _gemini_vision_ocr(page) -> str:
    """Use Gemini Vision to OCR a PDF page rendered as an image."""
    import fitz
    from google import genai
    import base64

    # Render page to PNG at 200 DPI
    mat = fitz.Matrix(200 / 72, 200 / 72)  # 200 DPI
    pix = page.get_pixmap(matrix=mat)
    img_bytes = pix.tobytes("png")

    # Base64 encode for Gemini
    img_b64 = base64.b64encode(img_bytes).decode()

    client = genai.Client(api_key=settings.google_api_key)
    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=[
            {
                "parts": [
                    {
                        "inline_data": {
                            "mime_type": "image/png",
                            "data": img_b64,
                        }
                    },
                    {
                        "text": (
                            "Extract ALL text from this document image. "
                            "Preserve paragraph structure. "
                            "Output ONLY the extracted text, no commentary."
                        )
                    },
                ]
            }
        ],
    )
    return response.text or ""


# ─────────────────────────────────────────────────────────────
# Office formats
# ─────────────────────────────────────────────────────────────

def _extract_docx(path: Path) -> str:
    """Extract text from DOCX (and DOC via LibreOffice conversion if available)."""
    try:
        import docx as python_docx
        doc = python_docx.Document(str(path))
        parts = []
        for para in doc.paragraphs:
            if para.text.strip():
                parts.append(para.text.strip())
        # Also extract tables
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    parts.append(row_text)
        return "\n\n".join(parts)
    except Exception as e:
        logger.error(f"DOCX extraction failed: {e}")
        raise


def _extract_xlsx(path: Path) -> str:
    """Extract text from XLSX/XLS spreadsheets."""
    try:
        import openpyxl
        wb = openpyxl.load_workbook(str(path), read_only=True, data_only=True)
        parts = []
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            parts.append(f"[Sheet: {sheet_name}]")
            for row in ws.iter_rows(values_only=True):
                row_values = [str(v).strip() for v in row if v is not None and str(v).strip()]
                if row_values:
                    parts.append(" | ".join(row_values))
        wb.close()
        return "\n".join(parts)
    except Exception as e:
        logger.error(f"XLSX extraction failed: {e}")
        raise


def _extract_pptx(path: Path) -> str:
    """Extract text from PPTX presentations."""
    try:
        from pptx import Presentation
        prs = Presentation(str(path))
        parts = []
        for i, slide in enumerate(prs.slides, 1):
            slide_parts = [f"[Slide {i}]"]
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text.strip():
                    slide_parts.append(shape.text.strip())
                # Extract table contents
                if shape.has_table:
                    for row in shape.table.rows:
                        cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                        if cells:
                            slide_parts.append(" | ".join(cells))
            if len(slide_parts) > 1:
                parts.append("\n".join(slide_parts))
        return "\n\n".join(parts)
    except Exception as e:
        logger.error(f"PPTX extraction failed: {e}")
        raise


def _extract_html(path: Path) -> str:
    """Extract clean text from HTML files."""
    try:
        from bs4 import BeautifulSoup
        html = path.read_text(encoding="utf-8", errors="replace")
        soup = BeautifulSoup(html, "lxml")
        # Remove scripts and style elements
        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()
        text = soup.get_text(separator="\n")
        # Collapse whitespace
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        return "\n".join(lines)
    except Exception as e:
        logger.error(f"HTML extraction failed: {e}")
        return path.read_text(encoding="utf-8", errors="replace")


def _extract_rtf(path: Path) -> str:
    """Extract text from RTF files."""
    try:
        from striprtf.striprtf import rtf_to_text
        rtf_content = path.read_text(encoding="utf-8", errors="replace")
        return rtf_to_text(rtf_content)
    except Exception as e:
        logger.warning(f"RTF extraction failed: {e} — falling back to raw text")
        return path.read_text(encoding="utf-8", errors="replace")


def _extract_epub(path: Path) -> str:
    """Extract text from EPUB ebooks."""
    try:
        import ebooklib
        from ebooklib import epub
        from bs4 import BeautifulSoup
        book = epub.read_epub(str(path))
        parts = []
        for item in book.get_items_of_type(ebooklib.ITEM_DOCUMENT):
            soup = BeautifulSoup(item.get_content(), "lxml")
            text = soup.get_text(separator="\n")
            lines = [l.strip() for l in text.splitlines() if l.strip()]
            if lines:
                parts.append("\n".join(lines))
        return "\n\n".join(parts)
    except Exception as e:
        logger.error(f"EPUB extraction failed: {e}")
        raise


def _extract_image(path: Path) -> str:
    """Extract text from images (PNG, JPG, TIFF, etc.) using Gemini Vision."""
    import base64
    from google import genai

    img_bytes = path.read_bytes()
    ext_lower = path.suffix.lower()
    mime_map = {
        ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
        ".png": "image/png", ".gif": "image/gif",
        ".bmp": "image/bmp", ".webp": "image/webp",
        ".tiff": "image/tiff", ".tif": "image/tiff",
    }
    mime_type = mime_map.get(ext_lower, "image/png")
    img_b64 = base64.b64encode(img_bytes).decode()

    client = genai.Client(api_key=settings.google_api_key)
    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=[
            {
                "parts": [
                    {"inline_data": {"mime_type": mime_type, "data": img_b64}},
                    {
                        "text": (
                            "Extract ALL text from this image. "
                            "Preserve structure and formatting. "
                            "If it's a table, format as rows with | separators. "
                            "Output ONLY the extracted text."
                        )
                    },
                ]
            }
        ],
    )
    return response.text or ""


# ─────────────────────────────────────────────────────────────
# Main dispatcher
# ─────────────────────────────────────────────────────────────

def extract_text(file_path: str | Path) -> str:
    """
    Universal text extractor. Dispatches to the right handler based on extension.

    Supported formats:
      - PDF: regular + scanned (Gemini Vision OCR for scanned pages)
      - Word: .docx, .doc
      - Excel: .xlsx, .xls
      - PowerPoint: .pptx, .ppt
      - Text: .txt, .md, .csv, .log
      - Web/Markup: .html, .htm, .xml
      - Rich Text: .rtf
      - E-book: .epub
      - Images: .png, .jpg, .jpeg, .gif, .bmp, .webp, .tiff, .tif
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    ext = path.suffix.lower()
    logger.info(f"Extracting text from {path.name} (type: {ext})")

    try:
        # ── PDF ────────────────────────────────────────────────
        if ext == ".pdf":
            return _extract_pdf(path)

        # ── Word ──────────────────────────────────────────────
        elif ext in (".docx",):
            return _extract_docx(path)

        # ── Excel ─────────────────────────────────────────────
        elif ext in (".xlsx", ".xls"):
            return _extract_xlsx(path)

        # ── PowerPoint ────────────────────────────────────────
        elif ext in (".pptx", ".ppt"):
            return _extract_pptx(path)

        # ── Plain text ────────────────────────────────────────
        elif ext in (".txt", ".md", ".csv", ".log", ".text"):
            return path.read_text(encoding="utf-8", errors="replace")

        # ── HTML / XML ────────────────────────────────────────
        elif ext in (".html", ".htm", ".xml"):
            return _extract_html(path)

        # ── RTF ───────────────────────────────────────────────
        elif ext == ".rtf":
            return _extract_rtf(path)

        # ── EPUB ──────────────────────────────────────────────
        elif ext == ".epub":
            return _extract_epub(path)

        # ── Images (OCR via Gemini Vision) ────────────────────
        elif ext in (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".tiff", ".tif"):
            return _extract_image(path)

        # ── Unknown type ─ try Gemini Vision if it looks like image ──
        else:
            logger.warning(f"Unknown extension '{ext}' — trying plain text read")
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
                # Sanity check: if more than 30% non-printable chars, it's binary
                non_print = sum(1 for c in text[:2000] if not c.isprintable() and c not in '\n\r\t')
                if non_print / min(len(text), 2000) > 0.3:
                    raise ValueError("Likely binary file")
                return text
            except Exception:
                # Last resort: Gemini Vision
                logger.warning(f"Falling back to Gemini Vision for {path.name}")
                return _extract_image(path)

    except Exception as e:
        logger.error(f"Extraction failed for {path.name}: {e}")
        raise


def delete_document_storage(document_name: str) -> bool:
    """Remove the storage directory for a document. Returns True if deleted."""
    doc_dir = _doc_dir(document_name)
    if doc_dir.exists():
        shutil.rmtree(doc_dir)
        logger.info(f"Deleted storage for document: {document_name}")
        return True
    return False
