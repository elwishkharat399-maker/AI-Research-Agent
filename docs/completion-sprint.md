# Completion sprint verification

Work starts from published demo/citation fix `d49a79c` on
`codex/agent-completion-sprint`. The checkout was clean. No `.env` files, real
databases, or credentials are modified. Automated tests use isolated databases
and deterministic providers; live paid requests are not authorized or performed.

## Baseline

- Python: **55 passed, 0 failed**, 1 existing Starlette deprecation warning.
- Browser: **5 passed, 0 failed**.
- Production frontend build: **PASS**, Vite 7.3.7, 1,861 modules.
- No separate frontend unit-test, lint, or formatting command is configured.
- No example melanoma PDF is present in the workspace.

Logs: `/tmp/sprint-python-baseline.log`, `/tmp/sprint-e2e-baseline.log`,
`/tmp/sprint-build-baseline.log`.

## Confirmed context failure

The highest existing UI depth is Comprehensive (`comprehensive`), corresponding
to Very Deep Research: 5 queries and 8 web sources. Deep allows 3 queries and 6
sources. Depth reaches `backend/agents/factory.py` and Tavily advanced search
correctly. The shared engine combines up to three 1,400-character excerpts per
source into one model request without accounting for system instructions, source
metadata, output space, or provider limits. Synthesis combines unrestricted model
notes with up to six PDF excerpts; citation repair appends unrestricted prior
responses. HTTP 413 is converted to a terminal generic input-size error.

The reported live incident cannot be independently replayed without configured
providers. A deterministic provider with a smaller input limit reproduces the
same failure for both Deep and Comprehensive. Recovery, batching, and prompt
budget enforcement will be verified against that provider without external calls.

## Root causes and changes

The size-limited provider regressions initially failed **3/3** with the reported
input-size error (`/tmp/sprint-context-before.log`). The final suite verifies:

- Provider-specific configurable context and output budgets, with a framing
  reserve. UTF-8 byte accounting is a conservative fallback, not a measured
  tokenizer count; the provider's rejection remains authoritative.
- Relevance-ranked excerpts and bounded source batches, preserving all six Deep
  or eight Very Deep web sources. Compact notes retain original citation IDs.
- Synthesis from those notes plus at most six ranked PDF excerpts (at most 1,800
  bytes total), rather than all uploaded pages. PDF IDs unavailable in the actual
  prompt cannot be cited. Fifty-page fixtures and Unicode evidence are tested
  across 4K, 8K and 16K configured contexts.
- At most two input-budget reductions per run. Batch splitting retains source
  coverage. Context events disclose the reduced excerpt budget; the requested
  research depth and source registry remain intact. Exhausted recovery produces
  a failed session, never a report or a successful export.
- One citation/report repair, with previous output capped at 512 bytes. Notes
  are capped at 1,024 bytes each. Model output, logical calls (default 64), HTTP
  attempts (at most two per logical call), and run time (default 900 seconds)
  are bounded. Calls and searches check the remaining time budget.

The citation/report integrity regressions initially failed **9/9**
(`/tmp/sprint-integrity-before.log`). Grouped unknown IDs, malformed IDs hidden
behind a valid citation, mismatched citation URLs, missing/reordered headings,
and model-generated References are now rejected and repaired once or fail.
The six required nonempty report sections are checked before verified registry
References are appended. Valid grouped and Unicode citations normalize to
canonical IDs. Registry titles and locations are escaped; original document
bibliography markers remain literal text rather than app source citations.
Two metadata/bibliography regressions initially failed **2/2**, then passed
(`/tmp/sprint-metadata-before.log`). No sources are invented by recovery.
Final diff review also reproduced **4/4** failures for unclosed square/Unicode
markers hidden behind a valid ID (`/tmp/sprint-unclosed-before.log`). They are
now rejected; the affected citation/context suites passed **63/63** afterward.

HTTP 413 and recognized 400/422 context errors now have their own type.
Authentication, permission, credits, model/endpoint, invalid parameters, rate
limits, timeouts, malformed JSON, empty output and truncated output have safe
distinct errors. Short numeric or HTTP-date Retry-After guidance is respected;
long cooldowns fail instead of sleeping indefinitely. The orchestration layer
does not multiply adapter retries. Compatible APIs support configurable output
token parameter names and optional omission of temperature. Endpoint validation
rejects credentials embedded in URLs and avoids duplicate endpoint suffixes.

