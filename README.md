# AI Research Agent — React + FastAPI

A complete local research workspace built with **React, Vite, Tailwind CSS and FastAPI**, reusing the original Python research engine. Streamlit remains available as a fallback; React is the primary frontend.

## Research intelligence workspace

The interface uses obsidian and graphite surfaces, champagne-gold controls, ivory text and blue evidence accents. Dark is the default; existing appearance preferences are preserved. Compact navigation, a focused research brief, report outline, evidence sidebar, searchable history and settings share the same design system. The mobile drawer supports keyboard focus and Escape; report tabs and source links support keyboard navigation and reduced motion. PDF drafts, saved reports and all exports remain connected to the existing backend.

Follow-up answers now quote complete statements from the retrieved source associated with each citation. Forecast qualifiers and numerical values must be preserved. Unknown IDs, uncited claims and unsupported wording receive at most one repair attempt, then fail without saving an invalid answer. Explicit insufficient-evidence answers remain supported. The evidence shown in chat is exactly the bounded evidence supplied to the model. This conservative quotation mode sacrifices free-form paraphrasing; it does not independently verify source accuracy or answer relevance. See [final polish and audit results](docs/final-polish.md).

Start both servers with the Python environment where dependencies are installed. On Linux or Codespaces:

```bash
.venv/bin/python run.py
```

An earlier Windows checkout used `.venv-local` because a `.venv` package was locked. For that setup:

```powershell
.\.venv-local\Scripts\python.exe run.py
```

Alternatively run `./start.ps1`, which chooses `.venv-local` if present, then `.venv`. Open http://localhost:5173. Ctrl+C stops both servers launched by this command. The launcher checks occupied ports and dependencies without stopping unrelated processes. Do not delete your `.env` or `data/research.db`.

See [the mini-project guide](docs/PROJECT_GUIDE.md) for architecture, a five-minute demonstration, viva explanations, and limitations.

The official **Mini Project - Agentic AI.pdf** remains the project specification. The application demonstrates planning, external tool use, web retrieval, multi-source analysis, synthesis, references, PDF retrieval and context-aware follow-up questions.

## Prerequisites

- Python **3.11 or newer** (tested with 3.12).
- Node.js **22.12 or newer** and npm (tested with Node 24).
- Live mode: a Tavily API key and Ollama with a downloaded model, or a configured OpenAI-compatible API.
- Offline demo: no keys or model required after installing dependencies.

## Run locally — Windows PowerShell

Extract the project and open a terminal inside **ai-research-agent**.

Terminal 1 — backend:

