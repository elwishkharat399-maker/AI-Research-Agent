# Migration changes

## Research desk edition - 9 October 2026

- Rebuilt the frontend around warm paper colors, a forest-green navigation rail, serif report typography, a numbered research brief, and a scope notebook. Light is the initial theme, with a complete dark theme and responsive layouts.
- Added report section navigation, reading/evidence metadata, status filters, draft resumption, and a browser-session topic draft.
- Added removal of documents from idle drafts, page-ID rebuilding, and conversation reset. Upload, removal, research, and draft chat controls coordinate busy state.
- Added a keyboard skip link, selected-state semantics, focus styles, route scroll reset, and reduced-motion support.
- Added short provider retries, specific HTTP failure messages, and parsing for JSON plans with surrounding prose.
- Created a clean `.venv-local` after the original environment hit Windows file-permission errors. Existing `.env`, database, and prior environment remain present.
- Added `run.py`, `start.ps1`, `scripts/verify_live.py`, and `docs/PROJECT_GUIDE.md`.
- Fixed the Streamlit test's relative app path so it works from the documented project-root command. The Streamlit application itself is unchanged.
- Browser tests use isolated ports 8001/5174 and a new test database per run, with quoted Python paths for Windows directories containing spaces.
- Verification: 27 Python tests, 5 connected browser tests, production build, and real web research/report generation. See TESTING.md for live provider limits.

## Created

- `backend/main.py`: app factory, root `.env` loading, lifecycle, CORS, error mapping.
- `backend/api/routes.py`: validated session, upload, research, source, report, chat, history, saved-report and configuration endpoints.
- `backend/models/schemas.py`: Pydantic request models, mode/depth validation, domain validation.
- `backend/services/store.py`: atomic SQLite persistence and interrupted-job recovery.
- `backend/services/research.py`: bounded background execution, actual progress events, session-grounded chat.
- `backend/agents/factory.py`: existing agent construction and research budgets.
- `backend/tools/providers.py`: existing live/demo provider selection.
- `backend/rag/documents.py`: existing parser integration, page evidence metadata, stable IDs.
- Python package `__init__.py` files.
- `frontend/`: complete React/Vite/Tailwind application, router, Lucide icons, Markdown report renderer, sources, uploads, PDF evidence, chat, progress, settings, themes, responsive sidebar, saved/history pages, exports, favicon, configuration, lockfile, and browser tests.
- `tests/test_api.py`: eleven tests covering API lifecycle and migration behavior.
- `docs/MIGRATION.md`: inspection results and migration plan written before implementation.
- `docs/CHANGELOG.md`: this file.

## Modified

- `research_agent/core.py`: keyword-only query/source budgets with original defaults retained; detailed progress events and structured plan callback; analysis notes returned; optional report context for follow-up references; bounded/sanitized chat-history fields; clearer reference paragraph spacing.
- `research_agent/tools.py`: optional Tavily domain filter and basic/advanced search setting. Existing LLM and demo adapters retained.
- `requirements.txt`: adds FastAPI, Uvicorn, python-multipart and httpx.
- `requirements-tested.txt`: updated validation environment.
- `.env.example`: adds local CORS/database settings; all existing provider names retained.
- `.gitignore`: excludes frontend dependencies/builds, local databases and browser-test outputs.
- `README.md`, `docs/DESIGN.md`, `docs/CHECKLIST.md`, `docs/TESTING.md`: full-stack architecture, setup, traceability and validation.

## Preserved unchanged

- `app.py`: complete Streamlit fallback.
- `tests/test_agent.py`: all ten original tests.
- Existing Python package and import paths.
- `pdf_sources`, `retrieve`, `check_citations`, `Source`: original parser, retrieval, ID validation and evidence model.
- LLM configuration and calls: Ollama and OpenAI-compatible endpoints.
- Core planning → search → retrieve → per-source analysis → synthesis pipeline.
- Clearly synthetic demo adapters and the requirement for multiple web sources in actual research.

The migration does not submit the college form, change the project title or modify group membership.