Search ingestion rejects malformed items and invalid URLs, deduplicates tracking
variants of the same URL, and preserves the first registered location. It still
requires two distinct web sources. Ranking prioritizes distinct relevant source
IDs before additional excerpts from the same source; no semantic reranker or
content-fingerprint deduplication was introduced.

The UI labels the existing `comprehensive` depth **Very Deep**, preserving its
backend value. Context/retry events no longer obscure the current progress stage.
The API client has bounded requests, forwards cancellation, parses errors safely,
and rejects failed report downloads. A browser timeout does not cancel a backend
research job; its message directs the user to History. Default timeouts are
15 seconds for ordinary requests, 60 seconds for uploads and 16 minutes for chat.

## Final verification — 2026-10-10

| Check | Baseline | Final | Status |
| --- | --- | --- | --- |
| Python pytest | 55 passed, 0 failed | **138 passed, 0 failed** (5.49 s) | PASS |
| Playwright browser suite | 5 passed, 0 failed | **10 passed, 0 failed** (33.7 s) | PASS |
| Frontend API unit suite | No command existed | **7 passed, 0 failed** (198.74 ms) | PASS |
| Frontend production build | Passed | **Passed**, 1,861 modules (3.52 s) | PASS |
| Node dependency audit | Not run in baseline | **0 vulnerabilities** reported | PASS |
| Python dependency consistency | Not run in baseline | `pip check`: no broken requirements | PASS |
| Whitespace/diff checks and tracked-file secret-pattern scan | Clean checkout | No findings | PASS |
| Separate lint/formatter suite | Not configured | Not configured | NOT RUN |
| Live Tavily/LLM and original production incident | Not run | No provider credentials; no paid calls | BLOCKED |
| Original melanoma PDF comparison | File absent | File absent | BLOCKED |

One existing Starlette/httpx TestClient deprecation warning remains in pytest.
No tests were deleted, skipped, or weakened to obtain these results. An old
single-string citation test fixture was updated to satisfy the now-enforced six
section contract while retaining its exact-result and citation assertions.
Automated providers and evidence are deterministic synthetic fixtures, explicitly
marked as such; these passes do not validate actual scientific claims or live
provider compatibility.

Final logs: `/tmp/sprint-python-final.log`, `/tmp/sprint-e2e-final.log`,
`/tmp/sprint-unit-final.log`, `/tmp/sprint-build-final.log`,
`/tmp/sprint-npm-audit.json`. Logs and exported artifacts are temporary local
outputs, not committed repository files.

## PDF and preserved-feature evidence

Playwright generated actual Chromium print PDFs from application report pages.
The visually inspected copies are preserved in `/tmp/agent-sprint-artifacts`:

- `frontend/test-results/demo-report.pdf`: **1 page**, 40,029 bytes, 1,151 extracted
  text characters. All six sections, References and source IDs are visible.
- `frontend/test-results/comparison-report.pdf`: **2 pages**, 53,935 bytes, 1,106
  extracted text characters. Contains contradictory fixture findings, a rendered
  comparison table and a long reference URL. Its underlying report was generated
  through the actual FastAPI research workflow using deterministic providers and
  an isolated database; both Markdown and JSON exports matched the stored result.

All three pages were rendered to PNG and **visually inspected**. Text, tables and
references are readable and within page margins; the long URL wraps. Automated
comparison PDF checks verify heading order, full URLs, IDs, nonblank pages and
text bounding boxes. Chat/navigation content is excluded from print.
Copies and renders are in `/tmp/agent-sprint-artifacts`.

The original browser cases remain and verify demo research, Markdown/JSON/PDF
exports, chat, saved/history views, PDF upload and document answers, mobile/theme
behavior and draft resumption/document removal. New cases verify Deep/Very Deep
selection against the real demo backend, context failure with no fake report or
save/download action, start failure recovery and comparison PDF layout. Existing
Python coverage includes API routes, isolated SQLite persistence, worker queue
limits and failure recovery, PDF/RAG limits and Streamlit fallback behavior.

## Security review scope and remaining limits