```powershell
py -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Only copy `.env.example` if you do not already have a `.env` with your credentials. Run backend commands from the project root. Use a **single Uvicorn worker**.

Terminal 2 — frontend:

```powershell
cd frontend
npm ci
npm run dev
```

Open **http://localhost:5173**. Backend API docs: **http://127.0.0.1:8000/docs**. Health: **http://127.0.0.1:8000/api/health**.

Vite proxies `/api` requests to the backend on port 8000. Keep both terminals running. For Python development you can add `--reload`; editing backend code during active research can interrupt that job.

## macOS / Linux

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
[ -f .env ] || cp .env.example .env
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

In another terminal:

```bash
cd frontend
npm ci
npm run dev
```

## Offline demonstration

1. The workspace starts in **Demo** mode. Enter a research topic and select Quick, Deep or Very Deep.
2. Optionally upload text PDFs, or ask questions immediately after uploading them.
3. Click **Start Research**. The backend runs the original agent using deterministic demo adapters. The activity tab contains actual executed events.
4. Inspect the report, references, evidence and source analyses. Ask a follow-up question.
5. Save the report to Saved Reports, revisit it in Research History, or export Markdown / JSON.
6. **PDF** opens the browser print dialog; choose **Save as PDF**. The print view contains the report and its references.

Demo web search uses fixed synthetic fixtures. Reports include their retrieved findings and any selected uploaded PDF excerpts; they are explicitly labeled as offline demonstrations, not live topic research. Demo chat displays retrieved excerpts without generating an LLM answer. Uploaded PDFs are parsed and indexed even in demo mode. Live mode is required for actual topic research and generated answers.

## Enable live Tavily research

Get a Tavily key from https://tavily.com and install Ollama from https://ollama.com. Download a model:

```bash
ollama pull llama3.2
```

Keep Ollama running (start `ollama serve` if necessary). Edit the root `.env`:

```dotenv
TAVILY_API_KEY=your_tavily_key
LLM_PROVIDER=ollama
LLM_MODEL=llama3.2
OLLAMA_BASE_URL=http://localhost:11434
```

Restart the backend and choose **Live** in a new research workspace. A stronger installed model may improve report quality and instruction following. Local inference speed and memory use depend on your hardware. Ollama defaults to a 16K context window, configurable for the installed model.

Alternative hosted model:

```dotenv
TAVILY_API_KEY=your_tavily_key
LLM_PROVIDER=openai_compatible
LLM_MODEL=your_provider_model_id
LLM_BASE_URL=https://your-provider.example/v1
LLM_API_KEY=your_provider_key
```

The hosted adapter uses `/chat/completions`; a base URL already ending in that endpoint is accepted. Confirm that the model supports system/user messages and your configured output-token parameter. Set `LLM_SEND_TEMPERATURE=false` if it does not support temperature. No credentials are hardcoded or returned to the frontend. Settings shows provider/model names and whether keys are present; this does not verify service availability.

## Environment variables

| Variable | Purpose | Default / requirement |
|---|---|---|
| `TAVILY_API_KEY` | Existing external search key | Required for live web research; unnecessary for PDF-only chat |
| `LLM_PROVIDER` | Existing model adapter | `ollama` or `openai_compatible` |
| `LLM_MODEL` | Existing model ID | `llama3.2` |
| `OLLAMA_BASE_URL` | Existing local server | `http://localhost:11434` |
| `LLM_BASE_URL` | Existing compatible API base | Required for hosted backend; usually ends in `/v1` |
| `LLM_API_KEY` | Existing hosted model key | Required for hosted backend |
| `LLM_CONTEXT_TOKENS` | Selected model's documented total context window | Ollama: `16384`; compatible API: conservative `8192` fallback |
| `LLM_OUTPUT_TOKENS` | Reserved generation budget, sent to the provider | `2048`; must leave at least 2048 input bytes plus 512 framing tokens |
| `LLM_OUTPUT_TOKEN_PARAMETER` | Hosted output limit parameter | `max_tokens` or `max_completion_tokens` |
| `LLM_SEND_TEMPERATURE` | Include temperature 0.2 in requests | `true`; use `false` for unsupported models |
| `LLM_MAX_CALLS` | Maximum logical model calls per research run/follow-up | `64` (range 4–128); HTTP attempts are at most twice this |
| `RESEARCH_TIMEOUT_SECONDS` | Research/follow-up time budget | `900` (range 30–3600) |
| `CORS_ORIGINS` | Allowed development browser origins | `http://localhost:5173,http://127.0.0.1:5173` |
| `DATABASE_PATH` | Local SQLite persistence | `<project>/data/research.db` when unset |
| `VITE_API_BASE_URL` | Optional frontend API origin | Empty: use Vite `/api` proxy. Set in `frontend/.env.local` for a separate host |

Never put provider keys into `VITE_*` settings, which are public browser configuration. `.env`, runtime databases, node_modules and build outputs are excluded from the deliverable.

## Research budgets and source preferences

| Depth | Maximum planned queries | Maximum unique web sources | Tavily mode |
|---|---:|---:|---|
| Quick | 1 | 3 | basic |
| Deep | 3 | 6 | basic |
| Very Deep (API: `comprehensive`) | 5 | 8 | advanced |

These are limits, not promised result counts. Research needs at least two distinct web sources. The LLM may produce fewer queries and search may return fewer usable sources. Advanced search may use more provider credits. Optional domain preferences restrict live results through Tavily's `include_domains`; enter up to five domains such as `nature.com, arxiv.org`.

