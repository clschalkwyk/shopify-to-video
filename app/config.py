from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv


@dataclass
class Config:
    root_dir: Path
    processing_dir: Path
    llm_provider: Optional[str]
    openai_api_key: Optional[str]
    openrouter_api_key: Optional[str]
    llm_model: Optional[str]
    openrouter_model: Optional[str]
    tts_provider: str
    playht_api_key: Optional[str] = None
    playht_user_id: Optional[str] = None
    playht_voice: Optional[str] = None
    playht_voice_engine: Optional[str] = None
    playht_format: str = "mp3"
    playht_speed: float = 1.0
    playht_sample_rate: int = 44100
    log_level: str = "INFO"


def load_config() -> Config:
    # Load .env from project root if present
    # Determine project root as parent of this file's parent
    load_dotenv()
    root_dir = Path(__file__).resolve().parent.parent
    processing_dir = root_dir / "processing"
    llm_provider = os.getenv("LLM_PROVIDER", "openai").lower() if os.getenv("LLM_PROVIDER") else None
    openai_api_key = os.getenv("OPENAI_API_KEY")
    openrouter_api_key = os.getenv("OPENROUTER_API_KEY")
    # Model specification (LLM_MODEL takes precedence over provider-specific vars)
    llm_model = os.getenv("LLM_MODEL")
    openrouter_model = os.getenv("OPENROUTER_MODEL")
    tts_provider = os.getenv("TTS_PROVIDER", "playht").lower()
    playht_api_key = os.getenv("PLAYHT_API_KEY") or os.getenv("PLAY_HT_API_KEY")
    playht_user_id = os.getenv("PLAYHT_USER_ID") or os.getenv("PLAY_HT_USER_ID")
    playht_voice = os.getenv("PLAYHT_VOICE") or os.getenv("PLAY_HT_VOICE")
    playht_voice_engine = os.getenv("PLAYHT_VOICE_ENGINE") or os.getenv("PLAY_HT_VOICE_ENGINE")
    playht_format = os.getenv("PLAYHT_FORMAT") or os.getenv("PLAY_HT_FORMAT") or "mp3"
    try:
        playht_speed = float(os.getenv("PLAYHT_SPEED") or os.getenv("PLAY_HT_SPEED") or "1.0")
    except Exception:
        playht_speed = 1.0
    try:
        playht_sample_rate = int(os.getenv("PLAYHT_SAMPLE_RATE") or os.getenv("PLAY_HT_SAMPLE_RATE") or "44100")
    except Exception:
        playht_sample_rate = 44100
    return Config(
        root_dir=root_dir,
        processing_dir=processing_dir,
        llm_provider=llm_provider,
        openai_api_key=openai_api_key,
        openrouter_api_key=openrouter_api_key,
        llm_model=llm_model,
        openrouter_model=openrouter_model,
        tts_provider=tts_provider,
        playht_api_key=playht_api_key,
        playht_user_id=playht_user_id,
        playht_voice=playht_voice,
        playht_voice_engine=playht_voice_engine,
        playht_format=playht_format,
        playht_speed=playht_speed,
        playht_sample_rate=playht_sample_rate,
    )
