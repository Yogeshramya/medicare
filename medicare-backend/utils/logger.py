"""Safe application logging with redaction of sensitive medical/auth values."""

from __future__ import annotations

import logging
import re
from logging.handlers import RotatingFileHandler
from pathlib import Path

from config import IS_SERVERLESS, LOGS_DIR

_SENSITIVE_PATTERNS = [
    re.compile(r"(mongodb(?:\+srv)?://[^:\s]+:)([^@\s]+)(@)", re.IGNORECASE),
    re.compile(r"(Bearer\s+)([A-Za-z0-9\-_\.]+)", re.IGNORECASE),
    re.compile(r'("(?:password|password_hash|token|jwt_secret_key|mongodb_uri)"\s*:\s*")([^"]+)(")', re.IGNORECASE),
]


class RedactingFilter(logging.Filter):
    """Mask connection strings, bearer tokens, and secret fields in log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        for pattern in _SENSITIVE_PATTERNS:
            msg = pattern.sub(r"\1***REDACTED***\3" if pattern.groups >= 3 else r"\1***REDACTED***", msg)
        record.msg = msg
        record.args = ()
        return True


def get_logger(name: str = "medicare", log_dir: Path | None = None) -> logging.Logger:
    """Configure and return a rotating file + console logger (console-only on serverless)."""
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%SZ",
    )
    redactor = RedactingFilter()

    if not IS_SERVERLESS:
        try:
            target_dir = log_dir or LOGS_DIR
            target_dir.mkdir(parents=True, exist_ok=True)
            file_handler = RotatingFileHandler(
                target_dir / "medicare.log",
                maxBytes=2 * 1024 * 1024,
                backupCount=3,
                encoding="utf-8",
            )
            file_handler.setFormatter(formatter)
            file_handler.addFilter(redactor)
            logger.addHandler(file_handler)
        except OSError:
            pass

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    stream_handler.addFilter(redactor)

    logger.addHandler(stream_handler)
    logger.propagate = False
    return logger
