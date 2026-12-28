# Tasks

## 1. Project Setup

- [ ] 1.1 Initialize Python project with uv: uv init video-transcriber and verify pyproject.toml structure (dependencies empty, ready for CLI)

- [ ] 1.2 Add dependencies to pyproject.toml: click for CLI framework, whisper-openai or openai API client, iofiles for async I/O. Run uv sync and verify installation succeeds without errors

## 2. Directory Structure

- [ ] 2.1 Create project structure: usecases/, cli/, epository/, config/ directories under ackend/. Verify folders exist with ls -R or equivalent

- [ ] 2.2 Create CLI entry point script at cli/main.py with click command skeleton. Verify running python cli/main.py --help shows usage hint (even if no commands yet)

## 3. UseCases Layer Implementation

- [ ] 3.1 Implement usecases/scan.py: scan_folder(folder_path: str) function that recursively finds all .mp3/.mp4 video files, returns list of absolute paths sorted by modification time. Verify with test folder containing 3 video files ? returns exactly 3 paths

- [ ] 3.2 Implement usecases/transcribe.py: TranscribeUseCase class with:
  - __init__(self, api_key: Optional[str] = None)
  - sync def transcribe(self, video_path: str) -> TranscriptData 
  Verify with mock API call returning hardcoded transcription text for test file

- [ ] 3.3 Implement usecases/summarize.py: SummarizeUseCase class with:
  - __init__(self, api_key: Optional[str] = None)  
  - sync def summarize(self, transcript_text: str) -> SummaryData
  Verify with short mock transcript ? returns summary with sections

- [ ] 3.4 Implement usecases/processor.py: VideoProcessor orchestrator with:
  - __init__(self, transcribe_usecase: TranscribeUseCase, summarize_usecase: SummarizeUseCase)
  - sync def process_video(self, video_path: str) -> SummaryData
  - sync def process_batch(self, video_paths: List[str], output_md: str) -> Dict[str, SummaryData]  
  Verify with batch of 2 test files ? returns dict mapping paths to summaries

## 4. SQLite Repository Implementation

- [ ] 4.1 Implement epository/video.py: VideoRepository class with sqlite3 (no SQLAlchemy):
  - Constructor takes db path (default: {output_dir}/.video_transcriber.db)
  - Methods: save_processed(filepath, summary_path), save_error(filepath, error_type, message), get_progress(), load_errors()
  Verify by creating instance and calling save_processed ? row exists in .video_transcriber.db

- [ ] 4.2 Add database initialization/migration to repository module: ensure tables exist on startup (videos_processed, errors). Verify fresh db has correct schema via sqlite3 CLI

## 5. Async Processing & Parallelism

- [ ] 5.1 Implement async processing in usecases/*.py: wrap all I/O operations with sync def and wait. Verify functions marked as async and use await for non-blocking calls

- [ ] 5.2 Implement parallelism control using asyncio.Semaphore in processor.py: limit concurrent tasks to 3 by default, configurable via max_workers. Verify stress test with 10 test files ? only 3 API calls happen concurrently (check OpenAI rate limits or artificial sleep)

## 6. CLI Entry Point Implementation

- [ ] 6.1 Implement click command in cli/main.py:
  - Command: 	ranscribe, subcommand with flags:
    - --folder PATH (required): directory with video files
    - --output PATH (required): output markdown file path  
    - --api-key KEY (optional, override VIDEO_API_KEY env var)
    - --parallel INT (optional, default 3, range 1-20)
    - --dry-run (flag): list files, show estimated time, exit 0 without processing
  Verify running python cli/main.py transcribe --help shows all options

- [ ] 6.2 Implement CLI main entry point: if __name__ == "__main__": transcribe_cli() where cli is click Command(). Verify runs from any directory with relative paths, fails gracefully on absolute path missing arguments

- [ ] 6.3 Add progress output to CLI: stream stdout updates during processing ([N/M] Processing filename...). Verify visible progress bar or text updates when processing multiple files

## 7. Error Handling & Recovery

- [ ] 7.1 Implement TranscribeError and SummaryError exceptions in usecases/*.py. Verify catching exception from async def raises proper error type, not bare Exception

- [ ] 7.2 Implement retry logic with exponential backoff (2^attempt delay) for transient errors (rate limit). Verify first attempt fails ? wait 1s ? second attempt ? wait 2s ? third attempt ? final fail after 4s

- [ ] 7.3 Add error logging to SQLite repository: save_error(filepath, "RATE_LIMIT", message). Verify failed video has row in errors table with retry_count=3

## 8. API Integration

- [ ] 8.1 Implement OpenAI Whisper transcription client in usecases/transcribe.py:
  - Function _transcribe_api(video_path_or_url, api_key) 
  - Handle both local file path and URL inputs
  - Return transcript text (full transcription, not segmented)
  Verify with mock API key and test audio file ? returns full text string

- [ ] 8.2 Implement OpenAI LLM summarization client in usecases/summarize.py:
  - Function _summarize_api(transcript_text, api_key) 
  - Use system prompt for lecture summary generation
  - Return markdown-formatted summary with sections (Introduction, Key Points, Conclusion)
  Verify with mock transcript ? returns formatted markdown summary

- [ ] 8.3 Add API key validation: fail fast with clear error if no key provided. Verify running without VIDEO_API_KEY env var or --api-key ? exits code 1 with "API key required" message

## 9. Output Generation

- [ ] 9.1 Implement markdown output generator in usecases/processor.py:
  - Format each video summary as markdown document (title, date, sections)
  - Combine multiple summaries into single file at output_md path
  - Use Table of Contents for navigation
  Verify output file opens in text editor ? contains valid markdown with all summaries

## 10. Dry-Run Mode Implementation

- [ ] 10.1 Implement dry-run logic in processor.py: scan folder, list files with metadata (size, duration from ffmpeg if available), estimate total time (e.g., 300MB @ 0.5MB/s = 10min per file). Verify --dry-run flag lists files and exits without making API calls

## 11. Integration Testing

- [ ] 11.1 Create test folder with 2-3 small video files (<50MB each) for testing. Run: python cli/main.py transcribe --folder ./test_videos --output ./test_output.md --api-key test ? verify completes successfully, output file has correct format

- [ ] 11.2 Test error handling: provide invalid API key ? verify fails with appropriate error message and exits code 1

- [ ] 11.3 Test dry-run mode: run with --dry-run ? verify lists files without making actual API calls (check OpenAI request log or network monitoring)

## 12. Documentation & Usage

- [ ] 12.1 Add README.md at root project with usage examples:
  `ash
  # Installation
  uv sync
  
  # Basic usage
  VIDEO_API_KEY=your-key python cli/main.py transcribe --folder ./videos --output ./summaries.md
  
  # Dry run (list files only)
  python cli/main.py transcribe --folder ./videos --output ./summaries.md --dry-run
  
  # Higher parallelism
  python cli/main.py transcribe --folder ./videos --output ./summaries.md --parallel 5
  `

- [ ] 12.2 Add requirements.txt or document all dependencies in pyproject.toml with version constraints for reproducibility