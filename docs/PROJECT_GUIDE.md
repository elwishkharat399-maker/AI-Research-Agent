# AI Research Agent - mini project guide

## What the project does

The application accepts a research question, creates a research plan, searches the web, analyzes multiple sources, and produces a structured report with references. Users can upload text PDFs and ask follow-up questions grounded in the current session. This implements the functional description in the supplied Mini Project - Agentic AI PDF.

The interface is a research desk with a numbered brief, selectable scope, optional PDF evidence, a report reading view, an evidence library, an activity log, saved reports, history filters, and light/dark themes. It works on desktop and mobile.

## Run the project

On this Windows checkout, dependencies are installed in `.venv-local`:

```powershell
.\.venv-local\Scripts\python.exe run.py
```

Or run `./start.ps1`. Open http://localhost:5173. Ctrl+C stops both servers started by the launcher. Existing processes on the required ports are never killed by the launcher. Setup on a new machine is documented in README.md.

## Five-minute demonstration

1. Open the research desk in Demo mode. Explain that Demo uses clearly labelled synthetic fixtures and requires no API credits.
2. Enter a question and compare Quick, Deep, and Comprehensive. The scope notebook shows maximum query/source budgets.
3. Upload a text PDF with sample content. Ask a question about it before starting research; open the retrieved evidence to show the source passage. Uploaded PDF parsing is real even in Demo mode.
4. Start research. Open Agent activity to show the actual plan, search/retrieval events, individual source analyses, and synthesis steps.
5. Inspect the report and click a citation to reach its source. Explain that citation IDs are validated, while factual accuracy still requires review.
6. Ask a follow-up referring to the report. Save the report, export Markdown/JSON or print to PDF, and open Saved Reports.
7. Start a Live session with configured services to show research on an actual topic. Live calls use provider quota. If services are unavailable, describe the limitation explicitly instead of presenting the synthetic report as research.

## Architecture and responsibilities

- React, Vite, Tailwind, and Lucide: user interface, routing, file uploads, polling, exports, and source inspection.
- FastAPI and Pydantic: REST API, request validation, session boundaries, and error responses.
- ResearchService: two background workers, a six-job admission limit, persisted progress, and session-scoped follow-up answers.
- Agent: bounded planning, tool calls, URL deduplication, source analysis, synthesis, and citation validation.
- Tavily: web search and extracted page content. Domain filters restrict the source set when supplied.
- Ollama or an OpenAI-compatible provider: planning, source analysis, report writing, and live answers.
- PyMuPDF: text extraction with page-level source attribution.
- scikit-learn TF-IDF and cosine similarity: rank overlapping text chunks for retrieval.
- SQLite: local sessions, documents, evidence, reports, events, chat, and saved state.

`research_agent/core.py` holds the shared engine; `research_agent/tools.py` contains injected live/demo adapters. Both the main React app and retained Streamlit fallback use this engine.

## How to explain the agentic behavior

The user supplies an objective rather than individual search instructions. The LLM decomposes that objective into search queries. The controller invokes external tools, collects evidence, calls the model to analyze each web source, and synthesizes a cited report. It exposes executed actions and concise analysis, not hidden model reasoning.

This is a bounded single-agent workflow. It does not claim to be an unrestricted autonomous agent or a collection of independent agents. Depth limits make the amount of work predictable; malformed model plans fall back to a bounded query plan. Individual search failures are logged, and research requires at least two distinct usable web sources.

## How retrieval and follow-up work

PDF pages and web sources have stable session-local identifiers. The retriever splits text into 1,400-character chunks with 200-character overlap, ranks them using TF-IDF similarity, and supplies selected passages to the model. Follow-up prompts include the topic, recent conversation, and report for reference resolution. Separate sessions do not share evidence or conversation.

Removing a PDF from an idle draft rebuilds page IDs and clears the old conversation. Started research freezes the evidence set. Interrupted jobs are marked failed on backend restart.

## Questions you may be asked

**Why use retrieval?** It selects relevant passages from documents that would otherwise exceed the prompt budget and provides explicit source context.

**Why not just send a question to a chatbot?** The workflow explicitly plans, invokes a search tool, records evidence, analyzes sources separately, and produces a report with inspectable references.

**Does a valid citation prove a claim is true?** No. Validation rejects nonexistent source IDs. It does not establish source reliability or verify that every sentence is entailed by the cited source.

**Why keep a Demo mode?** It provides a reproducible walkthrough and test fixture without network or model dependencies. It is intentionally disclosed as synthetic.

**Is the retrieval semantic embedding search?** No. This implementation uses lexical TF-IDF ranking. Embeddings, reranking, OCR, and stronger source-quality evaluation are possible future work.

**Where is data stored?** In the local SQLite database. Live web queries go to Tavily; selected text goes to the configured model. With Ollama, model inference is local.

## Scope and limitations

This is a local, single-user academic application. Run one backend worker and bind to localhost. It has no authentication, multi-tenant access control, distributed job queue, OCR, or external faculty submission workflow. Five text PDFs per session are supported, limited to 10 MB and 100 pages per file. Raw source text is bounded, and retrieval is lexical. Live quality, availability, latency, and cost depend on the configured providers. The submitted project title and college group allocation remain matters for the university process.

## Verification

Run `python -m pytest -q` from the project root using the configured virtual environment. In `frontend`, run `npm run build` and `npm run test:e2e`. Browser tests use ports 8001/5174 and a separate database; set `PYTHON` to the environment's absolute executable path. `scripts/verify_live.py` performs an optional small real research and follow-up check using configured API quota.
