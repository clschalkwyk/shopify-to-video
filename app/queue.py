from __future__ import annotations

from pathlib import Path
from typing import Optional

from .config import load_config
from .utils import ensure_dir, timestamp_for_job, write_text, get_logger


def create_job(url: str, base_processing_dir: Optional[Path] = None) -> Path:
    cfg = load_config()
    processing_dir = base_processing_dir or cfg.processing_dir
    ensure_dir(processing_dir)
    job_dir = processing_dir / f"todo-{timestamp_for_job()}"
    ensure_dir(job_dir)

    write_text(job_dir / "input_url.txt", url.strip())
    # Prepare subdirs (created lazily too, but we can pre-create for clarity)
    for sub in ("images", "prompts", "audio", "video", "logs"):
        ensure_dir(job_dir / sub)

    logger = get_logger(job_dir)
    logger.info(f"Created job directory at {job_dir}")
    return job_dir
