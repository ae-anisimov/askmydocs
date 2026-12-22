"""Google Gemini implementation of the provider interfaces."""

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache

import httpx2
from google import genai
from google.genai import errors, types

from app.config import get_settings
from app.providers.base import LLM, Embedder, ProviderError
from app.providers.rate_limit import RateLimiter

logger = logging.getLogger(__name__)

# The free tier counts every text in a batch as a request, so a batch
# must be well below the per-minute limit to ever succeed.
EMBED_BATCH_SIZE = 20
TIMEOUT_MS = 60_000
# Waits of about 2, 4, 8, 16 and 32 s: enough for a per-minute limit to
# reset if it is hit despite the rate limiter (e.g. after a restart). By
# default the SDK retries 408, 429 and 5xx.
INDEXING_RETRY = types.HttpRetryOptions(attempts=6, initial_delay=2.0)
# Someone is waiting for the answer: fail fast instead.
CHAT_RETRY = types.HttpRetryOptions(attempts=3, initial_delay=1.0)


def _create_client(
    api_key: str, retry: types.HttpRetryOptions
) -> genai.Client:
    """Create a client; no request is made until the first call."""
    return genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(
            timeout=TIMEOUT_MS, retry_options=retry
        ),
    )


@contextmanager
def _translate_errors() -> Iterator[None]:
    """Turn SDK and network errors into ``ProviderError``."""
    try:
        yield
    except errors.APIError as exc:
        logger.exception("Gemini request failed")
        if exc.code == 429:
            message = "Gemini rate limit exceeded, try again later"
        else:
            message = f"Gemini request failed ({exc.code})"
        raise ProviderError(message) from exc
    except httpx2.HTTPError as exc:
        logger.exception("Gemini is unreachable")
        raise ProviderError("Gemini is unreachable") from exc


class GeminiEmbedder:
    """Embeddings from the Gemini API."""

    def __init__(
        self,
        api_key: str,
        model: str,
        dimension: int,
        texts_per_minute: int,
    ) -> None:
        """Create an embedder; ``texts_per_minute`` paces indexing."""
        self.model = model
        self._dimension = dimension
        self._limiter = RateLimiter(texts_per_minute)
        self._client = _create_client(api_key, INDEXING_RETRY)
        self._query_client = _create_client(api_key, CHAT_RETRY)

    def embed_documents(
        self, title: str, texts: list[str]
    ) -> Iterator[list[list[float]]]:
        """See ``Embedder.embed_documents``."""
        # gemini-embedding-2 has no task_type parameter: the role is set
        # by a text prefix in the format from the Gemini docs.
        prompts = [f"title: {title} | text: {text}" for text in texts]
        for i in range(0, len(prompts), EMBED_BATCH_SIZE):
            batch = prompts[i : i + EMBED_BATCH_SIZE]
            self._limiter.wait(len(batch))
            yield self._embed(self._client, batch)

    def embed_query(self, text: str) -> list[float]:
        """See ``Embedder.embed_query``."""
        # Not limited: a question must not queue behind indexing.
        (vector,) = self._embed(
            self._query_client, [f"task: search result | query: {text}"]
        )
        return vector

    def _embed(
        self, client: genai.Client, prompts: list[str]
    ) -> list[list[float]]:
        # Each text is its own Content: a plain list of strings would be
        # merged by this model into one vector.
        contents = [
            types.Content(parts=[types.Part.from_text(text=prompt)])
            for prompt in prompts
        ]
        with _translate_errors():
            response = client.models.embed_content(
                model=self.model,
                contents=contents,
                config=types.EmbedContentConfig(
                    output_dimensionality=self._dimension
                ),
            )
        vectors = [item.values or [] for item in response.embeddings or []]
        # A mismatch would silently attach vectors to the wrong chunks.
        if len(vectors) != len(prompts):
            raise ProviderError("Gemini returned a wrong number of vectors")
        return vectors


class GeminiLLM:
    """Text generation with the Gemini API."""

    def __init__(self, api_key: str, model: str) -> None:
        """Create an LLM; no request is made until the first call."""
        self._model = model
        self._client = _create_client(api_key, CHAT_RETRY)

    def stream(self, system: str, prompt: str) -> Iterator[str]:
        """See ``LLM.stream``."""
        empty = True
        with _translate_errors():
            for chunk in self._client.models.generate_content_stream(
                model=self._model,
                contents=prompt,
                config=types.GenerateContentConfig(system_instruction=system),
            ):
                if chunk.text:
                    empty = False
                    yield chunk.text
        # A blocked answer is not an HTTP error, just a stream without text.
        if empty:
            raise ProviderError("Gemini returned an empty answer")


@lru_cache
def get_embedder() -> Embedder | None:
    """FastAPI dependency: one embedder per process.

    Returns:
        The embedder, or ``None`` without an API key: the app still
        starts, and indexing reports the missing key.
    """
    settings = get_settings()
    # Also covers an empty GEMINI_API_KEY= line in .env.
    if not settings.gemini_api_key:
        return None
    return GeminiEmbedder(
        settings.gemini_api_key.get_secret_value(),
        settings.embed_model,
        settings.embed_dimension,
        settings.embed_texts_per_minute,
    )


@lru_cache
def get_llm() -> LLM | None:
    """FastAPI dependency: one LLM per process, ``None`` without a key."""
    settings = get_settings()
    if not settings.gemini_api_key:
        return None
    return GeminiLLM(
        settings.gemini_api_key.get_secret_value(), settings.chat_model
    )
