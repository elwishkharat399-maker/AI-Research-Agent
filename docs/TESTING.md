# Validation record - 9 October 2026

For current results, see [final-polish.md](final-polish.md).

This is a historical Windows/live-service record, not verification of the
current cloud checkout. For the 10 October bounded-context sprint, exact
automated results, limitations and live-provider status, see
[completion-sprint.md](completion-sprint.md). Current live-provider tests were
not run; no configured credentials or paid-call authorization are available.

## Executed checks

- `./.venv-local/Scripts/python.exe -m pytest -q`: **27 passed**.
- `npm run build` in `frontend`: **passed**.
- `npm run test:e2e` in `frontend`: **5 passed**, using the installed Chrome browser.
- Desktop, dark-theme library, mobile workspace, mobile report, and desktop report screenshots were rendered and reviewed.
- Both development servers started successfully; the main app is available at http://localhost:5173 with API health at http://127.0.0.1:8000/api/health.

The clean environment uses Python 3.14 on Windows; current tested package versions are in requirements-tested.txt. The earlier `.venv` could not replace a PyMuPDF binary due to Windows permissions, so `.venv-local` was created without deleting the old environment. The Python suite reports one upstream Starlette/httpx deprecation warning; it does not affect these test results.

## Python coverage

The suite verifies planning, malformed-plan fallback, wrapped JSON plans, multi-source research, retrieval relevance, citation validation, PDF parsing, invalid inputs, real HTTP-adapter contracts with mocks, and Streamlit fallback research/chat. The Streamlit test now resolves app.py relative to the test file instead of the caller's working directory.

API checks cover configuration without secrets, CORS, research lifecycle, sources, exports, saved state, follow-ups, PDF-only questions, combined research, size/count limits, session isolation, persistence, background events, interrupted-job recovery, and failure visibility. New document tests verify removal from idle drafts, page-ID rebuilding, conversation reset, cross-session isolation, and rejection during active work.

Provider checks verify one bounded retry for a short rate limit, actionable long-rate-limit errors, and no retry for rejected credentials. Provider error bodies and credentials are not exposed to the frontend.

## Browser coverage

1. A connected demo session generates a report; section links reach the correct heading; sources, actual activity, source analysis, chat, saving, history, settings, and themes work. Markdown and JSON downloads are verified. The print action switches from Activity to Report, and generated print output includes the report/references without chat. Chat survives reload. No uncaught page errors occur.
2. A generated text PDF is uploaded and queried; the answer includes its real text, and combined web/PDF research preserves all three evidence records.
3. Mobile navigation and the workspace at 390 px have no horizontal overflow.
4. Mobile results and an 820 px tablet workspace have no horizontal overflow.
5. A PDF draft is reopened from history, its document is removed, a replacement is uploaded, and research completes with the new evidence.

Tests launch their own servers on ports 8001/5174 and use `data/e2e-research-<process>.db`. They do not overwrite the user's research database. Set PYTHON to the absolute environment executable; Windows paths with spaces are supported. Set CHROMIUM_EXECUTABLE_PATH to installed Chrome or install Playwright Chromium. Screenshots are generated under frontend/test-results and copied into docs/screenshots for the handoff.

## Live acceptance

Using the configured Tavily search service and OpenAI-compatible model, the acceptance script completed two real research runs on the benefits and limitations of retrieval-augmented generation. Each run collected three distinct sources, analyzed them, and generated a cited report with all six requested report sections plus references. The configured model returned a malformed plan, so the engine visibly used its bounded fallback plan.

The immediate follow-up encountered HTTP 429 from the model provider. This is exposed as a rate-limit message, never silently changed to demo output. After the rate limit reset, `scripts/verify_live.py --follow-up-only` **passed**, producing a 311-character model-backed answer grounded in the cached report evidence. The check reused the public-web report in tmp/live-check.json without repeating searches and analyses. A short retry is bounded; longer resets are left to the user. Live factual correctness remains a matter for reviewing the actual evidence, beyond citation-ID validation.

## Scope

This validates a local, single-user mini project, not a public multi-user deployment. No authentication, OCR, distributed workers, or university form submission is implemented. Keep one backend worker bound to localhost. API credentials remain in .env and are not embedded in the frontend build.
