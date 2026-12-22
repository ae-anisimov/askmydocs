"""FastAPI application entry point."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import get_settings
from app.db import init_db
from app.routes import documents, health


# noinspection unused-parameter,shadowing-names
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Prepare the data directory and database before serving."""
    settings = get_settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    init_db(settings.db_path, settings.embed_dimension)
    yield


app = FastAPI(title="Ask My Docs", lifespan=lifespan)
app.include_router(health.router)
app.include_router(documents.router)
