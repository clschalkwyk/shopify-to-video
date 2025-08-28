from __future__ import annotations

from pathlib import Path
from typing import Dict, Any

from .queue import create_job
from .fetch import fetch_product_json
from .extract import extract_product_data
from .images import download_images, resize_all
from .llm import generate_script, generate_blurb
from .tts import synthesize_voiceover
from .video import create_video
from .utils import get_logger

try:
    from langchain_core.runnables import RunnableLambda, RunnableSequence
except Exception:  # pragma: no cover - optional
    RunnableLambda = None  # type: ignore
    RunnableSequence = None  # type: ignore


def _create_job_fn(ctx: Dict[str, Any]) -> Dict[str, Any]:
    url = ctx["url"]
    job_dir = create_job(url)
    ctx["job_dir"] = job_dir
    return ctx


def _fetch_fn(ctx: Dict[str, Any]) -> Dict[str, Any]:
    job_dir: Path = ctx["job_dir"]
    url: str = ctx["url"]
    product = fetch_product_json(url, job_dir=job_dir)
    ctx["product"] = product
    return ctx


def _extract_fn(ctx: Dict[str, Any]) -> Dict[str, Any]:
    job_dir: Path = ctx["job_dir"]
    product = ctx["product"]
    data = extract_product_data(product, job_dir=job_dir)
    ctx.update(data)
    return ctx


def _images_fn(ctx: Dict[str, Any]) -> Dict[str, Any]:
    job_dir: Path = ctx["job_dir"]
    image_urls = ctx.get("image_urls", [])
    images_dir = job_dir / "images"
    paths = download_images(image_urls, images_dir, job_dir=job_dir)
    paths = resize_all(paths, width=800)
    ctx["image_paths"] = paths
    return ctx


def _script_fn(ctx: Dict[str, Any]) -> Dict[str, Any]:
    job_dir: Path = ctx["job_dir"]
    script = generate_script(ctx["title"], ctx["description"], len(ctx.get("image_paths", [])), job_dir=job_dir)
    blurb = generate_blurb(ctx["title"], ctx["description"], job_dir=job_dir)
    ctx["script"] = script
    ctx["blurb"] = blurb
    return ctx


def _tts_fn(ctx: Dict[str, Any]) -> Dict[str, Any]:
    job_dir: Path = ctx["job_dir"]
    audio = synthesize_voiceover(ctx.get("script", ""), job_dir=job_dir)
    ctx["audio_path"] = audio
    return ctx


def _video_fn(ctx: Dict[str, Any]) -> Dict[str, Any]:
    job_dir: Path = ctx["job_dir"]
    out_path = job_dir / "video" / "output.mp4"
    video = create_video(ctx.get("image_paths", []), ctx.get("audio_path"), ctx.get("blurb"), out_path)
    ctx["video_path"] = video
    return ctx


def run_url_via_langchain(url: str) -> Dict[str, Any]:
    """Runs the full pipeline using LangChain RunnableSequence. Returns context dict."""
    if RunnableLambda is None or RunnableSequence is None:
        raise RuntimeError("LangChain runnables are not available. Please install langchain-core >= 0.2.")

    chain = (
        RunnableLambda(lambda u: {"url": u})
        | RunnableLambda(_create_job_fn)
        | RunnableLambda(_fetch_fn)
        | RunnableLambda(_extract_fn)
        | RunnableLambda(_images_fn)
        | RunnableLambda(_script_fn)
        | RunnableLambda(_tts_fn)
        | RunnableLambda(_video_fn)
    )

    ctx = chain.invoke(url)

    # Log completion
    job_dir: Path = ctx["job_dir"]
    logger = get_logger(job_dir)
    logger.info("LangChain pipeline completed successfully")
    return ctx
