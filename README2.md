# README2: Backend Function and Feature Overview

## 1) What This Codebase Does (Backend)
This backend is a research assistant platform that manages **projects**, **multi-session research workflows**, and **LLM-assisted outputs** (chat, research summaries, reports, file analysis).

At a high level, it provides:
- A persistent project/session model with SQLite storage.
- Agent chat with tool support and session continuity.
- Context-limit enforcement with automatic handoff to new sessions.
- Notepad persistence and system prompt management.
- File ingestion (PDF/CSV/Excel), formatting, and cleaning.
- Literature + web research pipeline integration.
- Artifact generation, formatting, and export (DOCX/PDF).

## 2) Main Runtime Flow
1. Create a **Project** (topic, research type, language, domain, tools).
2. Backend auto-generates and stores a **System Prompt** for that project.
3. Create/use a **Session** inside the project.
4. Send messages to the agent (`/api/sessions/{id}/agent-chat`).
5. Backend stores messages, updates context usage, and extracts references.
6. If session limit is reached, backend creates a **handoff summary** and a new session automatically.
7. Optional: upload files, run research endpoints, generate/format/export artifacts.

## 3) Backend Architecture (Current)
`src/api/app.py` is now app wiring only and mounts modular routers:
- `workspace_router.py`: projects, sessions, chat, notes, prompt editing, references, handoff.
- `file_router.py`: uploads, file processing, formatting, dataset cleaning.
- `research_router.py`: research pipeline, literature review flow, report generation.
- `artifact_router.py`: list/read artifacts, format artifacts, export artifacts.
- `format_utils.py`: shared formatting/export helpers.

Core services/components used by routers:
- `src/database/models.py`: SQLite schema + data-access methods.
- `src/adk_app/openai_agent.py`: OpenAI function-calling agent runtime.
- `src/adk_app/session_service.py`: persisted agent conversation state.
- `src/pipeline.py` + `src/research/*`: research orchestration logic.

## 4) Data and Persistence Model
Main DB: `data/app.db` (configurable via `DATABASE_PATH`).

Primary entities:
- `projects`: research container and metadata.
- `system_prompts`: generated and edited prompts per project.
- `sessions`: per-project work units with context limits and handoff metadata.
- `messages`: chat history and metadata.
- `note_docs`: autosaved markdown notes per session.
- `session_references`: extracted/pinned citations.
- `session_handoffs`: carryover summaries when limits are reached.
- `uploaded_files`: file ingestion records and extracted content.
- `artifacts`: generated reports, formatted outputs, and cleaning outputs.

Compatibility behavior:
- Legacy sessions without project linkage are auto-migrated to `legacy-import-project`.

## 5) Key Backend Features

### A) Project + Session Orchestration
- Project-scoped sessions.
- Auto session sequencing.
- Context usage tracking (`message_count` mode in v1).

### B) System Prompt Lifecycle
- Generated prompt at project creation.
- Editable prompt with validation.
- Reset to generated baseline.

### C) Agent Chat + Continuity
- Loads project/system prompt and carryover prompt on first session turn.
- Stores user/assistant messages in DB.
- URL reference extraction from assistant output.
- Adds reference records with optional pinning.

### D) Context Limit + Auto Handoff
- Checks session usage before/after assistant response.
- Creates structured handoff summary:
  - work done
  - state snapshot
  - open questions
  - important references
  - carryover prompt
- Creates next session automatically and seeds notes.

### E) File Processing
- Upload support: PDF, CSV, Excel.
- Extract/process file content.
- Optional object storage in DigitalOcean Spaces (fallback to local filesystem).
- Format extracted content through OpenAI formatter.

### F) Data Cleaning
- Instruction-driven CSV/Excel cleaning.
- Returns cleaned output, matrix file, visualizations, and preview rows.
- Persists result as an artifact.

### G) Research and Reporting
- Research pipeline endpoint.
- Literature-review-first workflow with explicit approval gate.
- Research-with-literature endpoint.
- Thesis-style report generation and artifact storage.

### H) Artifact Management
- List/retrieve artifacts.
- Re-format artifact content via OpenAI.
- Export artifacts to DOCX/PDF.

## 6) API Surface by Capability (Summary)

### Workspace/Projects/Sessions
- `/api/projects` (create/list/update/get)
- `/api/projects/{id}/sessions` (list/create)
- `/api/projects/{id}/system-prompt` (get/save/reset)
- `/api/sessions` (create/list/get/delete)
- `/api/sessions/{id}/workspace`
- `/api/sessions/{id}/note`
- `/api/sessions/{id}/agent-chat`
- `/api/sessions/{id}/handoff`
- `/api/sessions/{id}/references`, `/api/references/{id}`

### Files
- `/api/sessions/{id}/upload`
- `/api/sessions/{id}/files`
- `/api/sessions/{id}/files/{file_id}/format`
- `/api/sessions/{id}/files/{file_id}/clean`

### Research
- `/api/sessions/{id}/research`
- `/api/sessions/{id}/literature-review`
- `/api/sessions/{id}/literature-review/approve`
- `/api/sessions/{id}/research-with-literature`
- `/api/sessions/{id}/report`

### Artifacts
- `/api/sessions/{id}/artifacts`
- `/api/artifacts/{id}`
- `/api/artifacts/{id}/format`
- `/api/artifacts/{id}/export`

### Health
- `/health`

## 7) External Dependencies and Integrations
- OpenAI API (`OPENAI_API_KEY`) for agent and formatting operations.
- Tavily/OpenAlex/Semantic Scholar/UFE repository logic via research modules.
- DigitalOcean Spaces (optional) for storing uploaded/generated files.
- SQLite for persistence.

## 8) Operational Notes
- Run backend with `python3 run_api.py`.
- Frontend expects backend at `http://localhost:8000` (Vite proxy `/api`).
- If backend is down, frontend project/session calls will fail with `ECONNREFUSED`.
- Current permission model is basic header-based ownership (`x-user-id`, default `web-user`).

## 9) Current v1 Tradeoffs
- Context limit uses message count (not exact token accounting).
- Reference extraction from assistant text currently URL-pattern based.
- Auth/RBAC is minimal and intended for future hardening.

---
This file intentionally focuses on **backend functions and capabilities**, not interface layout or design.