Both Deep and Very Deep use the same bounded-context pipeline. Excerpts are ranked with TF-IDF, preferring distinct relevant sources; when no terms match, retrieval uses a bounded fallback rather than claiming semantic relevance. All collected web sources are analyzed in batches that fit the input envelope. Validated intermediate notes are capped at 1024 UTF-8 bytes each. Synthesis retains all web analyses, compacting them if necessary, and includes up to six ranked PDF excerpts within a separate 1800-byte maximum. The complete source registry remains available in the evidence library and references.

Without a provider tokenizer, the engine conservatively accounts for UTF-8 bytes as input tokens and reserves output plus 512 tokens for framing. These are input accounting limits, not measured tokenizer counts. Configure the actual model limits; default hosted settings do not assert that your provider supports an 8K window. A provider size rejection reduces the evidence envelope at most twice per run, preserving a 2048-byte minimum for instructions and evidence, rebuilding prompts and splitting batches while retaining source coverage. If no smaller viable prompt exists, it fails without resending the same input. Activity explicitly records reductions; Very Deep is not changed to Deep. Citation/section repairs allow one attempt per batch/report, with previous output capped at 512 bytes. Auth and parameter failures fail quickly; short rate limits, selected server errors and network timeouts allow one HTTP retry, without multiplying retries in the agent. Persistent context rejection returns an actionable error and no report or export.

## Architecture and final structure

```text
ai-research-agent/
  frontend/
    src/
      components/   Chat, Documents, Markdown, Progress, Sources, Primitives
      pages/        NewResearch, ResearchPage, HistoryPage, SettingsPage
      layouts/      WorkspaceLayout
      hooks/        useResearch, useHistory
      services/     fetch API client, exports
      types/        JSDoc API contracts
      lib/          formatting helpers
      App.jsx, main.jsx, styles.css
    e2e/workspace.spec.js
    public/favicon.svg
    package.json, package-lock.json, vite.config.js, playwright.config.js
  backend/
    api/routes.py
    agents/factory.py
    tools/providers.py
    rag/documents.py
    services/store.py, research.py
    models/schemas.py
    main.py
  research_agent/
    core.py          original shared agent, parser, retrieval and synthesis
    tools.py         original Tavily / LLM / demo adapters
  tests/
    test_agent.py    original ten tests, retained unchanged
    test_api.py      new API and migration regression tests
  docs/
    MIGRATION.md, DESIGN.md, CHECKLIST.md, TESTING.md, CHANGELOG.md
  app.py            original Streamlit fallback, retained unchanged
  .env.example
  requirements.txt, requirements-tested.txt
  README.md
```

The backend folders are thin integration layers. Shared research logic remains in `research_agent/` so the two UIs do not diverge. SQLite stores the report, evidence, extracted PDF pages, real events, conversation and saved status. Each session has its own mode and evidence. PDF changes are limited to draft sessions; after starting research, use New Research for a different evidence set. Conversation resets when the draft corpus changes or research starts.

Blocking work runs in a bounded executor (two concurrent research jobs; six accepted jobs including running jobs). React polls persisted status/events every 900 ms while research runs. No percentage or completion time is fabricated. Interrupted jobs are marked failed when the backend restarts. History and saved reports survive browser and backend restarts.

## REST API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Backend health |
| GET | `/api/config` | Non-secret configuration status |
| POST | `/api/sessions` | Create an isolated demo/live session |
| POST | `/api/upload` | Multipart PDF and `session_id` |
| POST | `/api/research` | Start background research; returns 202 |
| GET | `/api/research` | History; `?saved=true` for bookmarks |
| GET | `/api/research/{id}` | Status, real events, plan, result and chat |
| GET | `/api/research/{id}/sources` | Source registry / PDF evidence |
| GET | `/api/research/{id}/report` | Markdown; `?format=json` for full session export |
| PATCH | `/api/research/{id}` | Set `saved` boolean |
| POST | `/api/chat` | Grounded follow-up in one session |

