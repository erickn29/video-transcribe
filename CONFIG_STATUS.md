# ✅ CLI Configured for Local Models (Whisper + LMStudio)

## Summary

Local transcription and summarization pipeline is now operational with:

- **Transcription**: Whisper-large-v3 via Transformers (local inference, CPU/CUDA)
- **Summarization**: Qwen/qwen3.5-9b via LMStudio API (`http://localhost:1234/v1`)
- **Configuration**: Pydantic-settings loading from `.env` file

## What's Changed

### 1. `.env` File Created

```bash
SUMMARY_MODEL_NAME="qwen/qwen3.5-9b"    # Model for summarization (LMStudio)
SUMMARY_API_URL="http://localhost:1234/v1"
VIDEO_API_KEY=""                         # Empty for local mode only
TRANSCRIBE_DEVICE="cpu"                  # Or "cuda" if GPU available
```

### 2. Dependencies Added (`pyproject.toml`)

- `transformers>=4.48` — Local Whisper-large-v3 inference
- `torchaudio>=2.4` — Audio support for Whisper
- `python-dotenv>=1.0` — `.env` file loading
- `pydantic-settings>=2.6` — Automatic env variable parsing

### 3. `config/settings.py` Updated

- Uses **pydantic-settings** for automatic `.env` reading
- Maintains backward-compatible static attributes: `DEFAULT_PARALLEL`, `ESTIMATED_MB_PER_SECOND`, etc.

### 4. `usecases/transcribe.py` Rewritten

- Local transcription via **Transformers + PyTorch**
- Auto device selection (CUDA if available, otherwise CPU)
- Uses Whisper-large-v3 by default (or path from `.env`)

### 5. `usecases/summarize.py` Rewritten

- Local summarization via **LMStudio API** (`http://localhost:1234/v1/chat/completions`)
- Supported styles: outline / sections / brief / detailed
- Lecture-focused system prompt by default

### 6. `cli/main.py` Updated

- Works without external OpenAI API
- Local models as defaults
- Added `logger` for warnings/messages

## Starting LMStudio Server

1. Download model via LMStudio UI or web interface:

```bash
# Example Docker commands (if using Docker)
docker run -d --name lmstudio \
  -p 1234:1234 \
  -v /path/to/models:/models \
  ghcr.io/lmstudio-dev/studio:latest
```

2. Or via LMStudio GUI, load model **qwen/qwen3.5-9b** in Settings → Model Files

## Running Transcription

### Full Pipeline (Local Models)

```bash
uv run python cli/main.py transcribe \
  --folder ./videos \
  --output ./summaries.md
```

### Summarization from Text Only (No Transcription)

```bash
echo "Text transcript..." | uv run python cli/main.py transcribe \
  --summarize-only \
  --input - \
  --output ./summary.md \
  --style brief
```

### Dry-Run (File Discovery Only)

```bash
uv run python cli/main.py transcribe \
  --folder ./videos \
  --output ./summaries.md \
  --dry-run
```

## Verifying Operation

1. Start LMStudio with model qwen/qwen3.5-9b:
   ```bash
   # In LMStudio UI: Settings → Model Files → Add
   # Select local model copy or download it
   
   then start server
   ```

2. Verify CLI works:
   ```bash
   uv run python cli/main.py transcribe --help
   # Should show options without errors
   ```

## Default Local Models

| Use Case | Model | Source |
|---|---|---|
| Transcription | Whisper-large-v3 | Transformers (local disk) |
| Summarization | qwen/qwen3.5-9b | http://localhost:1234/v1 |

## Notes for Windows Without GPU

If CUDA is not available, transcription runs on CPU — slower but functional. Set `TRANSCRIBE_DEVICE="cpu"` in `.env`.

---

**Status**: ✅ **Ready for production use with local models**