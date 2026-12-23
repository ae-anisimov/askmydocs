"""Offline providers for development: no key, no network, no quota."""

import re
import time
import zlib
from collections.abc import Iterator

from app.providers.base import ProviderError
from app.rag.prompt import CITATION_REMINDER

# Slow enough to see the processing status and the streaming in the UI.
BATCH_SIZE = 20
BATCH_SECONDS = 0.5
PIECE_SECONDS = 0.05
PIECE_CHARS = 7


class OfflineEmbedder:
    """Hashes words into a vector: finds shared words, not meaning."""

    model = "offline"

    def __init__(self, dimension: int) -> None:
        """Create an embedder with vectors of the given size."""
        self._dimension = dimension

    def embed_documents(
        self, title: str, texts: list[str]
    ) -> Iterator[list[list[float]]]:
        """See ``Embedder.embed_documents``."""
        for i in range(0, len(texts), BATCH_SIZE):
            time.sleep(BATCH_SECONDS)
            yield [self._embed(text) for text in texts[i : i + BATCH_SIZE]]

    def embed_query(self, text: str) -> list[float]:
        """See ``Embedder.embed_query``."""
        return self._embed(text)

    def _embed(self, text: str) -> list[float]:
        # Not zero: cosine distance to a zero vector is undefined.
        vector = [0.01] * self._dimension
        for word in re.findall(r"\w+", text.lower()):
            # Unlike hash(), crc32 is the same after a restart.
            vector[zlib.crc32(word.encode()) % self._dimension] += 1.0
        return vector


class OfflineLLM:
    """Streams a canned answer that exercises the chat UI.

    A question containing ``/error`` fails in the middle of the answer,
    ``/empty`` gets a refusal without citations.
    """

    def stream(self, system: str, prompt: str) -> Iterator[str]:
        """See ``LLM.stream``."""
        question = prompt.rsplit("Question: ", 1)[-1]
        question = question.removesuffix(CITATION_REMINDER).strip()
        if "/empty" in question:
            answer = "The documents do not contain the answer."
        else:
            last = len(re.findall(r"^\[\d+\] \(", prompt, re.MULTILINE))
            answer = (
                f"This is a **test answer** without Gemini to: {question}\n\n"
                "- the first fragment says something [1];\n"
                f"- others agree, see `code` [1][{last}].\n"
            )
        for i in range(0, len(answer), PIECE_CHARS):
            if "/error" in question and i > len(answer) // 2:
                raise ProviderError("Test error in the middle of the answer")
            time.sleep(PIECE_SECONDS)
            # Pieces of a fixed size also split citation markers.
            yield answer[i : i + PIECE_CHARS]
