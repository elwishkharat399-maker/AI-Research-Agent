# Final polish and project audit

Branch: `codex/final-polish`, based on `main` at `71163ad`. The existing cloud
checkout was used; no new environment or worktree was created. The starting
working tree was clean. No `.env`, user database, dependencies, token limits or
shared history were changed.

## Interface

The React application now uses obsidian and graphite surfaces, champagne-gold
controls, ivory text and blue evidence accents. Dark is the default for new
preferences; existing light/dark choices remain supported. The shell is compact,
the research question stays prominent, and reports retain a readable column,
section outline and evidence library. History, settings, documents, progress,
chat and source cards share the same tokens and spacing.

Mobile navigation hides closed links from keyboard access, traps focus while
open, makes the background inert, closes with Escape and restores focus. Report
tabs support arrows/Home/End. Citation links move focus to evidence records and
respect reduced motion. Settings indicates key presence without claiming provider
availability or implying an unavailable hosted model will use Ollama.

Text-token contrast checks across the supported surfaces ranged from 4.59:1 to
14.85:1. This is a palette check, not a claim of a complete accessibility audit.
Desktop, mobile and tablet screenshots were inspected, including the workspace,
report/chat, saved library and settings. Browser checks cover 320, 390, 768 and
820-pixel layouts; desktop screenshots use 1440 pixels. Updated examples are in
[screenshots](screenshots/).

## Root causes and functional changes

- Follow-up validation previously checked citation identity but allowed uncited
  output and did not check whether a cited source supported the wording. Each
  substantive paragraph now requires a complete source statement from the actual
  retrieved excerpt associated with its citation. Altered forecasts, removed
  negations, invented numbers and wrong-source claims fail validation. One repair
  is allowed; persistent failure returns an error without saving an invalid chat.
  Explicit insufficient-evidence answers remain supported.
- Source quotations retain their qualifiers. Conservative source-language cues
  label forecasts/uncertainty and inferences; measurement statements are labeled
  observations **reported by the source**, not independently verified facts.
  Unclassified statements remain attributed source quotations.
- The API recomputed evidence after answering with different retrieval limits.
  Chat now persists exactly the bounded context supplied for the successful
  answer, including context reductions. Source IDs remain session-specific.
- A delayed PDF-source request could replace the new session's displayed registry
  after navigation. Responses from an inactive session are now ignored.
- Escaped bibliography markers from documents were converted into clickable
  application citations. They now remain literal source text.
- The Streamlit fallback omitted the active report from follow-up prompts. It now
  supplies the same bounded report context and accurately describes server-session
  storage.
- Provider `content_filter`, `tool_calls` and `function_call` endings could be
  accepted as completed text. They now produce a safe, actionable failure without
  an unchanged retry.
- An immediate PDF export could capture the entry animation at partial opacity.
  Print disables that animation, resets both themes to print colors and retains
  sections, tables, references and long URLs.
  Dark surface tokens no longer leave black table text on a dark header in print.
- Failed configuration loading is visible in the research form, and switching
  library filters/routes resets loading state rather than displaying stale items.

## Verification

Starting baseline: **152 Python tests passed**, **7 frontend tests passed**,
**10 browser tests passed**, and the production build passed.

Final results (Linux cloud checkout; deterministic providers only):

| Check | Result |
|---|---|
| `.venv/bin/python -m pytest -q` | 177 passed, 0 failed, 1 warning |
| `LLM_PROVIDER=openai_compatible .venv/bin/python -m pytest -q` | 177 passed, 0 failed, 1 warning |
| `cd frontend && npm test` | 7 passed, 0 failed, 0 skipped |
| `cd frontend && npm run build` | Passed |
| Established Chromium `npm run test:e2e` command | 14 passed, 0 failed |
| `git diff --check` | Passed |

The Python warning is the existing upstream Starlette/httpx TestClient
deprecation. Browser logs also contain the existing NO_COLOR/FORCE_COLOR notice;
npm prints an update notice. Errors were not suppressed and no tests were skipped.

The 25 new Python cases cover forecast-to-fact changes, unsupported quantities,
missing/unknown/wrong-source citations, negation, valid observations and forecasts,
active report context, abstention, unretrieved sources, empty demo output, successful
bounded repair, case-sensitive units, literal bibliography markers, combined web/PDF claims, cross-session isolation, exact displayed
context and noncompleted provider responses. The existing Streamlit test also
asserts that real report content reaches its bounded prompt.

Four new browser tests cover drawer focus, literal document citations/reduced
motion, narrow layouts and delayed cross-session source responses. Existing
behavior assertions remain; only intentional theme expectations changed to match
the new default and palette. Report-tab keyboard and print-opacity assertions
were added to existing workflows.

