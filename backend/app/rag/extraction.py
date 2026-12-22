"""Extracting text from document contents, page by page."""

from dataclasses import dataclass
from io import BytesIO

from pypdf import PdfReader
from pypdf.errors import PyPdfError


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
        reader = PdfReader(BytesIO(data))
        # Many PDFs are "encrypted" with an empty password only to
        # restrict printing or copying; those are still readable.
        if reader.is_encrypted and not reader.decrypt(""):
            raise ExtractionError("The PDF is protected with a password")
        return [
            Page(number, _clean(page.extract_text()))
            for number, page in enumerate(reader.pages, start=1)
        ]
    except PyPdfError as exc:
        raise ExtractionError("The PDF could not be read") from exc


def _clean(text: str) -> str:
    """Drop characters broken fonts produce and UTF-8 cannot store."""
    text = text.replace("\x00", "")
    return text.encode("utf-8", errors="ignore").decode("utf-8")
