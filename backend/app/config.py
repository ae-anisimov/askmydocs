"""Application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration.

    Every field is read from an environment variable with the
    ``ASKMYDOCS_`` prefix, e.g. ``data_dir`` from ``ASKMYDOCS_DATA_DIR``.

    Attributes:
        data_dir: Directory for every file the app creates: the database,
            uploaded documents and anything else. In Docker it points to
            the mounted volume.
        offline: Development mode with fake AI providers. Uses its own
            database and uploads, as fake vectors must not mix with real.
        log_dir: Directory for log files.
        max_document_mb: Size limit of one document (an uploaded PDF or
            pasted text), in megabytes.
        gemini_api_key: Read from ``GEMINI_API_KEY``, the name Google
            uses, without our prefix. ``SecretStr`` keeps it out of logs.
        chat_model: Gemini model that writes answers.
        embed_model: Gemini embedding model.
        embed_dimension: Vector size; fixed in the database schema.
        embed_texts_per_minute: Indexing speed. The Gemini free tier
            allows 100 texts per minute; the rest is left for questions.
    """

    model_config = SettingsConfigDict(env_prefix="ASKMYDOCS_")

    data_dir: Path = Path.home() / ".cache" / "askmydocs"
    offline: bool = False
    log_dir: Path = Path("logs")
    max_document_mb: int = 20
    gemini_api_key: SecretStr | None = Field(
        default=None, validation_alias="GEMINI_API_KEY"
    )
    chat_model: str = "gemini-3.5-flash-lite"
    embed_model: str = "gemini-embedding-2"
    embed_dimension: int = 768
    embed_texts_per_minute: int = Field(default=80, gt=0)

    @property
    def storage_dir(self) -> Path:
        """Directory with the database and uploads of the current mode."""
        return self.data_dir / "offline" if self.offline else self.data_dir

    @property
    def db_path(self) -> Path:
        """Path to the SQLite database file."""
        return self.storage_dir / "app.db"

    @property
    def uploads_dir(self) -> Path:
        """Directory with document files, named by document id."""
        return self.storage_dir / "uploads"

    @property
    def max_document_bytes(self) -> int:
        """Size limit of one document, in bytes."""
        return self.max_document_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    """Return settings, created once per process.

    Cached so the environment is read only once; tests call
    ``get_settings.cache_clear()`` after changing the environment.
    """
    return Settings()
