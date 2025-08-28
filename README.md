# Genie3: Video Generator from Shopify Product (LangChain-enabled)

This project implements a pipeline that takes a Shopify product URL and generates a simple narrated video using the product's title, description, and images. It follows the plan in IMPLEMENTATION_PLAN.md and requirements in spec.md.

Features:
- Creates a job directory: processing\todo-YYYYMMDD-HHMMSS
- Fetches product JSON (with retries) via the .json Shopify endpoint
- Extracts title, description (HTML stripped), and image URLs
- Downloads images and resizes them to 800px width (keeps aspect ratio)
- Generates a voice-over script and a short blurb (LangChain/OpenRouter if available; template fallback otherwise)
- Synthesizes audio (PlayHT by default if configured; falls back to gTTS, then silence)
- Assembles a video with images and audio; overlays the blurb on the first frame

## 1) Setup

1. Python 3.10+
2. Install system FFmpeg (recommended) so MoviePy can encode video and audio:
   - Windows: https://www.gyan.dev/ffmpeg/builds/ (add ffmpeg\bin to PATH)
3. Create a virtual environment and install requirements:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

4. Optional: Configure environment in a .env file at project root. The app reads env vars via python-dotenv.

Environment variables recognized by app\config.py:

```
# --- LLM configuration ---
# Choose LLM provider (optional). If not set, the pipeline may infer based on which API key is present.
LLM_PROVIDER=openai            # or: openrouter

# Generic model override (takes precedence over provider-specific model vars)
LLM_MODEL=openai/gpt-4o-mini

# OpenAI (optional; used when LLM_PROVIDER=openai or when OPENAI_API_KEY is present)
OPENAI_API_KEY=sk-...

# OpenRouter (optional; enables LLM via OpenRouter when set)
OPENROUTER_API_KEY=or-...
# Provider-specific model (used if LLM_MODEL not set)
OPENROUTER_MODEL=openai/gpt-4o-mini

# --- TTS configuration ---
# TTS provider. Default in config is 'playht'. If PlayHT is not configured/available,
# the pipeline automatically falls back to gTTS, then to a short silent track.
TTS_PROVIDER=playht            # or: gtts

# PlayHT credentials and options (both PLAYHT_* and PLAY_HT_* prefixes are accepted)
PLAYHT_API_KEY=...
PLAYHT_USER_ID=...
# Optional voice settings
PLAYHT_VOICE=en-US-Mike
PLAYHT_VOICE_ENGINE=            # e.g., "Play3.0-mini" or dialog engine id
PLAYHT_FORMAT=mp3               # mp3 (default), wav, etc.
PLAYHT_SPEED=1.0                # float
PLAYHT_SAMPLE_RATE=44100        # int
```

Notes:
- If no LLM API key is configured (OPENAI_API_KEY or OPENROUTER_API_KEY), the pipeline uses a simple deterministic template for script/blurb generation.
- For TTS: with TTS_PROVIDER=playht, set PLAYHT_API_KEY and PLAYHT_USER_ID. If missing, it will try gTTS; if that fails, it generates silence so the video can still be produced.

## 2) Usage

All artifacts are written inside a per-job directory under processing\.

- Run the full pipeline for a URL (built-in pipeline):

  ```powershell
  python -m app.cli run-url --url "https://examplestore.myshopify.com/products/awesome-product"
  ```

- Run the pipeline using LangChain RunnableSequence (if LangChain available):

  ```powershell
  python -m app.cli run-url --url "https://examplestore.myshopify.com/products/awesome-product" --langchain
  ```

- Enqueue only (creates the job folder and input_url.txt):

  ```powershell
  python -m app.cli enqueue --url "https://examplestore.myshopify.com/products/awesome-product"
  ```

- Process an existing job directory:

  ```powershell
  python -m app.cli run-job --job "processing\todo-20250101-123000"
  ```

## 3) Outputs per Job

A typical job directory contains:

```
processing\todo-YYYYMMDD-HHMMSS\
  input_url.txt
  product.json
  title.txt
  description.txt
  images\
    000.jpg
    001.jpg
    ...
  prompts\
    script_prompt.txt
    blurb_prompt.txt
  script.txt
  blurb.txt
  audio\
    voiceover.mp3
  video\
    output.mp4
  logs\
    pipeline.log
```

## 4) Notes and Troubleshooting

- Shopify JSON: The fetcher tries multiple `.json` URL patterns based on the product URL you provide.
- LLM: If OPENROUTER_API_KEY is set, generation uses OpenRouter via LangChain; otherwise the project uses a fallback template.
- TTS: Default provider per config is PlayHT. If not configured or it fails, the pipeline falls back to gTTS (internet required), then generates a short silent track so the video can still be produced.
- MoviePy/FFmpeg: If video writing fails, ensure FFmpeg is installed and available on PATH.
- Fonts: If Arial is not available, Pillow will fall back to its default bitmap font.

## 5) Development

- Main modules are under app/:
  - config.py, utils.py, queue.py, fetch.py, extract.py, images.py, llm.py, tts.py, video.py, pipeline.py, lcpipe.py, cli.py
- Run in editable mode (optional): `pip install -e .` (no pyproject provided; not required for usage)

## 6) License

MIT (or project default).
