"""Optional rotating JSON file output alongside stdout."""

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path


def configure_file_logger(
    path: str,
    level: str,
    *,
    max_bytes: int = 10 * 1024 * 1024,
    backup_count: int = 4,
) -> None:
    log_path = Path(path)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    file_handler = RotatingFileHandler(
        log_path,
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding="utf-8",
    )
    stream_handler = logging.StreamHandler(sys.stdout)
    formatter = logging.Formatter("%(message)s")
    file_handler.setFormatter(formatter)
    stream_handler.setFormatter(formatter)

    logger = logging.getLogger("pcpulse")
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
        handler.close()

    logger.setLevel(level)
    logger.propagate = False
    logger.addHandler(stream_handler)
    logger.addHandler(file_handler)