Create a session with `{"mode":"demo"}`, then submit research with `{"session_id":"returned-id","topic":"Your question","depth":"deep","domains":[]}`. Poll the GET endpoint until `completed` or `failed`. Chat body: `{"session_id":"returned-id","question":"What are the limitations?"}`. Unknown sessions return 404; invalid payloads return 422; domain/workflow errors return 400; requesting an unfinished report returns 409. A failed asynchronous job reports `status: failed` and a readable `error`.

## Verification

From project root (Windows):

```powershell
.\.venv\Scripts\python -m pytest -q
```

Frontend production build:

```bash
cd frontend
npm run build
```

Browser tests start isolated servers on ports 8001/5174, so your normal workspace can stay running. In the frontend directory:

```powershell
$env:PYTHON = (Resolve-Path ..\.venv\Scripts\python.exe).Path
# If you use .venv-local, resolve that executable instead.
npx playwright install chromium
npm run test:e2e
```

macOS/Linux equivalent:

```bash
PYTHON="$(pwd)/../.venv/bin/python" npm run test:e2e
```

Install Chromium using `npx playwright install chromium` first, or set `CHROMIUM_EXECUTABLE_PATH` to an existing Chrome executable. On Linux, system packages may be needed (`npx playwright install --with-deps chromium`). Browser tests use a fresh `data/e2e-research-<process>.db` database. Reports/screenshots appear in `frontend/test-results`. `requirements-tested.txt` records the tested Python environment and `package-lock.json` locks npm dependencies.

Latest verification is in [docs/final-polish.md](docs/final-polish.md): **177 Python tests pass** under both the default and hosted context budgets, **7 frontend unit tests** and **14 Chromium browser tests pass**, and the production build passes. Run `npm test` in `frontend` for API-client tests. The previous regression record is [docs/local-regressions.md](docs/local-regressions.md); the Windows/live record in [docs/TESTING.md](docs/TESTING.md) is historical. No paid calls or live-provider verification were performed for final polish. Deterministic tests do not establish live-provider reliability.

## Streamlit fallback

From root:

```powershell
.\.venv\Scripts\python -m streamlit run app.py
```

It keeps its original session behavior and uses the same shared engine. The React UI's persistent history, bookmarks and depth controls are new full-stack features.

## Remaining limitations

- Local single-user application; no authentication or tenant isolation. Bind to localhost. Public deployment needs authentication and a production job system.
- Use one backend worker. The in-process executor does not support distributed scheduling, cancellation or resume. Retries, input reductions, calls and deadlines are bounded. Aborting a browser request does not cancel backend work; check History for research status.
- PDFs must contain text: maximum 5 documents/session, 10 MB and 100 pages/document. OCR is not included. Original PDF binaries are not saved; extracted text is persisted.
- TF-IDF is lexical retrieval. The existing 16,000-character limit per page/source and bounded context windows remain. It can miss synonyms or information late in long pages.
- Citation IDs, citation-link URLs and the six required report sections are validated before completion. Document bibliography labels are quoted as source data rather than allocated as application IDs. Registry metadata is escaped in references. These checks do not prove factual entailment or complete claim coverage; verify important claims against original sources.
- Ollama/hosted generation and Tavily require available services and appropriate quotas. Model attempts time out within 180 seconds and search within 45 seconds, constrained by the remaining research time. The default per-operation budget is 15 minutes. Browser status/start requests time out after 15 seconds, uploads after 60 seconds and follow-ups after 16 minutes; raising the backend deadline does not raise the browser follow-up timeout.
- PDF export uses the browser print dialog; it is not a server-generated PDF download.
- Demo content is explicitly synthetic. Live mode never silently falls back to fixtures.

Implementation references: [FastAPI uploads](https://fastapi.tiangolo.com/tutorial/request-files/), [FastAPI CORS](https://fastapi.tiangolo.com/tutorial/cors/), [Tailwind with Vite](https://tailwindcss.com/docs/installation/using-vite), [Tavily content extraction](https://help.tavily.com/articles/3363168593-extracting-web-content-using-tavily), [Ollama API](https://github.com/ollama/ollama/blob/main/docs/api.md).
