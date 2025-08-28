from __future__ import annotations

import time
from pathlib import Path
from typing import Optional

import requests

from .config import load_config
from .utils import write_json, get_logger


DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
}


def _candidate_json_urls(product_url: str) -> list[str]:
    u = product_url
    urls: list[str] = []
    if u.endswith(".json"):
        urls.append(u)
        return urls
    # if query params exist, insert .json before ?
    if "/products/" in u:
        if "?" in u:
            base, q = u.split("?", 1)
            urls.append(f"{base}.json?{q}")
        urls.append(f"{u}.json")
    else:
        if "?" in u:
            base, q = u.split("?", 1)
            urls.append(f"{base}.json?{q}")
        urls.append(f"{u}.json")
    # Deduplicate preserving order
    seen = set()
    ordered: list[str] = []
    for x in urls:
        if x not in seen:
            seen.add(x)
            ordered.append(x)
    return ordered


def fetch_product_json(product_url: str, job_dir: Optional[Path] = None, max_retries: int = 5, backoff: float = 2.0, timeout: float = 15.0) -> dict:
    cfg = load_config()
    logger = get_logger(job_dir)
    # Ensure the session and its connection pool are properly closed after use
    with requests.Session() as session:
        session.headers.update(DEFAULT_HEADERS)

        last_err: Optional[Exception] = None
        for attempt in range(max_retries):
            for cand in _candidate_json_urls(product_url):
                try:
                    logger.info(f"Fetching product JSON: {cand}")
                    resp = session.get(cand, timeout=timeout)
                    if resp.status_code >= 500:
                        raise requests.HTTPError(f"Server error {resp.status_code}")
                    if resp.status_code == 404:
                        logger.warning(f"Endpoint not found: {cand}")
                        continue
                    data = resp.json()
                    # Persist if job_dir provided
                    if job_dir:
                        write_json(job_dir / "product.json", data)
                    logger.info("Fetched product JSON successfully")
                    return data
                except Exception as e:  # broad: network, JSON decode, etc.
                    last_err = e
                    logger.warning(f"Attempt failed for {cand}: {e}")
            # backoff before next attempt set
            if attempt < max_retries - 1:
                sleep_s = backoff * (2 ** attempt)
                logger.info(f"Retrying in {sleep_s:.1f}s...")
                time.sleep(sleep_s)
    # If we reach here, all attempts failed
    assert last_err is not None
    raise last_err
