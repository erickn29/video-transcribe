# cli-entry-point

## Purpose

????????????? ?????????? ????? ????? ??? ????????????? ? ???????????? ???????????. CLI ????????? ????? ? ???????????? ?? ????, ???????????? ?? ????? shared UseCases layer, ? ??????? ?????????? ? markdown ????? ?? ?????????? ????. ???????????? ?????? pipeline: ????? ????????? ?????? ?????????????, ?????? ???????????? ??? ?????? ????.

## ADDED Requirements

### Requirement: CLI accepts folder path and output destination

The system SHALL accept a directory containing video files as input and produce markdown summary files at the specified output path.

#### Scenario: Successful batch processing
- **WHEN** user runs ideo-transcribe --folder ./videos --output ./summaries.md
- **THEN** system processes all .mp3/.mp4 files in ./videos and writes individual markdown summaries to ./summaries/ directory

#### Scenario: Output path does not exist
- **WHEN** output directory does not exist
- **THEN** system creates it automatically before writing summaries

### Requirement: CLI supports pipeline options for flexible processing

The system SHALL support optional flags to control which steps of the processing pipeline are executed.

#### Scenario: Full pipeline (default)
- **WHEN** user runs without --transcribe-only or --summarize-only
- **THEN** system executes both transcription AND summarization for all videos

#### Scenario: Transcription only
- **WHEN** user provides --transcribe-only flag
- **THEN** system extracts raw transcript text from each video and writes plain text files to output path (without markdown summarization)

#### Scenario: Summarization only
- **WHEN** user provides --summarize-only AND --input <text> OR reads from stdin/external source
- **THEN** system skips transcription step, uses provided text input, and generates summaries for each video record in database

### Requirement: CLI outputs progress information (enhanced)

The system SHALL display processing progress during batch operations.

#### Scenario: Real-time progress updates with pipeline status
- **WHEN** processing multiple videos
- **THEN** system prints to stdout: [N/M] PipelineStep=Transcribe/Summarize Processing lecture1.mp3... with percentage complete estimate

#### Scenario: Final summary output
- **WHEN** all videos processed successfully
- **THEN** system prints summary: Completed 10/10 videos. Output written to ./summaries.md

### Requirement: CLI supports dry-run mode

The system SHALL provide a --dry-run flag to simulate processing without making API calls.

#### Scenario: Dry-run validation with pipeline info
- **WHEN** user provides --dry-run flag
- **THEN** system scans folder, lists detected videos with metadata (size, duration), shows estimated processing time and pipeline steps (transcribe+summarize or transcribe-only), but makes zero API calls

### Requirement: CLI writes SQLite database for state persistence

The system SHALL maintain a SQLite database at {output_dir}/.video_transcriber.db for tracking progress and errors.

#### Scenario: Successful video processed
- **WHEN** video completes successfully
- **THEN** system writes record to ideos_processed table with columns: id, ilepath, ilename, status='COMPLETED', processed_at timestamp, summary_path, 	ranscript_path (if transcribe-only)

#### Scenario: Video processing failed after retries
- **WHEN** video fails permanently after all retries exhausted
- **THEN** system writes record to errors table with columns: id, ilepath, error_type, error_message, etry_count, ailed_at timestamp

#### Scenario: Database migration on startup
- **WHEN** CLI starts and database exists with old schema
- **THEN** system runs migrations to update table schemas (using SQLite migration pattern or Alembic)

## ADDED Requirements: Summarization Style Configuration

### Requirement: CLI supports summarization style options

The system SHALL support configurable summarization styles that affect the output markdown structure.

#### Scenario: Outline style (default)
- **WHEN** user runs without --style flag OR provides --style outline
- **THEN** system generates TOC (Table of Contents) + bullet point summary with key sections

#### Scenario: Sections style
- **WHEN** user provides --style sections
- **THEN** system generates full markdown document with Introduction, Key Points, Conclusion sections

#### Scenario: Brief style
- **WHEN** user provides --style brief
- **THEN** system generates 1-2 paragraph summary without TOC or detailed structure

#### Scenario: Detailed style
- **WHEN** user provides --style detailed
- **THEN** system generates full transcript with highlighted key quotes, examples, and speaker notes (if available)

### Requirement: SummarizationUseCase accepts style configuration

The system SHALL allow configuring summarization style at runtime through the UseCase interface.

#### Scenario: Default style in constructor
- **WHEN** SummarizeUseCase instantiated without style parameter
- **THEN** system uses default outline style for all summarization operations

#### Scenario: Style override per operation
- **WHEN** async def summarize() called with style parameter or config dict
- **THEN** system respects runtime style override and selects appropriate LLM prompt template

#### Scenario: Custom style templates (advanced)
- **WHEN** user provides --style custom --template <path>
- **THEN** system loads custom markdown template and uses it for summarization (for power users)

### Requirement: SummarizeUseCase method signature supports optional parameters

The system SHALL design UseCase methods to accept optional configuration parameters.

#### Scenario: Constructor with optional style
- sync def __init__(self, api_key: Optional[str] = None, default_style: str = "outline")
- **THEN** system stores default style in instance variable for batch operations

#### Scenario: Method-level override
- sync def summarize(self, text: str, style: Optional[str] = None) 
- **THEN** system uses method-level style if provided, otherwise falls back to default or first available style

---

## Migration from previous version

### Removed features:
None (these are additions to existing functionality)

### Added capabilities:
- Pipeline option flags (--transcribe-only, --summarize-only)
- Summarization style configuration (--style <outline|sections|brief|detailed>)
- Custom template support for advanced users
- Enhanced progress output showing current pipeline step

---

## Purpose (redundant but required by OpenSpec)

See ADDED Requirements section above for complete specification, including new pipeline options and style configuration features.