from __future__ import annotations

from pathlib import Path
from typing import Optional
import wave
import time

from .config import load_config, Config
from .utils import ensure_dir, get_logger


def _write_silence(out_path: Path, duration: float = 5.0) -> Path:
    """Write a silent mono WAV file (16-bit, 44100 Hz) for the given duration.

    If out_path does not end with .wav, its suffix will be changed to .wav.
    """
    ensure_dir(out_path.parent)
    if out_path.suffix.lower() != ".wav":
        out_path = out_path.with_suffix(".wav")

    framerate = 44100
    nframes = int(framerate * max(0.1, float(duration)))
    with wave.open(str(out_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)  # 16-bit PCM
        wf.setframerate(framerate)
        wf.writeframes(b"\x00\x00" * nframes)
    return out_path


def synthesize_voiceover(text: str, job_dir: Path, provider: Optional[str] = None, cfg: Optional[Config] = None) -> Path:
    cfg = cfg or load_config()
    provider = (provider or cfg.tts_provider or "gtts").lower()
    logger = get_logger(job_dir)
    audio_dir = job_dir / "audio"
    ensure_dir(audio_dir)

    mp3_path = audio_dir / "voiceover.mp3"
    wav_path = audio_dir / "voiceover.wav"

    if provider == "playht":
        # Prefer MP3 unless explicitly overridden
        fmt = (cfg.playht_format or "mp3").lower() if hasattr(cfg, "playht_format") else "mp3"
        out_path = mp3_path if fmt == "mp3" else wav_path.with_suffix(f".{fmt}")
        api_key = getattr(cfg, "playht_api_key", None)
        user_id = getattr(cfg, "playht_user_id", None)
        voice = getattr(cfg, "playht_voice", None)
        speed = getattr(cfg, "playht_speed", 1.0)
        sample_rate = getattr(cfg, "playht_sample_rate", 48000)
        voice_engine = getattr(cfg, "playht_voice_engine", None)

        if not api_key or not user_id:
            logger.warning("PlayHT credentials missing (PLAYHT_API_KEY or PLAYHT_USER_ID). Falling back to gTTS/silence.")
        else:
            try:
                # Prefer the official pyht SDK per https://docs.play.ht/reference/python-sdk
                import time
                from pyht import Client as PyhtClient  # type: ignore
                from pyht.client import TTSOptions  # type: ignore
                logger.info(f"Generating TTS audio using pyht SDK: {out_path}")
                logger.info(f"PlayHT TTS parameters: voice={voice}, voice_engine={voice_engine}, format={fmt}, speed={speed}, sample_rate={sample_rate}")
                # Force WAV when dialog voice_engine is used for better compatibility
                effective_fmt = fmt
                if voice_engine and effective_fmt != "wav":
                    effective_fmt = "wav"
                if effective_fmt == "wav" and out_path.suffix.lower() != ".wav":
                    out_path = out_path.with_suffix(".wav")
                ensure_dir(out_path.parent)
                client = PyhtClient(user_id=user_id, api_key=api_key)
                try:
                    try:
                        options = TTSOptions(voice=voice) if voice else TTSOptions()
                    except TypeError:
                        options = TTSOptions(voice=voice or "")
                    with open(out_path, "wb") as f:
                        kwargs = {}
                        if voice_engine:
                            kwargs["voice_engine"] = voice_engine
                        for chunk in client.tts(text or "", options, **kwargs):
                            if chunk:
                                f.write(chunk)
                    logger.info(f"Generated TTS audio using pyht SDK: {out_path}")
                    return out_path
                finally:
                    # Ensure the pyht client shuts down any background resources
                    try:
                        close_fn = getattr(client, "close", None)
                        if callable(close_fn):
                            close_fn()
                    except Exception:
                        pass
            except ImportError:
                logger.info("pyht SDK not installed; using HTTP fallback.")
                # HTTP fallback (previous implementation)
                import requests
                url = "https://api.play.ht/api/v2/tts/stream"
                headers = {
                    "Authorization": f"Bearer {api_key}",
                    "X-User-Id": user_id,
                    "Content-Type": "application/json",
                }
                payload = {
                    # Some PlayHT docs use 'text', others 'input'. We'll provide both for compatibility.
                    "text": text,
                    "input": text,
                    **({"voice": voice} if voice else {}),
                    "output_format": fmt,
                    "speed": float(speed),
                    "sample_rate": int(sample_rate),
                }

                logger.info(f"Generating TTS audio using PlayHT (HTTP): {out_path}")
                logger.info(
                    f"PlayHT TTS parameters: voice={voice}, speed={speed}, sample_rate={sample_rate}, format={fmt}"
                )
                max_attempts = 3
                for attempt in range(1, max_attempts + 1):
                    try:
                        resp = requests.post(url, headers=headers, json=payload, timeout=60)
                        if resp.status_code == 200 and resp.content:
                            ensure_dir(out_path.parent)
                            with open(out_path, "wb") as f:
                                f.write(resp.content)
                            logger.info(f"Generated TTS audio using PlayHT (HTTP): {out_path}")
                            return out_path
                        # Retry on 429 and 5xx
                        if resp.status_code == 429 or 500 <= resp.status_code < 600:
                            raise RuntimeError(f"PlayHT TTS transient failure (status {resp.status_code}): {resp.text[:200]}")
                        # Non-retryable client error
                        logger.warning(f"PlayHT TTS failed (status {resp.status_code}): {resp.text[:200]}")
                        break
                    except Exception as e:
                        logger.warning(f"PlayHT TTS error (attempt {attempt}/{max_attempts}): {e}")
                        if attempt < max_attempts:
                            backoff = 1 * (2 ** (attempt - 1))
                            logger.info(f"Retrying PlayHT TTS in {backoff:.1f}s...")
                            try:
                                time.sleep(backoff)
                            except Exception:
                                pass
                        else:
                            logger.warning("Exhausted PlayHT TTS retry attempts.")
            except Exception as e:
                logger.warning(f"pyht SDK path failed, will try HTTP fallback: {e}")
                # HTTP fallback (previous implementation)
                import requests
                url = "https://api.play.ht/api/v2/tts/stream"
                headers = {
                    "Authorization": f"Bearer {api_key}",
                    "X-User-Id": user_id,
                    "Content-Type": "application/json",
                }
                payload = {
                    # Some PlayHT docs use 'text', others 'input'. We'll provide both for compatibility.
                    "text": text,
                    "input": text,
                    **({"voice": voice} if voice else {}),
                    "output_format": fmt,
                    "speed": float(speed),
                    "sample_rate": int(sample_rate),
                }

                logger.info(f"Generating TTS audio using PlayHT (HTTP): {out_path}")
                logger.info(
                    f"PlayHT TTS parameters: voice={voice}, speed={speed}, sample_rate={sample_rate}, format={fmt}"
                )
                max_attempts = 3
                for attempt in range(1, max_attempts + 1):
                    try:
                        resp = requests.post(url, headers=headers, json=payload, timeout=60)
                        if resp.status_code == 200 and resp.content:
                            ensure_dir(out_path.parent)
                            with open(out_path, "wb") as f:
                                f.write(resp.content)
                            logger.info(f"Generated TTS audio using PlayHT (HTTP): {out_path}")
                            return out_path
                        # Retry on 429 and 5xx
                        if resp.status_code == 429 or 500 <= resp.status_code < 600:
                            raise RuntimeError(f"PlayHT TTS transient failure (status {resp.status_code}): {resp.text[:200]}")
                        # Non-retryable client error
                        logger.warning(f"PlayHT TTS failed (status {resp.status_code}): {resp.text[:200]}")
                        break
                    except Exception as e:
                        logger.warning(f"PlayHT TTS error (attempt {attempt}/{max_attempts}): {e}")
                        if attempt < max_attempts:
                            backoff = 1 * (2 ** (attempt - 1))
                            logger.info(f"Retrying PlayHT TTS in {backoff:.1f}s...")
                            try:
                                time.sleep(backoff)
                            except Exception:
                                pass
                        else:
                            logger.warning("Exhausted PlayHT TTS retry attempts.")
            except Exception as e:
                logger.warning(f"PlayHT TTS setup error: {e}")
        # Fallback chain: try gTTS then silence
        provider = "gtts"

    if provider == "gtts":
        try:
            from gtts import gTTS
            tts = gTTS(text=text or "", lang="en")
            tts.save(str(mp3_path))
            logger.info(f"Generated TTS audio using gTTS: {mp3_path}")
            return mp3_path
        except Exception as e:
            logger.warning(f"gTTS failed, falling back to silence: {e}")
            return _write_silence(wav_path)
    else:
        # Other providers can be implemented later
        logger.info(f"TTS provider '{provider}' not configured. Generating silence.")
        return _write_silence(wav_path)
