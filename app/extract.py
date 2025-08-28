from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from .utils import strip_html, write_text, get_logger


def _coerce_product_root(obj: dict) -> dict:
    # Shopify product single endpoint returns {"product": {...}}
    if isinstance(obj, dict) and "product" in obj and isinstance(obj["product"], dict):
        return obj["product"]
    return obj


def extract_product_data(product_json: dict, job_dir: Optional[Path] = None) -> dict[str, Any]:
    logger = get_logger(job_dir)
    prod = _coerce_product_root(product_json)

    title = prod.get("title") or prod.get("name") or "Untitled Product"
    raw_desc = prod.get("body_html") or prod.get("description") or ""
    description = strip_html(raw_desc)

    # images may appear under prod['images'] (list of dicts with 'src') or prod['image']['src']
    image_urls: list[str] = []
    if isinstance(prod.get("images"), list):
        for im in prod["images"]:
            if isinstance(im, dict) and im.get("src"):
                image_urls.append(str(im["src"]))
    if not image_urls and isinstance(prod.get("image"), dict) and prod["image"].get("src"):
        image_urls.append(str(prod["image"]["src"]))

    # Persist artifacts
    if job_dir:
        write_text(job_dir / "title.txt", title)
        write_text(job_dir / "description.txt", description)

    logger.info(f"Extracted product data: title='{title}', images={len(image_urls)}")
    return {
        "title": title,
        "description": description,
        "image_urls": image_urls,
    }
