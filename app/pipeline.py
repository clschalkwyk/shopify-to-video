from __future__ import annotations

from pathlib import Path
from typing import Optional, List

from .config import load_config
from .utils import get_logger, write_text
from .queue import create_job
from .fetch import fetch_product_json
from .extract import extract_product_data
from .images import download_images, resize_all
from .llm import generate_script, generate_blurb
from .tts import synthesize_voiceover
from .video import create_video


class PipelineResult:
    def __init__(self, job_dir: Path, video_path: Optional[Path], audio_path: Optional[Path], image_paths: List[Path]):
        self.job_dir = job_dir
        self.video_path = video_path
        self.audio_path = audio_path
        self.image_paths = image_paths

    def __repr__(self) -> str:
        return f"PipelineResult(job_dir={self.job_dir}, video={self.video_path}, audio={self.audio_path}, images={len(self.image_paths)})"


def run_job(job_dir: Path) -> PipelineResult:
    cfg = load_config()
    logger = get_logger(job_dir, cfg.log_level)

    # Read URL
    url_path = job_dir / "input_url.txt"
    url = url_path.read_text(encoding="utf-8").strip()
    logger.info(f"Processing job for URL: {url}")

    # Fetch product JSON
    product = fetch_product_json(url, job_dir=job_dir)

    # Extract data
    data = extract_product_data(product, job_dir=job_dir)
    title = data["title"]
    description = data["description"]
    image_urls = data.get("image_urls", [])

    # Download and resize images
    images_dir = job_dir / "images"
    image_paths = download_images(image_urls, images_dir, job_dir=job_dir)
    image_paths = resize_all(image_paths, width=800)

    # Generate script and blurb
    script = generate_script(title, description, len(image_paths), job_dir=job_dir, cfg=cfg)
    blurb = generate_blurb(title, description, job_dir=job_dir, cfg=cfg)

    # Synthesize audio
    audio_path = synthesize_voiceover(script, job_dir=job_dir, cfg=cfg)

    # Compose video
    out_path = job_dir / "video" / "output.mp4"
    video_path = create_video(image_paths, audio_path, blurb, out_path)

    logger.info("Pipeline completed successfully")
    return PipelineResult(job_dir=job_dir, video_path=video_path, audio_path=audio_path, image_paths=image_paths)


def run_url(url: str, base_processing_dir: Optional[Path] = None) -> PipelineResult:
    job_dir = create_job(url, base_processing_dir=base_processing_dir)
    return run_job(job_dir)
