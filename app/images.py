from __future__ import annotations

import io
from pathlib import Path
from typing import Iterable, List, Optional

import requests
from PIL import Image, ImageDraw, ImageFont

from .utils import ensure_dir, get_logger


def download_images(urls: Iterable[str], dest_dir: Path, job_dir: Optional[Path] = None, timeout: float = 20.0) -> List[Path]:
    logger = get_logger(job_dir)
    ensure_dir(dest_dir)
    paths: List[Path] = []
    # Ensure the session is properly closed after use
    with requests.Session() as session:
        for idx, url in enumerate(urls):
            try:
                logger.info(f"Downloading image {idx}: {url}")
                r = session.get(url, timeout=timeout)
                r.raise_for_status()
                img = Image.open(io.BytesIO(r.content))
                # Save original as JPG after convert to RGB for consistency
                img = img.convert("RGB")
                out_path = dest_dir / f"{idx:03d}.jpg"
                img.save(out_path, format="JPEG", quality=90)
                paths.append(out_path)
            except Exception as e:
                logger.warning(f"Failed to download image {url}: {e}")
    return paths


def resize_to_width(image_path: Path, width: int = 800) -> Path:
    with Image.open(image_path) as img:
        img = img.convert("RGB")
        w, h = img.size
        if w == 0 or h == 0:
            return image_path
        if w <= width:
            # still write to ensure consistent encoding
            img.save(image_path, format="JPEG", quality=90)
            return image_path
        new_h = int(h * (width / float(w)))
        resized = img.resize((width, new_h), Image.LANCZOS)
        resized.save(image_path, format="JPEG", quality=90)
    return image_path


def resize_all(images: Iterable[Path], width: int = 800) -> List[Path]:
    return [resize_to_width(p, width) for p in images]


