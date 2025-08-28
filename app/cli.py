from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .queue import create_job
from .pipeline import run_job as pipeline_run_job, run_url as pipeline_run_url

# LangChain pipeline optional
try:
    from .lcpipe import run_url_via_langchain
except Exception:  # pragma: no cover - optional
    run_url_via_langchain = None  # type: ignore


def _cmd_enqueue(args: argparse.Namespace) -> int:
    job_dir = create_job(args.url)
    print(str(job_dir))
    return 0


def _cmd_run_url(args: argparse.Namespace) -> int:
    url = args.url
    if args.langchain:
        if run_url_via_langchain is None:
            print("LangChain pipeline is not available. Falling back to built-in pipeline.")
            result = pipeline_run_url(url)
            print(str(result))
            return 0
        ctx = run_url_via_langchain(url)
        print(f"Job: {ctx['job_dir']}\nVideo: {ctx.get('video_path')}\nAudio: {ctx.get('audio_path')}")
        return 0
    else:
        result = pipeline_run_url(url)
        print(str(result))
        return 0


def _cmd_run_job(args: argparse.Namespace) -> int:
    job_dir = Path(args.job)
    if not job_dir.exists() or not job_dir.is_dir():
        print(f"Job directory not found: {job_dir}")
        return 2
    result = pipeline_run_job(job_dir)
    print(str(result))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="genie3", description="Generate a video from a Shopify product URL")
    sub = p.add_subparsers(dest="command", required=True)

    sp = sub.add_parser("enqueue", help="Create a processing job directory for a URL")
    sp.add_argument("--url", required=True, help="Shopify product URL")
    sp.set_defaults(func=_cmd_enqueue)

    sp = sub.add_parser("run-url", help="Run full pipeline for a URL")
    sp.add_argument("--url", required=True, help="Shopify product URL")
    sp.add_argument("--langchain", action="store_true", help="Use LangChain Runnable pipeline if available")
    sp.set_defaults(func=_cmd_run_url)

    sp = sub.add_parser("run-job", help="Run pipeline for an existing job directory")
    sp.add_argument("--job", required=True, help="Path to job directory (processing\\todo-YYYYMMDD-HHMMSS)")
    sp.set_defaults(func=_cmd_run_job)

    return p


def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
