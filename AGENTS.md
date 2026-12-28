# Video Transcriber - Multi-Agent Workflow Guide

## Project Status ✅

### Completed Task: Local Models Configuration
- **Transcription**: Whisper-large-v3 via Transformers (local inference)
- **Summarization**: Qwen/qwen3.5-9b via LMStudio API (`http://localhost:1234/v1`)
- **Configuration**: Pydantic-settings with `.env` file

**See `FINAL_STATUS_SUMMARY.md` for final status and quick start instructions.**



## Agents and Skills

### Subagents

| Task Type | Subagents | Notes |
|---|---|---|
| Backend-only | `backend` + `tester` | For backend implementation/testing |
| Frontend-only | `frontend` + `tester` | For UI implementation/testing |
| Full-stack | `backend` + `frontend` + `tester` | Complete feature implementation |
| E2E tests | `frontend-tester` | Playwright tests for frontend |

### Reviewer

- The `review` agent runs **by default (mandatory)** for every implemented non-trivial task
- Works in a separate session and does not modify code
- Focus: correctness, regressions, security, authorization, validation, data leaks
- Verdict — exactly one of: `APPROVED` or `CHANGES_REQUIRED`

### Skills Per Task

**Backend skills:**
- `python-backend-fastapi-create-model` — SQLAlchemy ORM model creation
- `python-backend-fastapi-create-dto` — Pydantic DTO/Output schemas
- `python-backend-fastapi-create-repository` — Repository layer with filtering/pagination
- `python-backend-fastapi-create-usecase` — Use case business logic
- `python-backend-fastapi-create-router` — FastAPI endpoint registration

**Frontend skills:**
- `typescript-frontend-nuxt-create-view` — Vue/Nuxt page or component creation
- `typescript-frontend-nuxt-create-pinia-store` — Pinia store for state management
- `typescript-frontend-nuxt-api-integration` — SSR frontend API integration with backend

**Testing skills:**
- `python-backend-fastapi-write-test` — Pytest tests for backend (TDD RED phase)
- `typescript-frontend-playwright-write-test` — Playwright e2e tests for Nuxt frontend

**General reference skills:**
- `python-code-style` — Code style, naming, documentation standards
- `python-type-safety` — Type hints, generics, protocols
- `python-configuration` — Environment variables with pydantic-settings
- `python-error-handling` — Exception hierarchies, input validation
- `python-anti-patterns` — Common bad practices to avoid
- `python-testing` — Pytest strategies, fixtures, parametrization

### Workflow

1. **Plan**: Define goal, scope, constraints, acceptance criteria in `.opencode/tasks/plans/<date>-<name>.md`
2. **Implementation**: Main Agent orchestrates subagents per task type
3. **Review**: `review` agent validates changes (automatic, no user approval needed)
4. **Final Verification**: Tests / lint / typecheck / build, then move to `.opencode/tasks/done/`

### Important Rules

- Follow existing architecture and conventions. Do not introduce new patterns without justification.
- Do not modify unrelated code.
- Prefer the simplest solution that satisfies the requirements.
- Preserve backward compatibility unless the task requires otherwise.
- **Security first**: Never sacrifice security for convenience. For auth/authz, DB, secrets, external integration, user input — think through security explicitly.

### Token Economy (Context Management)

- Do not stretch a single session over hundreds of steps. Split large work into subtasks/new sessions.
- Large outputs (logs, full HTML/CSS) should be redirected to files, not printed to context.
- Read selectively using `offset`/`limit`; do not dump entire files unless needed.
- Visual/browser/dev-server checks — only if explicitly specified in the task.

## Documentation Files

- `.opencode/docs/project-spec/main.md` — Engineering reference (architecture, stack, repository structure)
- `.opencode/docs/product-spec/main.md` — Product spec (domain details, entities, fields, UI)
- `.opencode/agents/*.md` — Subagent instructions per area
- `CONFIG_STATUS.md` — Current configuration status for local models
- `CONFIGURATION.md` — Quick start guide for local models setup
