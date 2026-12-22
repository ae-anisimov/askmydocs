"""Extracting text from document contents, page by page."""

import threading
from contextlib import closing
from dataclasses import dataclass

import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c

# PDFium is not thread-safe, and documents are indexed in parallel
# threads. Extraction takes well under a second, so waiting is fine.
_pdfium_lock = threading.Lock()


class ExtractionError(Exception):
    """The document has no text we can read; the message is for users."""


@dataclass(frozen=True)
class Page:
    """Text of one page.

    Attributes:
        number: 1-based page number; ``None`` for pasted text, which has
            no pages.
        text: Extracted text, never empty.
    """

    number: int | None
    text: str


def extract_pages(data: bytes, kind: str) -> list[Page]:
    """Extract non-empty pages from a document.

    Args:
        data: Contents of the document file.
        kind: ``pdf`` or ``text``.

    Raises:
        ExtractionError: The PDF is broken, protected or has no text.
    """
    if kind == "text":
        pages = [Page(None, data.decode("utf-8"))]
    else:
        pages = _extract_pdf(data)
    pages = [page for page in pages if page.text.strip()]
    if not pages:
        raise ExtractionError("No text found; scanned PDFs are not supported")
    return pages


def _extract_pdf(data: bytes) -> list[Page]:
    try:
        with _pdfium_lock, closing(pdfium.PdfDocument(data)) as pdf:
            return [
                Page(number, _clean(page.get_textpage().get_text_bounded()))
                for number, page in enumerate(pdf, start=1)
            ]
    except pdfium.PdfiumError as exc:
        if exc.err_code == pdfium_c.FPDF_ERR_PASSWORD:
            message = "The PDF is protected with a password"
        else:
            message = "The PDF could not be read"
        raise ExtractionError(message) from exc


def _clean(text: str) -> str:
    """Normalize PDFium output to plain text."""
    text = text.replace("\r\n", "\n")
    # PDFium marks a word hyphenated at a line end with \x02; dropping it
    # joins the halves. NUL comes from broken fonts.
    text = text.replace("\x02", "").replace("\x00", "")
    # Broken fonts also produce lone surrogates, which UTF-8 cannot store.
    return text.encode("utf-8", errors="ignore").decode("utf-8")