def render_blurb_on_image(image_path: Path, blurb: str, output_path: Optional[Path] = None) -> Path:
    """
    Draw a speech bubble (white rounded rectangle with a small tail) containing the blurb
    text in the lower half of the image. Ensures the bubble fully fits on screen.
    If output_path is None, overwrite input image.
    """
    out_path = output_path or image_path
    with Image.open(image_path).convert("RGBA") as base:
        w, h = base.size
        overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        # Font selection with fallbacks and scalable size
        font_paths = [
            "arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "DejaVuSans.ttf",
        ]
        font_path: Optional[str] = None
        for fp in font_paths:
            try:
                # Probe if the file can be used; actual size set below
                ImageFont.truetype(fp, size=10)
                font_path = fp
                break
            except Exception:
                continue
        # initial size heuristic
        start_size = max(18, w // 24)
        min_size = 12
        if font_path:
            font = ImageFont.truetype(font_path, size=start_size)
        else:
            font = ImageFont.load_default()

        margin = max(10, w // 50)
        padding = margin  # inner padding inside bubble
        # Tail dimensions relative to image
        tail_w = max(16, min(int(w * 0.08), 80))
        tail_h = max(12, min(int(h * 0.06), 50))

        # Max bubble area in lower half (reserve space for tail and margins)
        max_rect_w = min(int(w * 0.95), w - 2 * margin)
        max_rect_h = max(20, int(h * 0.45) - tail_h - 2 * margin)

        def wrap_text_to_width(text: str, font_obj: ImageFont.ImageFont, max_w: int) -> str:
            words = text.split()
            lines: List[str] = []
            line = ""
            for word in words:
                test = (line + " " + word).strip()
                try:
                    tw = draw.textlength(test, font=font_obj)  # type: ignore[attr-defined]
                except Exception:
                    tw = len(test) * (getattr(font_obj, 'size', 10))
                if tw <= max_w or not line:
                    line = test
                else:
                    lines.append(line)
                    line = word
            if line:
                lines.append(line)
            return "\n".join(lines)

        def measure(text: str, font_obj: ImageFont.ImageFont) -> tuple[int, int]:
            try:
                bbox = draw.multiline_textbbox((0, 0), text, font=font_obj)
                return bbox[2] - bbox[0], bbox[3] - bbox[1]
            except Exception:
                # very rough fallback
                lines = text.split("\n")
                line_h = getattr(font_obj, 'size', 12) + 6
                width_est = max((len(ln) for ln in lines), default=1) * getattr(font_obj, 'size', 12)
                height_est = len(lines) * line_h
                return width_est, height_est

        # Find font size and wrapped text that fit into the lower-half bubble area
        current_size = getattr(font, 'size', start_size)
        rect_w = max_rect_w
        best_text = blurb
        if font_path:
            font = ImageFont.truetype(font_path, size=current_size)
        wrapped = wrap_text_to_width(blurb, font, rect_w - 2 * padding)
        text_w, text_h = measure(wrapped, font)
        rect_h = text_h + 2 * padding

        # Try to shrink font until it fits height; also widen up to max width if helpful
        while (rect_h > max_rect_h or text_w + 2 * padding > rect_w) and (current_size > min_size or rect_w < max_rect_w):
            # First, use the maximum allowed width
            rect_w = max_rect_w
            wrapped = wrap_text_to_width(blurb, font, rect_w - 2 * padding)
            text_w, text_h = measure(wrapped, font)
            rect_h = text_h + 2 * padding
            if rect_h <= max_rect_h and text_w + 2 * padding <= rect_w:
                break
            # Then reduce font size if possible
            if font_path and current_size > min_size:
                current_size = max(min_size, current_size - 2)
                font = ImageFont.truetype(font_path, size=current_size)
                wrapped = wrap_text_to_width(blurb, font, rect_w - 2 * padding)
                text_w, text_h = measure(wrapped, font)
                rect_h = text_h + 2 * padding
            else:
                break

        # If still too tall, truncate with ellipsis to fit
        if rect_h > max_rect_h:
            lines = wrapped.split("\n")
            new_lines: List[str] = []
            for ln in lines:
                new_lines.append(ln)
                _, th = measure("\n".join(new_lines), font)
                if th + 2 * padding > max_rect_h:
                    # remove last line and add ellipsis to previous line
                    new_lines = new_lines[:-1]
                    if new_lines:
                        last = new_lines[-1]
                        # ensure last line with ellipsis fits width
                        ell = "…"
                        while True:
                            test = (last + ell).rstrip()
                            try:
                                tw = draw.textlength(test, font=font)  # type: ignore[attr-defined]
                            except Exception:
                                tw = len(test) * getattr(font, 'size', 10)
                            if tw <= rect_w - 2 * padding or not last:
                                new_lines[-1] = test
                                break
                            last = last[:-1]
                            if not last:
                                new_lines[-1] = ell
                                break
                    break
            wrapped = "\n".join(new_lines)
            text_w, text_h = measure(wrapped, font)
            rect_h = min(max_rect_h, text_h + 2 * padding)

        # Final rect width based on content but not exceeding limits
        rect_w = min(max(rect_w, text_w + 2 * padding), max_rect_w)

        # Position in lower half: horizontally centered; vertically above bottom with tail
        x = (w - rect_w) // 2
        y = max(int(h * 0.5 + margin), h - margin - tail_h - rect_h)
        rect_left = x
        rect_top = y
        rect_right = x + rect_w
        rect_bottom = y + rect_h

        # Draw speech bubble (rounded rectangle + tail), white fill with black outline
        bubble_fill = (255, 255, 255, 255)  # solid white
        outline = (0, 0, 0, 255)
        radius = max(8, min(rect_w, rect_h) // 10)
        try:
            draw.rounded_rectangle([rect_left, rect_top, rect_right, rect_bottom], radius=radius, fill=bubble_fill, outline=outline, width=3)
        except Exception:
            draw.rectangle([rect_left, rect_top, rect_right, rect_bottom], fill=bubble_fill, outline=outline, width=3)

        # Tail pointing slightly downward from bottom-center
        cx = (rect_left + rect_right) // 2
        tail_tip_y = min(h - margin, rect_bottom + tail_h)
        tail = [(cx - tail_w // 2, rect_bottom), (cx + tail_w // 2, rect_bottom), (cx, tail_tip_y)]
        draw.polygon(tail, fill=bubble_fill, outline=outline)
        # Emphasize tail outline (for PIL versions where polygon outline is thin)
        draw.line([tail[0], tail[2], tail[1], tail[0]], fill=outline, width=3)

        # Draw text centered inside bubble with black color
        tx = rect_left + (rect_w - text_w) // 2
        ty = rect_top + (rect_h - text_h) // 2
        draw.multiline_text((tx, ty), wrapped, font=font, fill=(0, 0, 0, 255), align="center")

        composed = Image.alpha_composite(base, overlay).convert("RGB")
        composed.save(out_path, format="JPEG", quality=92)
    return out_path
