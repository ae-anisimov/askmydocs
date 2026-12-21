"""Application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Runtime configuration.

    Attributes:
        data_dir: Directory for every file the app creates: the database,
            uploaded documents and anything else. Read from
            ``ASKMYDOCS_DATA_DIR``; in Docker it points to the mounted
            volume.
    """

    data_dir: Path = Field(
        default=Path.home() / ".cache" / "askmydocs",
        validation_alias="ASKMYDOCS_DATA_DIR",
    )

    @property
    def db_path(self) -> Path:
        """Path to the SQLite database file."""
        return self.data_dir / "app.db"


@lru_cache
def get_settings() -> Settings:
    """Return settings, created once per process.

    Cached so the environment is read only once; tests call
    ``get_settings.cache_clear()`` after changing the environment.
    """
    return Settings()
