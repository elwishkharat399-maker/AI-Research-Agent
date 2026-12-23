# AI Research Agent — final design

Primary specification: supplied **Mini Project - Agentic AI.pdf**, page 3. The project remains AI Research Agent. The full-stack migration implements the later user-requested React/FastAPI architecture. The original pre-implementation inspection and migration plan are in `MIGRATION.md`.

## 1. Functional requirements

Accept a topic; plan research autonomously; search external web sources; retrieve and analyze multiple distinct sources; synthesize a structured cited report; accept text PDFs; answer follow-ups grounded in current evidence and report; display operational activity. The new interface also supplies functional research history, bookmarks, depth/domain preferences, themes and exports.

## 2. Agent architecture

React UI → FastAPI → bounded job executor → shared Python Agent → LLM plan → Tavily web search/extraction → deduplicated evidence → bounded batches of LLM source analysis → cross-source report → validated citation IDs and references.

The PDF path reuses PyMuPDF extraction and page-level evidence. Follow-ups reuse TF-IDF ranking over overlapping source chunks and include the recent conversation and report context. The shared core imports neither Streamlit nor FastAPI.

SQLite stores each session's mode, documents, extracted evidence, plan, events, report, conversation and saved status. API operations update sessions atomically. PDF source changes are restricted to draft sessions; research execution creates a fixed evidence context. No model-generated URL is used as the reference registry: references originate from search metadata/PDF pages.

## 3. Technology stack

Frontend: React 19, Vite 7, Tailwind 4, React Router, Lucide React, native fetch, react-markdown and remark-gfm. CSS transitions respect reduced-motion preferences. No rendering of raw source HTML.

Backend: Python, FastAPI, Uvicorn, Pydantic, sqlite3, ThreadPoolExecutor. Existing libraries retained: requests, PyMuPDF, scikit-learn, dotenv and Streamlit for fallback. No vector database or agent framework added.

Testing: pytest, FastAPI TestClient, original Streamlit AppTest, Playwright Chromium.

## 4. Folder structure

`frontend/src` separates pages, components, layouts, hooks, services, types and helpers. `backend` separates routes, schemas, services and adapters. `research_agent` stays canonical for agent/tools/RAG and is shared with `app.py`. See README for the complete tree and CHANGELOG for file-level changes.

## 5. Workflow

1. Choose Demo/Live, optionally upload PDFs, enter a topic and select a depth/domain scope.
2. Create a session and submit a background job. Two workers execute research; six total jobs may be accepted at once.
3. The LLM proposes search queries, with a visible deterministic fallback for malformed plans.
4. Execute web searches, deduplicate sources and require at least two usable web sources.
5. Analyze every selected web source and retrieve relevant uploaded PDF excerpts.
6. Synthesize a structured report, reject unknown citation IDs and append verified source metadata.
7. Persist and display results, real activity, evidence and references. Polling follows actual backend state; no progress percentage is invented.
8. Ask follow-ups with bounded report/history context and retrieved evidence. Require complete cited source statements, preserving their qualifiers, or explicit abstention. Allow one repair, then reject unsupported output; persist only validated answers and their exact supplied evidence in the same session.
9. Bookmark, revisit, download Markdown/JSON or print the report as PDF.

## 6. Implemented migration plan

Inspection → documented plan → API and persistence → targeted core extensions → React integration → API/browser regression tests → documentation and package. Original Streamlit UI and tests remain available. Offline fixtures verify integration but do not claim live research success.

## Remaining boundaries

Single-user localhost application; one API process; no authentication, distributed queue, job resume/cancellation or OCR. SQLite persists extracted content unencrypted on local disk. TF-IDF retrieval and existing text/context limits remain. Report citation identity validation does not prove factual support. Follow-ups conservatively require complete retrieved quotations rather than accepting free-form paraphrases; source accuracy, contextual interpretation and relevance still need review. Live services require credentials and available model/server. Model-generated report headings and factual coverage require human review.

## Interface

Obsidian and graphite surfaces with gold controls, ivory text and blue evidence accents. Light appearance remains optional; appearance and mode preferences persist. Sidebar hierarchy, research setup, reports, source cards, chat, history and settings use shared CSS tokens. Report reading retains serif headings; the workspace uses system sans-serif typography without a network font dependency. Print styles remain separate and are checked in both themes. Mobile navigation uses an inert background, focus trap and Escape restoration. Report tabs support arrows/Home/End, and citations move keyboard focus to their source record. See [final-polish.md](final-polish.md) for verification and limitations.