Reviewed provider requests, source ingestion, prompt growth, frontend errors,
uploads, CORS, database operations, worker limits, exports and deployment/setup
instructions. Uploads retain the existing 10 MB, 100-page, five-document limits;
an added test verifies traversal-shaped upload names are reduced to basenames.
The existing two-worker/six-slot research queue and one-worker deployment guidance
remain. No raw provider bodies or credential values are exposed by new adapter
errors, and prompt/debug prints were removed from the shared engine. Setup copy
commands now preserve an existing `.env`. No major dependency upgrades were made.

This is a scoped code review and dependency check, not a penetration test.
Citation validation checks IDs, links and report structure; it does **not** prove
that each factual claim follows from its source or that a live source is credible.
Lexical PDF ranking falls back to bounded excerpts when there is no overlap.
Prompt-injection resistance is instructed but cannot be guaranteed. Local-app
deployment still has no public-user authentication; do not expose it publicly
without adding an appropriate access boundary. Backend job cancellation and a
distributed worker queue are not implemented. A custom provider that ignores its
timeout cannot be forcibly interrupted by the synchronous engine. Increasing
the backend deadline above 900 seconds can require increasing the chat timeout.

No automated failures remain. **Live integration and reproduction of the
reported production incident remain unverified**. Configure the actual model's
documented context/output limits and credentials locally, then run one Deep and
one Very Deep live task and inspect their source provenance and exports. No live
credentials or payment authorization are requested by this change.

## Changed files

| File | Purpose |
| --- | --- |
| `research_agent/context.py` | Context budgets, typed safe errors, UTF-8 clipping and cited-note compaction |
| `research_agent/core.py` | Batching, ranked retrieval, bounded synthesis/repair/chat, source ingestion and report integrity |
| `research_agent/tools.py` | Provider validation, request/output limits, safe classification and bounded retries |
| `tests/test_context_pipeline.py` | Depth/source coverage, PDF/Unicode budgets, recovery, exhaustion, call/time limits and search ingestion |
| `tests/test_provider_contract.py` | Configuration, auth, context, transient/rate/timeout errors, response shapes and output truncation |
| `tests/test_report_integrity.py` | Malformed/grouped citations, link consistency, sections and untrusted metadata/bibliographies |
| `tests/test_api.py` | Actual service recovery/failure/export states and safe upload names |
| `tests/test_citations.py` | Update valid fixture to the enforced section contract |
| `frontend/src/services/api.js` | Request timeouts, cancellation, error parsing and download integrity |
| `frontend/src/services/api.test.js` | Seven deterministic API-client tests |
| `frontend/package.json` | Frontend unit-test command |
| `frontend/src/components/Progress.jsx` | Keep meaningful stage visible through recovery events |
| `frontend/src/lib/utils.js` | Shared depth display labels |
| `frontend/src/pages/NewResearch.jsx` | Very Deep selection label with unchanged API value |
| `frontend/src/pages/HistoryPage.jsx` | Consistent depth display |
| `frontend/src/pages/ResearchPage.jsx` | Consistent report/print depth display |
| `frontend/e2e/workspace.spec.js` | Five added browser cases and actual PDF inspection |
| `scripts/export_test_fixture.py` | Isolated real-API report fixture for PDF layout checks |
| `.env.example` | Nonsecret context/provider/call/time configuration examples |
| `README.md` | Accurate setup, depth/context behavior, commands and limitations |
| `docs/TESTING.md` | Mark earlier live/Windows results as historical |
| `docs/completion-sprint.md` | Baseline, failures, final evidence and outstanding verification |

## Local verification and review

From the repository root after installing existing requirements and `npm ci`:

```bash
.venv/bin/python -m pytest -q
(cd frontend && npm test)
(cd frontend && npm run build)
(cd frontend && PYTHON="$PWD/../.venv/bin/python" CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium npm run test:e2e)
.venv/bin/python -m pip check
(cd frontend && npm audit)
git diff --check
git diff origin/main...codex/agent-completion-sprint
git log --oneline origin/main..codex/agent-completion-sprint
```

Use the installed Chromium executable path or install Playwright Chromium if the
system browser is unavailable. Work is on `codex/agent-completion-sprint`, starting
from published fix `d49a79c`. Remote `main` was observed at merge commit `3b2935b`,
containing that earlier fix, during final review. This task does not merge into
`main`, force-push, recreate the environment or create a worktree.
