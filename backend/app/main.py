"""FastAPI application entry point."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import get_settings
from app.db import init_db
from app.logs import setup_logging
from app.routes import chat, documents, health

logger = logging.getLogger(__name__)


# noinspection unused-parameter,shadowing-names
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Prepare logging, data directory and database before serving."""
    settings = get_settings()
    setup_logging(settings.log_dir)
    if settings.offline:
        logger.warning("Offline mode: fake AI providers, separate database")
    elif not settings.gemini_api_key:
        logger.warning("GEMINI_API_KEY is not set: indexing will fail")
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    init_db(settings.db_path, settings.embed_dimension)
    yield


app = FastAPI(title="Ask My Docs", lifespan=lifespan)
app.include_router(health.router)
app.include_router(documents.router)
app.include_router(chat.router)
