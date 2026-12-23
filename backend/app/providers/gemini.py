"""Google Gemini implementation of the provider interfaces."""

import logging
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager

import httpx2
from google import genai
from google.genai import errors, types

from app.providers.base import ProviderError
from app.providers.rate_limit import RateLimiter

logger = logging.getLogger(__name__)

# The free tier counts every text in a batch as a request, so a batch
# must be well below the per-minute limit to ever succeed.
EMBED_BATCH_SIZE = 20
TIMEOUT_MS = 60_000
# The SDK retries overload and server errors. 429 is handled here: only
# its details tell a per-minute limit, worth waiting for, from a daily one.
RETRY = types.HttpRetryOptions(
    attempts=4, http_status_codes=[408, 500, 502, 503, 504, 529]
)
# How long to wait in total for a per-minute limit to reset. In the chat
# someone is waiting for the answer, so it fails fast.
INDEXING_PATIENCE = 150.0
CHAT_PATIENCE = 10.0
DEFAULT_QUOTA_DELAY = 10.0


def _create_client(api_key: str) -> genai.Client:
    """Create a client; no request is made until the first call."""
    return genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(
            timeout=TIMEOUT_MS, retry_options=RETRY
        ),
    )


def _error_details(exc: errors.APIError) -> list[dict]:
    """Return the structured details of an API error, if any."""
    body = exc.details if isinstance(exc.details, dict) else {}
    return body.get("error", {}).get("details", [])


def _is_daily_limit(exc: errors.APIError) -> bool:
    return any(
        "PerDay" in violation.get("quotaId", "")
        for detail in _error_details(exc)
        for violation in detail.get("violations", [])
    )


def _quota_delay(exc: errors.APIError) -> float:
    """Return the wait Gemini asks for, in seconds."""
    for detail in _error_details(exc):
        # Protobuf duration in JSON, e.g. "12s" or "12.3s".
        if delay := detail.get("retryDelay"):
            return max(1.0, float(delay.removesuffix("s")))
    return DEFAULT_QUOTA_DELAY


def _wait_for_quota[T](call: Callable[[], T], patience: float) -> T:
    """Call Gemini, waiting out per-minute limits.

    Args:
        call: Makes one request.
        patience: Give up when the total wait would exceed this many
            seconds. Daily limits are never waited for.
    """
    deadline = time.monotonic() + patience
    while True:
        try:
            return call()
        except errors.APIError as exc:
            if exc.code != 429 or _is_daily_limit(exc):
                raise
            delay = _quota_delay(exc)
            if time.monotonic() + delay > deadline:
                raise
        logger.info("Gemini per-minute limit, retrying in %.0f s", delay)
        time.sleep(delay)


@contextmanager
def _translate_errors() -> Iterator[None]:
    """Turn SDK and network errors into ``ProviderError``."""
    try:
        yield
    except errors.APIError as exc:
        if exc.code != 429:
            logger.exception("Gemini request failed")
            message = f"Gemini request failed ({exc.code})"
        elif _is_daily_limit(exc):
            message = "Gemini daily limit is used up, try again tomorrow"
        else:
            message = "Gemini rate limit exceeded, try again in a minute"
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
        self._client = _create_client(api_key)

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
            yield self._embed(batch, INDEXING_PATIENCE)

    def embed_query(self, text: str) -> list[float]:
        """See ``Embedder.embed_query``."""
        # Not limited: a question must not queue behind indexing.
        (vector,) = self._embed(
            [f"task: search result | query: {text}"], CHAT_PATIENCE
        )
        return vector

    def _embed(
        self, prompts: list[str], patience: float
    ) -> list[list[float]]:
        # Each text is its own Content: a plain list of strings would be
        # merged by this model into one vector.
        contents = [
            types.Content(parts=[types.Part.from_text(text=prompt)])
            for prompt in prompts
        ]
        with _translate_errors():
            response = _wait_for_quota(
                lambda: self._client.models.embed_content(
                    model=self.model,
                    contents=contents,
                    config=types.EmbedContentConfig(
                        output_dimensionality=self._dimension
                    ),
                ),
                patience,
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
        self._client = _create_client(api_key)

    def stream(self, system: str, prompt: str) -> Iterator[str]:
        """See ``LLM.stream``."""
        config = types.GenerateContentConfig(system_instruction=system)

        def start() -> tuple[
            Iterator[types.GenerateContentResponse],
            types.GenerateContentResponse | None,
        ]:
            chunks = self._client.models.generate_content_stream(
                model=self._model, contents=prompt, config=config
            )
            # The request is sent, and may be refused, only here.
            return chunks, next(chunks, None)

        empty = True
        with _translate_errors():
            chunks, chunk = _wait_for_quota(start, CHAT_PATIENCE)
            while chunk is not None:
                if chunk.text:
                    empty = False
                    yield chunk.text
                chunk = next(chunks, None)
        # A blocked answer is not an HTTP error, just a stream without text.
        if empty:
            raise ProviderError("Gemini returned an empty answer")
