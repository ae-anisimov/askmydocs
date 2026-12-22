"""Fake providers: no network, predictable results."""

from collections.abc import Iterator

DIMENSION = 768


class FakeEmbedder:
    """Maps texts to vectors by letter counts; can be told to fail."""

    model = "fake"

    def __init__(self) -> None:
        self.error: Exception | None = None

    def embed_documents(
        self, title: str, texts: list[str]
    ) -> Iterator[list[list[float]]]:
        if self.error:
            raise self.error
        for text in texts:
            yield [self._embed(text)]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)

    @staticmethod
    def _embed(text: str) -> list[float]:
        vector = [0.0] * DIMENSION
        for char in text.lower():
            vector[ord(char) % DIMENSION] += 1.0
        return vector


class FakeLLM:
    """Streams fixed pieces and remembers the prompt it was given."""

    def __init__(self) -> None:
        self.pieces = ["Answer ", "[1]"]
        self.prompt = ""
        # Raised after the pieces, like a connection lost mid-answer.
        self.error: Exception | None = None

    def stream(self, system: str, prompt: str) -> Iterator[str]:
        self.prompt = prompt
        yield from self.pieces
        if self.error:
            raise self.error
