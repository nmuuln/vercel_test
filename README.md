# UFE Research Writer

A research assistant for finance topics that can:
- run academic literature review (UFE Repository + OpenAlex + Semantic Scholar + national Library)
- run web research (Tavily + page extraction)
- draft a structured report with citations
- export `.docx`/`.pdf`
- clean uploaded CSV/Excel files and generate visualizations
- chat through an agent-style workflow (Mongolian or English)

This README is written as a **from-scratch catch-up guide** for this codebase.

---

## 1) What This Project Is (Current Reality)

Current implementation is centered on:
- **OpenAI Chat Completions API** (not Gemini at runtime)
- **FastAPI backend** in `src/api/app.py`
- **Custom function-calling agent** in `src/adk_app/openai_agent.py`
- **SQLite persistence** for sessions/artifacts/files/messages
- **Svelte frontend** under `frontend/`

Important:
- Some older docs/comments still mention Gemini/ADK migration history.
- Actual live code paths in `src/` are OpenAI-based.

---

## 2) High-Level Architecture

### Main flows

1. **Literature review flow (academic-first)**
- Topic -> translate for search (English + Mongolian for UFE)
- Query sources:
  - UFE repository (if credentials present)
  - OpenAlex
  - Semantic Scholar
- Deduplicate by DOI/URL
- Synthesize themes/gaps using OpenAI

2. **Web research flow**
- Plan search queries (OpenAI)
- Tavily search -> URL list
- Fetch/clean article text (HTML/PDF)
- Extract structured notes (claims/data/quotes)
- Build research brief from notes

3. **Report writing flow**
- Combine domain guard + tone + structure prompts
- Draft full report in requested language
- Keep numbered citations tied to references list

4. **Export flow**
- Convert markdown/text to `.docx` (and optional `.pdf` for artifact export endpoint)
- Optionally upload file to GCS / DigitalOcean Spaces

5. **Agent chat flow**
- Session-scoped conversation
- Tool calls for literature/research/draft/export/data-cleaning/methodology advice
- Session language enforcement (`mn` or `en`)

---

## 3) Repository Map (What Lives Where)

### Runtime entrypoints
- `run_api.py`: run FastAPI API server (`src.api.app`)
- `run_adk.py`: local terminal chat loop with custom agent + sqlite session store
- `run_adk_web.py`: lightweight chat API (`/chat`, `/sessions`) for the custom agent
- `run_fullstack.py`: serve FastAPI + built Svelte frontend assets
- `run.py`: one-shot pipeline run (topic from `.env`)

### Core backend
- `src/api/app.py`: primary backend API used by frontend
- `src/database/models.py`: SQLite schema + CRUD
- `src/adk_app/agent.py`: builds agent instruction + tool registry
- `src/adk_app/openai_agent.py`: custom function-calling loop
- `src/adk_app/tools.py`: tool implementations callable by the agent
- `src/adk_app/session_service.py`: sqlite session/message store for agent loop

### Research stack
- `src/research/literature_review.py`: academic review orchestration
- `src/research/scholar_search.py`: OpenAlex + Semantic Scholar + optional UFE integration
- `src/research/ufe_repository.py`: UFE DSpace client
- `src/research/orchestrator.py`: web research orchestration
- `src/research/tavily_search.py`: Tavily wrapper
- `src/research/fetch.py`: URL fetch + text extraction (HTML/PDF)
- `src/research/notes.py`: structured note extraction
- `src/research/methodology_advisor.py`: statistical method recommendation tool

### LLM and formatting
- `src/llm/writer_agent.py`: report drafting
- `src/tools/output_formatter.py`: `.docx` export + upload helpers
- `src/tools/data_cleaner.py`: LLM-driven dataframe cleaning + charts
- `src/tools/file_processor.py`: PDF/CSV/Excel text extraction

### Prompts
- `src/prompts/domain_guard.txt`
- `src/prompts/writer_tone.txt`
- `src/prompts/writer_structure.txt`
- `src/prompts/terminology.txt`

### Frontend
- `frontend/src/routes/+page.svelte`: session list
- `frontend/src/routes/new/+page.svelte`: create session
- `frontend/src/routes/sessions/[id]/+page.svelte`: chat/workspace UI

---

## 4) Setup From Scratch

## Requirements
- Python `3.10+`
- Node.js `18+` (for frontend)
- Optional: Docker

## Install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

```bash
cp .env.example .env
```

Then set at minimum:
- `OPENAI_API_KEY`
- `OPENAI_MODEL` (default `gpt-4o-mini`)
- `OPENAI_PRO_MODEL` (optional override, default `gpt-4o`)
- `TAVILY_API_KEY` (recommended for web research)

For academic review quality:
- `OPENALEX_EMAIL` (recommended)
- `SEMANTIC_SCHOLAR_API_KEY` (optional but useful)
- `UFE_REPOSITORY_EMAIL`, `UFE_REPOSITORY_PASSWORD` (for UFE source)

Optional storage:
- `SPACES_ACCESS_KEY`, `SPACES_SECRET_KEY`, `SPACES_REGION`, `SPACES_BUCKET`
- or GCS env vars used by `OutputFormatterTool`

Security note:
- Never commit real credentials in `.env` / `.env.example`.
- If credentials were ever committed, rotate them.

---

## 5) How To Run

## A) Main backend API (recommended)

```bash
source .venv/bin/activate
python run_api.py
```

- Base URL: `http://localhost:8000`
- Swagger docs: `http://localhost:8000/docs`
- Health: `GET /health`

