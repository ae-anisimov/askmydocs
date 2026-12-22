"""Splitting pages into overlapping chunks."""

from dataclasses import dataclass

from app.rag.extraction import Page

# Sizes are in characters: the exact token count is known only to the
# provider.
CHUNK_CHARS = 2000
OVERLAP_CHARS = 300

# Best places to end a chunk, most preferred first.
SEPARATORS = ("\n\n", "\n", ". ", " ")


@dataclass(frozen=True)
class Chunk:
    """A piece of one page, the unit of search and citation."""

    page: int | None
    text: str


def split_pages(pages: list[Page]) -> list[Chunk]:
    """Split pages into chunks; a chunk never spans two pages."""
    return [
        Chunk(page.number, text)
        for page in pages
        for text in split_text(page.text)
    ]


def split_text(
    text: str, size: int = CHUNK_CHARS, overlap: int = OVERLAP_CHARS
) -> list[str]:
    """Split text into chunks of at most ``size`` characters.

    Neighbours share about ``overlap`` characters, so a sentence cut by
    one boundary is whole in the next chunk.

    Raises:
        ValueError: ``overlap`` is not less than half of ``size``.
    """
    # A chunk is at least half of ``size`` long (see _find_end), so this
    # guarantees that every step moves forward.
    if not 0 <= overlap < size // 2:
        raise ValueError("overlap must be less than half of size")
    text = text.strip()
    chunks = []
    start = 0
    while start < len(text):
        end = _find_end(text, start, size)
        if chunk := text[start:end].strip():
            chunks.append(chunk)
        if end == len(text):
            break
        start = _find_start(text, end - overlap, end)
    return chunks


def _find_end(text: str, start: int, size: int) -> int:
    """Pick a natural boundary in the second half of the window."""
    limit = start + size
    if limit >= len(text):
        return len(text)
    for separator in SEPARATORS:
        position = text.rfind(separator, start + size // 2, limit)
        if position != -1:
            return position + len(separator)
    return limit


def _find_start(text: str, position: int, end: int) -> int:
    """Move the overlap start to the next word, if there is one."""
    space = text.find(" ", position, end)
    return position if space == -1 else space + 1
