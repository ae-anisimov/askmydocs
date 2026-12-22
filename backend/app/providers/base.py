"""Interfaces the application expects from AI providers."""

from collections.abc import Iterator
from typing import Protocol


class ProviderError(Exception):
    """A provider call failed; the message is safe to show to users."""


class Embedder(Protocol):
    """Turns text into vectors for semantic search.

    Documents and queries have separate methods because models embed
    them differently: a question and its answer are worded differently
    but must end up close to each other.
    """

    @property
    def model(self) -> str:
        """Model name; vectors of different models are incomparable."""
        ...

    def embed_documents(
        self, title: str, texts: list[str]
    ) -> Iterator[list[list[float]]]:
        """Embed chunks of one document, one vector per text in order.

        Yields vectors batch by batch, so the caller can stop between
        batches and save the quota.

        Raises:
            ProviderError: The provider is unavailable or misconfigured.
        """
        ...

    def embed_query(self, text: str) -> list[float]:
        """Embed a user question.

        Raises:
            ProviderError: The provider is unavailable or misconfigured.
        """
        ...


class LLM(Protocol):
    """Generates text from a prompt."""

    def stream(self, system: str, prompt: str) -> Iterator[str]:
        """Yield the answer piece by piece as it is generated.

        Raises:
            ProviderError: The provider is unavailable or misconfigured;
                possibly after some text is already yielded.
        """
        ...
