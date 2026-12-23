# Full-stack migration plan (created before implementation)

## Inspection

The repository contains `app.py`, a framework-independent `research_agent` package, ten tests, two dependency files, an environment template and three design/testing documents. There is no existing React project, API server or database. No actual `.env` is present in this workspace.

| Responsibility | Existing location | Migration decision |
|---|---|---|
| Streamlit UI, session state, uploads and downloads | app.py | Retain as a working fallback |
| Autonomous planning and bounded orchestration | research_agent/core.py, Agent.run | Reuse, parameterize budgets without changing defaults |
| Tavily search and raw content retrieval | research_agent/tools.py, WebSearch | Reuse, add optional domain/search-depth settings |
| Ollama and compatible LLM calls | research_agent/tools.py, LLM | Preserve |
| PDF extraction | core.py, pdf_sources | Preserve |
| TF-IDF retrieval | core.py, retrieve | Preserve |
| Evidence analysis, report synthesis and references | core.py, Agent.run/references/check_citations | Preserve, return analysis notes for inspection |
| Follow-up questions | core.py, Agent.answer | Reuse; supply current report to resolve references such as 'second finding' |
| Offline fixtures | tools.py, DemoLLM/DemoSearch | Preserve and label throughout the UI |
| Tests | tests/test_agent.py | Keep all ten; add separate API tests |
| Environment | .env.example | Preserve all six settings; add database/CORS configuration |
| Dependencies | requirements.txt | Retain existing libraries; add FastAPI, Uvicorn, multipart, httpx |

Existing environment names: TAVILY_API_KEY, LLM_PROVIDER, LLM_MODEL, OLLAMA_BASE_URL, LLM_BASE_URL, LLM_API_KEY. Dependencies: Streamlit, PyMuPDF, scikit-learn, requests, python-dotenv, pytest.

## Ordered implementation

1. Add FastAPI and validated request models. Use SQLite for local sessions, history, saved reports, chat and progress. Run blocking research in a bounded thread pool; poll actual persisted agent events. Store a failure on restart for interrupted jobs.
2. Add thin backend adapters around existing agents/tools/RAG. Keep original imports and defaults working. Implement depth budgets (Quick 1 query/3 sources; Deep 3/6; Comprehensive 5/8) and domain filters.
3. Build React/Vite/Tailwind/Lucide frontend with routing for workspace, session, history, saved reports and settings. Make all navigation/actions functional, responsive and accessible. Persist theme and selected mode locally.
4. Wire upload, research, sources, report, follow-up chat, bookmark and export APIs. Keep each research context in its own immutable session after research starts; new work creates a new session.
5. Preserve and run original tests, add API lifecycle/failure/isolation/upload tests, compile frontend, and exercise the connected UI in a real browser with an automated local test when available.
6. Update local startup instructions, environment settings, architecture, limitations and requirement traceability. Package source and lockfiles, excluding credentials, node_modules and runtime data.

## Boundaries

This is a local single-user app. SQLite persistence is new because working history/saved reports need durable storage. Use one Uvicorn worker. The job executor is not a distributed queue. Live providers require user configuration. Offline mode exercises real orchestration and retrieval using explicitly synthetic search/LLM adapters. No fabricated progress timers or frontend-only research results will be used.
