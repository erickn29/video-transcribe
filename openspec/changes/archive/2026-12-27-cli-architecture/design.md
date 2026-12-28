# Design: CLI entry point with shared UseCases layer

## Context

See `proposal.md` — **Why** we are moving from full-stack web framework to lightweight CLI.

Architectural goal: create console entry point while extracting business logic to shared layer for future growth on web API.

## Goals / Non-Goals

**Design goals:**
- Create minimalistic CLI entry point via `click` or `typer`
- Extract UseCases layer as shared business logic (independent of implementation)
- Use SQLite for metadata persistence
- Support async processing for long-running operations (transcription)
- Enable migration to web API without rewriting logic

**Non-Goals (out of scope for this change):**
- Full WebSocket streaming (not implementing now)
- Real-time progress callbacks
- Multi-device sync
- Web service implementation now, only architecture planning

## Decisions

### 1. CLI framework: `click` vs `typer`

**Chosen:** `click`  
**Alternatives:**
- `typer` — more modern type hints but heavier (~30KB vs ~15KB)
- `argparse` — built-in but no autocomplete, better UX

**Why click:**
```python
@click.command()
@click.option('--folder', required=True)
def transcribe(folder: str):
    ...
```
Minimalistic, sufficient for CLI.

### 2. UseCases pattern

**Chosen:** Shared UseCases without dependency injection  
**Alternatives:**
- Dependency Injection (complex for simple CLI)
- Monolithic service class

**Why no DI:**
```python
class VideoTranscriberService:
    def __init__(self, repo: VideoRepository):
        self.repo = repo  # dependency injection via constructor
    
    async def process_batch(self, folder: str, output_md: str):
        # Shared logic — independent of CLI/WEB
        pass
```

UseCases layer can be wrapped in FastAPI later without changes.

### 3. Async processing for transcription

**Chosen:** `asyncio` + asyncio.gather()  
**Alternatives:**
- ThreadPoolExecutor (blocking)
- Redis queue (too complex for CLI)

**Why asyncio:**
```python
async def process_video(video_path: str):
    # Non-blocking I/O for API calls and file reads
    transcription = await transcribe_api(video_path)
    summary = await summarize_llm(transcription)
    return {video_path: summary}

tasks = [process_video(v) for v in videos]
results = await asyncio.gather(*tasks)  # 300MB × N → parallel!
```

### 4. SQLite instead of PostgreSQL/Redis

**Chosen:** sqlite3 (built-in Python)  
**Alternatives:**
- SQLAlchemy + PostgreSQL
- Plain sqlite3

**Why plain sqlite3:**
- No dependency on PostgreSQL driver
- Sufficient for CLI metadata (progress, errors, results)
- Simpler migration path if need to go web later

### 5. External API choices

**Chosen:** `whisper-openai` + OpenAI LLM  
**Alternatives:**
- `transformers` for local Whisper (memory heavy ~6GB+)
- Other LLM providers (Anthropic, Google)

**Why whisper-openai:**
- Optimal balance: accuracy vs latency
- Context window sufficient for lectures (150k tokens)
- Simple API integration

### 6. Architecture diagram

```
┌─────────────────────────────────────────────────────┐
│                    CLI Layer                        │
│   video-transcribe [--folder=<dir> --output=<path>] │
└─────────────────────────────────────────────────────┘
                   ↙              ↘
    ┌──────────────────────┬──────────────────────┐
    │   VideoProcessor     │   SQLite Repository  │
    │   (orchestrator)    │   (metadata, progress)│
    └──────────────────────┴──────────────────────┘
                  ↙              ↘
      ┌─────────────────┬──────────────────────┐
      │ TranscribeUseCase  │ SummarizeUseCase    │
      │ (shared logic)   │  (shared logic)     │
      └─────────────────┴──────────────────────┘
```

**Flow:**
```
1. CLI args → VideoProcessor initialized with SQLite repo
2. VideoProcessor.scan(folder) → [video1.mp3, video2.mp3]
3. For each video:
     a. TranscribeUseCase.transcribe(video_path) → text
     b. SummarizeUseCase.summarize(text) → summary
4. Write results to markdown output
```

### 7. Error handling strategy

**Chosen:** Async exceptions + retry logic  
**Alternatives:**
- Blocking retries (complex in async)
- Ignore errors (too aggressive)

```python
class TranscribeError(Exception): pass
class SummaryError(Exception): pass

async def transcribe_with_retry(url: str, max_retries=3):
    for attempt in range(max_retries):
        try:
            return await api.transcribe(url)
        except RateLimitError as e:
            if attempt == max_retries - 1:
                raise TranscribeError(str(e))
            await asyncio.sleep(2 ** attempt)  # Exponential backoff
```

## Risks / Trade-offs

| Risk | Impact | Mitigation |
|------|--------|------------|
| API rate limits (OpenAI ~60 req/min) | Processing stops early | Implement retry + batch smaller, add --api-key rotation support |
| Async errors propagate incorrectly | Silent data loss | Wrap all UseCases in try/except, save to SQLite repo.error_log |
| Memory spikes with 10+ parallel videos | OOM on low RAM | Limit parallelism: `asyncio.Semaphore(3)` — process 3 concurrent max |
| Context window overflow for long lectures | Truncated summaries | Split transcription by chunk, use summarization function for each part |

**Trade-off:** Parallelism vs Stability  
- **High parallelism (10+):** Faster but risky with API throttling  
- **Low parallelism (3):** More stable, async I/O still fast enough

## Migration Plan

### Short-term (now):
1. Create CLI via `click`
2. Write UseCases layer
3. Connect SQLite + whisper-openai

### Mid-term (web API growth):
```python
# Shared UseCases remain the same
class TranscribeUseCase:  # ← unchanged!
    async def transcribe(self, video_path: str) -> Transcript: ...

# Wrap in FastAPI:
@app.post("/api/v1/transcribe")
async def transcribe_endpoint(video_url: str):
    transcript = await transcribe_use_case.transcribe(video_url)
    return transcript.dict()
```

### Rollback strategy:
If need to return to web framework:
1. Restore FastAPI dependencies via pip install
2. Switch CLI entry to `uvicorn main:app` instead of `click`
3. UseCases layer remains unchanged

## Open Questions

1. **Parallelism limit:** 3 concurrent or 5?  
   → Try 3, measure time-to-complete on test sample (10×300MB)

2. **API key management:** Hardcode in CLI or via `--api-key` + env var?  
   → Support both: `VIDEO_API_KEY=xxx ./video-transcribe` OR `--api-key xxx`

3. **Summary format:** Markdown sections or outline bullets?  
   → Markdown sections (per proposal.md — place to write in markdown file)
