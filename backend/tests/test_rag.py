"""Tests for text extraction and chunking."""

from pathlib import Path

import pytest

from app.rag.chunking import split_pages, split_text
from app.rag.extraction import ExtractionError, Page, _clean, extract_pages
from tests.pdf import make_pdf


def test_extract_pdf_keeps_page_numbers_and_skips_empty_pages() -> None:
    pages = extract_pages(make_pdf("First", "", "Third"), "pdf")

    assert [(p.number, p.text.strip()) for p in pages] == [
        (1, "First"),
        (3, "Third"),
    ]


def test_extract_text_has_no_page_number() -> None:
    assert extract_pages("Привет".encode(), "text") == [Page(None, "Привет")]


@pytest.mark.parametrize("data", [make_pdf(""), b"%PDF-1.4\nbroken"])
def test_extract_rejects_pdf_without_text(data: bytes) -> None:
    with pytest.raises(ExtractionError):
        extract_pages(data, "pdf")


def test_protected_pdf_is_reported() -> None:
    data = (Path(__file__).parent / "data" / "protected.pdf").read_bytes()

    with pytest.raises(ExtractionError, match="password"):
        extract_pages(data, "pdf")


def test_pdf_text_is_normalized() -> None:
    assert _clean("meta\x02characters\r\nnext\x00\ud800") == (
        "metacharacters\nnext"
    )


def test_short_text_is_one_chunk() -> None:
    assert split_text("  Hello  ") == ["Hello"]


def test_chunks_overlap_and_lose_no_words() -> None:
    words = [f"word{i}" for i in range(500)]

    chunks = split_text(" ".join(words), size=200, overlap=40)

    assert all(len(chunk) <= 200 for chunk in chunks)
    assert {w for chunk in chunks for w in chunk.split()} == set(words)
    for previous, current in zip(chunks, chunks[1:]):
        assert current.split()[0] in previous.split()


def test_chunk_ends_at_paragraph_when_possible() -> None:
    chunks = split_text("a" * 70 + "\n\n" + "b" * 70, size=100, overlap=0)

    assert chunks == ["a" * 70, "b" * 70]


def test_text_without_spaces_is_still_split() -> None:
    chunks = split_text("x" * 250, size=100, overlap=10)

    assert [len(chunk) for chunk in chunks] == [100, 100, 70]


def test_chunks_never_cross_pages() -> None:
    chunks = split_pages([Page(1, "one"), Page(2, "two")])

    assert [(c.page, c.text) for c in chunks] == [(1, "one"), (2, "two")]
