# video-transcriber

Lightweight CLI for transcribing and summarizing lecture videos (`.mp3`,
`.mp4`, `.wav`) with OpenAI Whisper + a chat model. Business logic lives in a
shared `usecases/` layer, so it can later be wrapped in a web API without
rewriting.

## Requirements

- Python 3.12+
- [uv](https://docs.astral.sh/uv/)
- `OPENAI_API_KEY` (or `VIDEO_API_KEY`) environment variable, or `--api-key`
- Optional: `ffprobe` (FFmpeg) for duration estimates in `--dry-run`

## Installation

```bash
uv sync
```

The CLI is available as `uv run video-transcribe` (or
`uv run python cli/main.py`).

## Usage

### Full pipeline: transcribe + summarize

```bash
uv run video-transcribe transcribe \
  --folder ./videos \
  --output ./summaries.md
```

Writes `summaries.md` with a table of contents plus one per-video Markdown file
next to it. Metadata is stored in `.video_transcriber.db` in the output folder.

### Transcription only (no summaries)

```bash
uv run video-transcribe transcribe \
  --folder ./videos \
  --output ./transcripts.md \
  --transcribe-only
```

### Summarization only (from existing text)

```bash
uv run video-transcribe transcribe \
  --summarize-only \
  --input ./lecture-transcript.txt \
  --output ./summary.md \
  --style brief
```

`--input` accepts a file path, raw text, or `-` to read stdin.

### Dry run (no API calls)

```bash
uv run video-transcribe transcribe \
  --folder ./videos \
  --output ./summaries.md \
  --dry-run
```

Lists detected files with size and duration, shows the pipeline and estimated
time, and exits without making any API calls.

### Higher parallelism

```bash
uv run video-transcribe transcribe \
  --folder ./videos \
  --output ./summaries.md \
  --parallel 5
```

Default is `3`; allowed range is `1`–`20`.

## Options

| Option | Description |
|---|---|
| `--folder PATH` | Directory with media files (required unless `--summarize-only`) |
| `--output PATH` | Output Markdown file (required) |
| `--api-key KEY` | OpenAI key, overrides `VIDEO_API_KEY` / `OPENAI_API_KEY` |
| `--parallel INT` | Concurrent jobs, default `3`, range `1`–`20` |
| `--dry-run` | List files and estimates, no API calls |
| `--transcribe-only` | Write raw transcripts instead of summaries |
| `--summarize-only` | Skip transcription, summarize `--input` |
| `--input VALUE` | Text, file path or `-` for stdin (with `--summarize-only`) |
| `--style STYLE` | `outline` (default), `sections`, `brief`, `detailed` |
| `--template PATH` | Custom prompt template file (advanced) |
| `--verbose` / `--debug` | More logging / API request logging |

## Summary styles

| Style | Output |
|---|---|
| `outline` (default) | Title + table of contents + grouped bullet points |
| `sections` | Introduction / Key Points / Conclusion |
| `brief` | 1–2 plain paragraphs |
| `detailed` | Study document with detailed notes, key quotes and examples |

## Output layout

```text
output_dir/
├── summaries.md              # combined document with TOC
├── .video_transcriber.db     # SQLite progress and error log
└── lecture-01.md             # per-file summaries
```

With `--transcribe-only`, per-file artifacts are `lecture-01.transcript.txt`.

## Errors and retries

Transient API failures (rate limits, timeouts, 5xx) are retried with
exponential backoff: 1 s, then 2 s, for up to 3 attempts. Permanently failed
files are recorded in the `errors` table of `.video_transcriber.db` with
`error_type`, `error_message` and `retry_count`.

## Troubleshooting

- **API key required** — export `VIDEO_API_KEY="sk-..."` or pass `--api-key`.
- **Rate limit exceeded** — lower `--parallel` and retry.
- **No video files found** — supported extensions are `.mp3`, `.mp4`, `.wav`.

## Architecture

```text
CLI (cli/main.py)
      │
VideoProcessor (usecases/processor.py)
      ├── TranscribeUseCase (usecases/transcribe.py)
      ├── SummarizeUseCase  (usecases/summarize.py)
      └── VideoRepository   (repository/video.py, SQLite)
```

## Development checks

```bash
uv run python cli/main.py --help
uv run python cli/main.py transcribe --help
```

## License

MIT
