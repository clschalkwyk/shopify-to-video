from __future__ import annotations

from pathlib import Path
from typing import Optional

from .config import load_config, Config
from .utils import write_text, get_logger

# LangChain imports are optional; guard at runtime
try:
    from langchain_openai import ChatOpenAI
    from langchain.prompts import PromptTemplate
except Exception:  # pragma: no cover - optional
    ChatOpenAI = None  # type: ignore
    PromptTemplate = None  # type: ignore


#             You are a **direct‑response copy assassin** crafting thumb‑stopping 30‑second VO scripts for TikTok/Reels.
#
#             voiceover_language = {voiceover_language}
#             {language_instruction}
#
#             OBJECTIVE
#             Write a MAX‑80‑WORD voice‑over that turns a distracted scroller into a buyer.
#
#             PRODUCT CONTEXT
#             - Name: {product_info['title'].lower().replace('by wikus schalkwyk', '').strip()}
#             - Type: {product_info['product_type']}
#             - Offer Snapshot: {product_info['description']}
#
#             ESSENTIAL RULES
#             - Conversational, energetic, slightly punchy.
#             - Second‑person (“you”, “your”).
#             - NO emojis, hashtags, symbols, artist names, vendor mentions, or material specs.
#             - Keep contractions natural (“don’t”, “you’ll”).
#             - Hard stop at 80 words—brevity sells.
#
#             ONLY RETURN VOICEOVER TEXT

SCRIPT_PROMPT = (
    "You are a **direct‑response copy assassin** crafting thumb‑stopping 30‑second scripts for TikTok/Reels. Create a concise, engaging voice-over script for a product video. "
    "## OBJECTIVE\n\n"
    "Write a MAX‑80‑WORD voice‑over that turns a distracted scroller into a buyer.\n\n"
    "## PRODUCT CONTEXT\n\n"
    "Title: {title}\n"
    "Description: {description}\n"
    "Number of images: {n_images}\n\n"
    "## ESSENTIAL RULES\n\n"
    "- Conversational, friendly tone.\n"
    "- Brief intro, 3 benefits, short call-to-action.\n"
    "- Avoid repeating the exact product title too many times.\n"
    "- Conversational, energetic, slightly punchy.\n"
    "- Second‑person (“you”, “your”).\n"
    "- NO emojis, hashtags, symbols, artist names, vendor mentions, or material specs.\n"
    "- Keep contractions natural (“don’t”, “you’ll”).\n"
    "- Hard stop at 80 words—brevity sells.\n"
)

BLURB_PROMPT = (
    "Write a short on-screen blurb (max 4 words) for the first image, "
    "a Tiktok scroll stopper. Keep it punchy.\n\n"
    "Title: {title}\n"
    "Description: {description}\n"
)


def _call_openrouter(prompt: str, model: str, api_key: str) -> str:
    llm = ChatOpenAI(model=model, temperature=0.7, api_key=api_key, base_url="https://openrouter.ai/api/v1")
    # Using simple prompt as messages is handled by LangChain internally
    result = llm.invoke(prompt)
    # result can be AIMessage or str depending on LC version
    try:
        return result.content  # type: ignore[attr-defined]
    except Exception:
        return str(result)


def generate_script(title: str, description: str, n_images: int, job_dir: Optional[Path] = None, cfg: Optional[Config] = None) -> str:
    cfg = cfg or load_config()
    logger = get_logger(job_dir)
    rendered = SCRIPT_PROMPT.format(title=title, description=description[:2000], n_images=n_images)
    if job_dir:
        write_text(job_dir / "prompts" / "script_prompt.txt", rendered)

    text: Optional[str] = None
    if cfg.openrouter_api_key and ChatOpenAI is not None:
        try:
            model = cfg.llm_model or cfg.openrouter_model or "openai/gpt-4o-mini"
            text = _call_openrouter(rendered, model, cfg.openrouter_api_key)
            logger.info(f"Generated script via OpenRouter (model={model})")
        except Exception as e:
            logger.warning(f"OpenRouter failed, falling back to template: {e}")
    if text is None:
        # Fallback simple template-based copy
        benefits_hint = "Focus on top benefits and how it solves user problems."
        text = (
            f"Introducing {title}! {benefits_hint}\n\n"
            f"{description[:600]}\n\n"
            f"Discover more and elevate your day with {title}."
        )
        logger.info("Generated script via fallback template")

    if job_dir:
        write_text(job_dir / "script.txt", text)
    return text


def generate_blurb(title: str, description: str, job_dir: Optional[Path] = None, cfg: Optional[Config] = None) -> str:
    cfg = cfg or load_config()
    logger = get_logger(job_dir)
    rendered = BLURB_PROMPT.format(title=title, description=description[:800])
    if job_dir:
        write_text(job_dir / "prompts" / "blurb_prompt.txt", rendered)

    text: Optional[str] = None
    if cfg.openrouter_api_key and ChatOpenAI is not None:
        try:
            model = cfg.llm_model or cfg.openrouter_model or "openai/gpt-4o-mini"
            text = _call_openrouter(rendered, model, cfg.openrouter_api_key)
            # ensure <= 12 words
            words = text.strip().split()
            if len(words) > 12:
                text = " ".join(words[:12])
            logger.info(f"Generated blurb via OpenRouter (model={model})")
        except Exception as e:
            logger.warning(f"OpenRouter failed for blurb, fallback: {e}")
    if text is None:
        # Simple heuristic: take first 8-12 words from description or use title
        base = description.strip() or title
        words = base.split()
        text = " ".join(words[: min(12, max(8, len(words)))]) or title
        logger.info("Generated blurb via fallback template")

    if job_dir:
        write_text(job_dir / "blurb.txt", text)
    return text
