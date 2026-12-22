"""Logging setup: the same records go to the console and to a file."""

import logging.config
from pathlib import Path

LOG_FILE = "app.log"
MAX_BYTES = 5 * 1024 * 1024
BACKUP_COUNT = 3


def setup_logging(log_dir: Path) -> None:
    """Configure logging for the application, uvicorn and libraries.

    Args:
        log_dir: Directory for log files; created if missing.
    """
    log_dir.mkdir(parents=True, exist_ok=True)
    handlers = ["console", "file"]
    logging.config.dictConfig(
        {
            "version": 1,
            # Module loggers already exist when this runs.
            "disable_existing_loggers": False,
            "formatters": {
                "default": {
                    "format": (
                        "%(asctime)s %(levelname)s %(name)s: %(message)s"
                    ),
                    # With the offset: the container runs in UTC.
                    "datefmt": "%Y-%m-%d %H:%M:%S%z",
                },
            },
            "handlers": {
                "console": {
                    "class": "logging.StreamHandler",
                    "formatter": "default",
                },
                "file": {
                    "class": "logging.handlers.RotatingFileHandler",
                    "formatter": "default",
                    "filename": str(log_dir / LOG_FILE),
                    "maxBytes": MAX_BYTES,
                    "backupCount": BACKUP_COUNT,
                    "encoding": "utf-8",
                },
            },
            "root": {"handlers": handlers, "level": "WARNING"},
            "loggers": {
                "app": {"level": "INFO"},
                # One line per Gemini request with its status code, so
                # rate limits and SDK retries are visible.
                "httpx2": {"level": "INFO"},
                # Warns about fonts on almost every PDF.
                "pypdf": {"level": "ERROR"},
                # Uvicorn installs its own console-only handlers.
                "uvicorn": {
                    "handlers": handlers,
                    "level": "INFO",
                    "propagate": False,
                },
                "uvicorn.access": {
                    "handlers": handlers,
                    "level": "INFO",
                    "propagate": False,
                },
            },
        }
    )
