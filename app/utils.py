from __future__ import annotations

import json
import logging
import re
from datetime import datetime
from pathlib import Path
from typing import Any


def ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def write_text(path: Path, text: str, encoding: str = "utf-8") -> None:
    ensure_dir(path.parent)
    path.write_text(text, encoding=encoding)


def write_json(path: Path, data: Any, encoding: str = "utf-8") -> None:
    ensure_dir(path.parent)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding=encoding)


def read_json(path: Path, encoding: str = "utf-8") -> Any:
    return json.loads(path.read_text(encoding=encoding))


def timestamp_for_job() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


_HTML_TAG_RE = re.compile(r"<[^>]+>")


def strip_html(html: str) -> str:
    if not html:
        return ""
    text = _HTML_TAG_RE.sub(" ", html)
    # Collapse whitespace
    text = re.sub(r"\s+", " ", text).strip()
    return text


_logger_cache: dict[Path, logging.Logger] = {}


def get_logger(job_dir: Path | None = None, level: str = "INFO") -> logging.Logger:
    """
    Returns a logger configured to log to console and, if job_dir provided, to job_dir\logs\pipeline.log.
    Ensures handlers are not duplicated per job_dir.
    """
    global _logger_cache
    key = job_dir if job_dir else Path("__root__")
    if key in _logger_cache:
        return _logger_cache[key]

    logger = logging.getLogger(f"genie3{'-' + key.name if job_dir else ''}")
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    logger.propagate = False

    # Console handler
    ch = logging.StreamHandler()
    ch.setLevel(getattr(logging, level.upper(), logging.INFO))
    ch.setFormatter(logging.Formatter("[%(asctime)s] %(levelname)s - %(message)s"))
    logger.addHandler(ch)

    # File handler if job_dir
    if job_dir:
        logs_dir = job_dir / "logs"
        ensure_dir(logs_dir)
        fh = logging.FileHandler(logs_dir / "pipeline.log", encoding="utf-8")
        fh.setLevel(getattr(logging, level.upper(), logging.INFO))
        fh.setFormatter(logging.Formatter("[%(asctime)s] %(levelname)s %(name)s - %(message)s"))
        logger.addHandler(fh)

    _logger_cache[key] = logger
    return logger
