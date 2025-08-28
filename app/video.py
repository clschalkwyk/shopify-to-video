from __future__ import annotations

import tempfile
from pathlib import Path
from typing import List, Optional
import random

from .utils import ensure_dir, get_logger
from .images import render_blurb_on_image


def _default_frame_from_text(text: str, size=(1280, 720)) -> Path:
    # Lazily create a simple image with text using Pillow (avoid circular import)
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("RGB", size, color=(20, 20, 20))
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", size=48)
    except Exception:
        font = ImageFont.load_default()

    # wrap text
    lines = []
    words = text.split()
    line = ""
    max_width = int(size[0] * 0.8)
    for w in words:
        test = (line + " " + w).strip()
        try:
            tw = draw.textlength(test, font=font)  # type: ignore
        except Exception:
            tw = len(test) * (font.size if hasattr(font, 'size') else 10)
        if tw <= max_width or not line:
            line = test
        else:
            lines.append(line)
            line = w
    if line:
        lines.append(line)
    text = "\n".join(lines)

    bbox = draw.multiline_textbbox((0, 0), text, font=font)
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]
    x = (size[0] - text_w) // 2
    y = (size[1] - text_h) // 2
    draw.multiline_text((x, y), text, font=font, fill=(240, 240, 240))

    temp_dir = Path(tempfile.gettempdir())
    out = temp_dir / "genie3_default_frame.jpg"
    img.save(out, format="JPEG", quality=90)
    return out


def create_video(images: List[Path], audio_path: Path, blurb: Optional[str], out_path: Path, fps: int = 24) -> Path:
    """
    Compose a simple video from images and audio. Overlay blurb on first image if provided.
    """
    logger = get_logger(out_path.parent.parent if out_path else None)
    ensure_dir(out_path.parent)

    # Lazy import MoviePy to avoid hard dependency at import time
    try:
        from moviepy.editor import ImageClip, AudioFileClip, concatenate_videoclips, CompositeAudioClip
        from moviepy.audio.fx.all import audio_loop
    except Exception as e:
        raise RuntimeError("MoviePy is required to create videos. Please install moviepy and ensure FFmpeg is available.") from e

    # Prepare audio
    audio_clip = AudioFileClip(str(audio_path))
    audio_duration = float(audio_clip.duration or 5.0)
    logger.info(f"Audio duration: {audio_duration:.2f}s")

    # Ensure we have at least one frame
    if not images:
        default_img = _default_frame_from_text("Product Showcase")
        images = [default_img]

    # Optionally render blurb on first image
    first_image_path = Path(images[0])
    if blurb:
        try:
            # Write a persistent overlaid first frame into the video directory
            overlay_path = out_path.parent / (first_image_path.stem + "_blurb.jpg")
            render_blurb_on_image(first_image_path, blurb, overlay_path)
            first_image_path = overlay_path
        except Exception as e:
            logger.warning(f"Failed to render blurb overlay: {e}")

    per_image = max(2.0, audio_duration / max(1, len(images)))
    logger.info(f"Per-image duration: {per_image:.2f}s")

    clips: List[ImageClip] = []
    for idx, p in enumerate(images):
        path = first_image_path if idx == 0 else Path(p)
        clip = ImageClip(str(path)).set_duration(per_image)
        clips.append(clip)

    # Ensure final video is at least 3-5 seconds longer than the audio by appending a random slide at the end
    current_duration = per_image * len(images)
    pad_extra = random.uniform(3.0, 5.0)
    target_total = audio_duration + pad_extra
    if current_duration < target_total:
        deficit = target_total - current_duration
        # Choose a random slide from the available images (including the possibly overlaid first image)
        choices: List[Path] = [first_image_path] + [Path(p) for p in images[1:]] if images else [first_image_path]
        end_img = random.choice(choices)
        logger.info(f"Appending end slide '{end_img.name}' for {deficit:.2f}s to avoid cutoff (target extra {pad_extra:.2f}s)")
        end_clip = ImageClip(str(end_img)).set_duration(deficit)
        clips.append(end_clip)

    # Determine final video duration after any padding
    try:
        final_video_duration = sum(float(c.duration or 0.0) for c in clips)
    except Exception:
        # Fallback to conservative estimate
        final_video_duration = max(current_duration, target_total)
    logger.info(f"Final video duration (estimated): {final_video_duration:.2f}s")

    # Build audio track with optional background music at 30% volume, matched to full video length
    composite_audio = audio_clip
    extra_audio_clips: list = []
    try:
        assets_dir = Path(__file__).resolve().parent / "assets" / "audio"
        candidates = [p for p in assets_dir.glob("*") if p.suffix.lower() in {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg"} and p.is_file()]
        if candidates:
            bg_path = random.choice(candidates)
            logger.info(f"Using background music: {bg_path.name} at 30% volume; fitting to {final_video_duration:.2f}s")
            bg_clip = AudioFileClip(str(bg_path))
            if (bg_clip.duration or 0) <= 0:
                bg_clip.close()
            else:
                bg_duration = float(bg_clip.duration)
                if bg_duration < final_video_duration:
                    bg_fitted = audio_loop(bg_clip, duration=final_video_duration)
                else:
                    bg_fitted = bg_clip.subclip(0, final_video_duration)
                bg_fitted = bg_fitted.volumex(0.2)
                composite_audio = CompositeAudioClip([audio_clip, bg_fitted]).set_duration(final_video_duration)
                # Track for cleanup
                extra_audio_clips.extend([bg_clip, bg_fitted, composite_audio])
        else:
            logger.info("No background music files found in app\\assets\\audio; proceeding without BGM.")
    except Exception as e:
        logger.warning(f"Failed to prepare background music: {e}")
        composite_audio = audio_clip

    video = concatenate_videoclips(clips, method="compose")
    video = video.set_audio(composite_audio)

    # Write output
    video.write_videofile(
        str(out_path),
        fps=fps,
        codec="libx264",
        audio_codec="aac",
        temp_audiofile=str(out_path.with_suffix(".temp-audio.m4a")),
        remove_temp=True,
        threads=2,
        logger=None,
    )

    # Close resources
    for c in clips:
        c.close()
    # Close base audio and video
    try:
        audio_clip.close()
    except Exception:
        pass
    try:
        video.close()
    except Exception:
        pass
    # Close any additional audio clips we created (bg music and composite)
    try:
        for ac in extra_audio_clips:
            try:
                ac.close()
            except Exception:
                pass
    except Exception:
        pass

    logger.info(f"Video written to {out_path}")
    return out_path