## B) Agent CLI chat

```bash
source .venv/bin/activate
python run_adk.py
```

## C) Lightweight agent web API

```bash
source .venv/bin/activate
python run_adk_web.py
```

Endpoints:
- `POST /sessions`
- `POST /chat`
- `GET /sessions/{session_id}`
- `GET /healthz`

## D) Fullstack (FastAPI + built frontend)

Frontend build first:

```bash
cd frontend
npm install
npm run build
cd ..
python run_fullstack.py
```

If frontend is not built, root route returns API info only.

## E) Frontend dev mode (separate backend)

Terminal 1:
```bash
source .venv/bin/activate
python run_api.py
```

Terminal 2:
```bash
cd frontend
npm install
npm run dev
```

---

## 6) API Endpoint Map (`src/api/app.py`)

### Sessions
- `POST /api/sessions`
- `GET /api/sessions`
- `GET /api/sessions/{session_id}`
- `DELETE /api/sessions/{session_id}`

### Files
- `POST /api/sessions/{session_id}/upload`
- `GET /api/sessions/{session_id}/files`
- `POST /api/sessions/{session_id}/files/{file_id}/format`
- `POST /api/sessions/{session_id}/files/{file_id}/clean`

### Research / report
- `POST /api/sessions/{session_id}/research`
- `POST /api/sessions/{session_id}/literature-review`
- `POST /api/sessions/{session_id}/literature-review/approve`
- `POST /api/sessions/{session_id}/research-with-literature`
- `POST /api/sessions/{session_id}/report`

### Artifacts
- `GET /api/sessions/{session_id}/artifacts`
- `GET /api/artifacts/{artifact_id}`
- `POST /api/artifacts/{artifact_id}/format`
- `POST /api/artifacts/{artifact_id}/export`

### Messages / agent
- `POST /api/sessions/{session_id}/messages`
- `GET /api/sessions/{session_id}/messages`
- `POST /api/sessions/{session_id}/agent-chat`
- `POST /api/sessions/{session_id}/chat` (simple fallback endpoint)

### Health
- `GET /health`

---

## 7) Data Model (SQLite)

Database file (default): `data/app.db`

Tables:
- `sessions`
- `artifacts`
- `uploaded_files`
- `messages`

Separate agent session DB:
- `data/agent_sessions.db` (used by `SessionService`)

---

## 8) Prompts and Language Behavior

Prompt files are cached via `src/adk_app/prompts.py`.

Language behavior:
- Session language is `mn` or `en`
- Agent instruction strongly enforces response language consistency
- `terminology.txt` is injected for Mongolian terminology consistency

---

## 9) Test / Debug Scripts You Already Have

### Literature/UFE-focused
- `python test_literature_review_ufe.py`
- `python test_literature_mongolian.py`
- `python test_ufe_integration.py`
- `python test_ufe_search.py`
- `python debug_literature_review.py`

### Other utility tests
- `python test_context_usage.py` (older token/context test script)
- `python test_rate_limiting.py` (may be stale vs current retry config naming)

Note:
- Some tests/scripts are legacy and may reference older config names or stacks.

---

## 10) Known Inconsistencies (Important When Catching Up)

1. **Historical naming drift**
- Some comments/docs still reference Gemini/ADK migration context.
- Active runtime code uses OpenAI client/tool-calling.

2. **Config file includes legacy keys**
- `.env.example` contains old/optional variables not required for every path.

3. **Multiple execution modes**
- `run_api.py` (main API)
- `run_adk.py` / `run_adk_web.py` (direct agent)
- `run.py` (one-shot pipeline)
- `run_fullstack.py` (serve built frontend + API)

When debugging, always verify which mode you are actually running.

---

## 11) Typical End-to-End Usage

1. Create session (`POST /api/sessions`).
2. Optionally upload files (`/upload`).
3. Run literature review (`/literature-review`).
4. Approve review (`/literature-review/approve`).
5. Run research with approved review (`/research-with-literature`).
6. Generate report (`/report`).
7. Format/export artifacts as needed.

Or use `/agent-chat` and let the tool-calling agent orchestrate steps conversationally.

---

## 12) Quick Troubleshooting

- `OPENAI_API_KEY is not configured`
  - Set key in `.env`, restart server.

- No UFE papers returned
  - Check UFE creds, confirm repository availability, run `test_ufe_integration.py`.

- Tavily errors / empty web results
  - Verify `TAVILY_API_KEY`; try simpler query.

- File processing errors
  - Confirm supported types: PDF, CSV, XLS, XLSX, TXT.

- Export upload URL missing
  - Cloud storage not configured; file still exists locally under `data/outputs` or `outputs`.

- Frontend blank while running fullstack
  - Build frontend first (`cd frontend && npm run build`).

---

## 13) If You Want To Re-learn Code Quickly

Read in this order:
1. `src/api/app.py` (what the app exposes)
2. `src/adk_app/tools.py` (what the agent can do)
3. `src/research/literature_review.py` and `src/research/orchestrator.py` (core logic)
4. `src/llm/writer_agent.py` (final drafting)
5. `src/database/models.py` (persistent state)
6. `frontend/src/routes/sessions/[id]/+page.svelte` (UI behavior)

That sequence gives you the fastest full mental model.

---

## 14) Minimal Local Bootstrap Commands

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# edit .env: set OPENAI_API_KEY (+ optional keys)
python run_api.py
```

Then open `http://localhost:8000/docs`.
