"""Choosing provider implementations from settings."""

from functools import lru_cache

from app.config import get_settings
from app.providers.base import LLM, Embedder
from app.providers.fake import OfflineEmbedder, OfflineLLM
from app.providers.gemini import GeminiEmbedder, GeminiLLM


@lru_cache
def get_embedder() -> Embedder | None:
    """FastAPI dependency: one embedder per process.

    Returns:
        The embedder, or ``None`` without an API key: the app still
        starts, and indexing reports the missing key.
    """
    settings = get_settings()
    if settings.offline:
        return OfflineEmbedder(settings.embed_dimension)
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
    if settings.offline:
        return OfflineLLM()
    if not settings.gemini_api_key:
        return None
    return GeminiLLM(
        settings.gemini_api_key.get_secret_value(), settings.chat_model
    )