During iteration, an old theme expectation failed after the intentional default
change. New fixture checks also exposed incorrect test setup: a mock document's
pages were not an array, a lexical query did not retrieve both requested sources,
and an assertion incorrectly required an entire report under an 8K budget.
Fixtures were corrected to exercise their intended contracts while preserving
strict validation and context limits. Tightening case-sensitive unit validation
initially rejected later sentences in retrieved excerpts (4 focused failures and
1 browser failure). The matching logic was fixed without changing those assertions;
all 50 focused tests then passed. Final results above are from completed runs.

Generated report inspection confirmed all six report sections plus References,
consistent PDF/web source IDs and a preserved PV forecast quotation. Chromium
created a one-page demo PDF and two-page comparison PDFs in both themes. Tests
verified section order, table text, all source IDs/URLs and page bounds, with chat
excluded. Rendered PDFs were visually reviewed; the faded print defect was fixed.

PDF/RAG, follow-up persistence, history, saves, exports, API failure semantics,
Deep/Very Deep source coverage, bounded retries/context recovery and the Streamlit
fallback are covered by the passing suites. Live providers were **not verified**;
no paid calls were made. Windows-native execution and non-Chromium browsers were
not tested in this environment.

## Audit priorities and remaining boundaries

| Priority | Finding | Disposition |
|---|---|---|
| High | Unsupported follow-up claims or wrong-session evidence | Fixed and regression-tested |
| Medium | Incomplete provider output treated as text completion | Fixed and regression-tested |
| Medium | Escaped citations, mobile keyboard access, stale source display, faded print | Fixed and browser-tested |
| Deployment boundary | API has no authentication; SQLite is unencrypted; single in-process worker system | Existing localhost/single-user architecture retained; public multi-user deployment requires separate work |
| Research limitation | Quotations preserve wording but do not prove source accuracy, answer relevance or wider context | Documented; review important conclusions against original sources |
| Retrieval limitation | TF-IDF is lexical; sentence splitting, chunk boundaries and truncation can omit useful context | Retained; strict quote validation may reject a usable paraphrase or request abstention |
| Classification limitation | Labels use conservative language cues over cited source text, not a semantic classifier | Source may mix observations and forecasts; inspect its full evidence |
| Existing report limitation | Report citations/sections are validated, but every report claim is not semantically entailed | Retained; no blanket factual-correctness claim |
| Existing feature boundaries | No OCR, authentication, distributed scheduling, cancellation or job resumption | Outside this polish scope |
| Low | Upstream TestClient deprecation warning | Left visible; no dependency migration made |

Reviewed the shared core/context pipeline, provider adapters, routes/schemas,
SQLite updates/recovery, PDF parsing, React data flows, launcher, Streamlit fallback,
exports, existing tests and documentation. SQL uses parameters; raw Markdown HTML
is not rendered; links retain `noopener noreferrer`; provider error bodies and
credentials remain excluded from user-facing messages. Existing PDF limits and
bounded provider/context attempts remain intact. This was a code audit and
regression verification, not a penetration test or certification.

## Changed files

- Engine/API/fallback: `research_agent/core.py`, `research_agent/grounding.py`,
  `research_agent/tools.py`, `backend/services/research.py`, `app.py`.
- Python tests: `tests/test_grounding.py`, `tests/test_api.py`,
  `tests/test_agent.py`, `tests/test_provider_contract.py`.
- React: `App.jsx`, `styles.css`, `layouts/WorkspaceLayout.jsx`,
  `pages/NewResearch.jsx`, `pages/ResearchPage.jsx`, `pages/SettingsPage.jsx`,
  `components/Chat.jsx`, `components/Markdown.jsx`, `hooks/useResearch.js`.
  Shared CSS also redesigns History, Documents, Progress, Primitives and Sources.
- Browser tests: `frontend/e2e/polish.spec.js`, `frontend/e2e/workspace.spec.js`.
- Documentation: README, DESIGN, TESTING, this record and updated screenshots.

## Safe Windows handoff

Run from your existing project. If status shows local work, preserve it before
switching; do not reset or clean. Keep `.env` and `data/research.db` in place.

```powershell
git status --short
git fetch origin
git switch --track origin/codex/final-polish
```

If the local feature branch already exists, use `git switch codex/final-polish`
then `git pull --ff-only` instead. This does not merge into `main`.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe run.py
```

In a second terminal (Node 22.12+):

```powershell
cd frontend
npm ci
npm test
npm run build
$env:PYTHON = (Resolve-Path ..\.venv\Scripts\python.exe).Path
npx playwright install chromium
npm run test:e2e
```

Use `.venv-local` instead if that is your installed environment. Browser tests
create an isolated test database, not your research database. Existing saved
appearance preferences remain; select Dark in Settings to see the default design
if your browser previously saved Light.

Review with `git log --oneline origin/main..HEAD` and
`git diff origin/main...HEAD`. Main remains unmerged.
