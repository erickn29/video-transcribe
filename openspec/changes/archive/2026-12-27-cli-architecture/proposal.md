# Proposal: CLI entry point with shared UseCases layer

## Why

Сейчас проект имеет full-stack веб-каркас (FastAPI + Nuxt), но требуется **легковесный CLI** для транскрибации и суммаризации лекций. Веб-сервис в перспективе — рост, но сейчас фокус на простоту: минимальные зависимости, SQLite, консольное управление.

Нужно:
- Создать точка входа через CLI (`click`/`typer`)
- Вынести бизнес-логику в shared `UseCases` layer (независим от реализации)
- Сохранить возможность миграции на веб-API без переписывания логики

## What Changes

### Добавляем:
- `usecases/` слой с чистой бизнес-логикой (transcribe, summarize, process batch)
- CLI entry point через `click` (или `typer`) с args: `folder_path`, `output_md_path`
- Async processing для background транскрибации (asyncio)
- SQLite repository для метаданных (прогресс, ошибки, результаты)

### Изменяем:
- **BREAKING**: Удаляем/нейтрализуем FastAPI dependencies (не используем сейчас)
- Переходим на `sqlite3` driver вместо SQLAlchemy + PostgreSQL
- Убираем Redis/ARQ зависимости

## Capabilities

### New Capabilities
Вводит новый capability: `cli-entry-point`.
Охватывает:
- Консольную точку входа (`video-transcribe --folder ./videos --output summary.md`)
- Shared UseCases (business logic, не зависит от CLI/WEB)
- SQLite persistence для метаданных

```
specs/cli-entry-point/spec.md
```

## Impact

**Архитектура:**
```
┌─────────────────────────────────────────────────────┐
│                    CLI Layer                         │
│   video-transcribe [args]                            │
└─────────────────────────────────────────────────────┘
                 ↙              ↘
      ┌──────────────────┬──────────────────┐
      │  TranscribeUseCase │ SummarizeUseCase │
      │  (shared logic)   │  (shared logic)  │
      └──────────────────┴──────────────────┘
                 ↙              ↘
      ┌──────────────────────────────────────┐
      │    SQLite Repository (metadata)      │
      └──────────────────────────────────────┘
```

**Зависимости:**
- `click` или `typer` для CLI
- `sqlite3` (built-in Python)
- `aiofiles`, `aiopath` для async I/O
- `openai` / `whisper-openai` для API (или локальные модели через `transformers`)

**Рост на веб:**
Позже UseCases можно обернуть в FastAPI endpoints без переписывания логики.