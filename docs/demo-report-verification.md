# Demo report and citation verification

Verified on 2026-10-10 in the existing `/workspace/ai-research-agent` checkout.
Branch: `fix/demo-report-generation`, based on `origin/main` at `d0a3373`.
The original checkout was clean on `work`, at the same commit as `origin/main`;
there was no local `main` branch. No environment, worktree, merge, or commit was
created. No `.env` file was present or written. Tests use temporary databases
and Playwright's separate `data/e2e-research-<pid>.db`, not the application database.

## Root causes and fixes

- Multiline prompts start with a newline, so `DemoLLM.complete` missed its
  `REPORT:` dispatch and echoed the prompt. Normalize leading whitespace and
  explicitly handle batch analysis and both repair prompts.
- The demo collected citations from the entire prompt, including example `S3`
  when only `S1` and `S2` existed. Select citations from supplied evidence and
  the declared source IDs. Prompt citation examples now use the actual corpus.
  Reports retain the six expected headings and include PDF excerpts and source
  findings without topic-specific outputs.
- Analysis splitting treated inline citation IDs as section boundaries,
  truncating evidence and citations. Split at source headings, with a fallback
  that preserves validated text when headings are absent or incomplete.
- Batch validation checked missing IDs but allowed unknown ones. Report repair
  handled missing citations but immediately rejected unknown ones. Both stages
  now allow one citation-repair request, validate the repaired response, and
  fail if it remains invalid. References and completion follow successful
  report validation only; no sources are invented to accommodate bad citations.
- Web ID assignment could collide with nonconsecutive supplied PDF IDs. Keep
  supplied IDs, skip occupied IDs deterministically, and reject duplicate IDs.

## Baseline

| Check | Passed | Failed | Result |
| --- | ---: | ---: | --- |
| Python | 20 | 7 | Failed, 1 existing deprecation warning |
| Browser | 1 | 4 | Failed |
| Frontend production build | — | — | Passed, Vite 7.3.7, 1,861 modules |

Exact Python failures:

- `tests/test_agent.py::test_complete_pipeline_and_followup`: `ValueError: The model returned unknown citation IDs. Please retry: S3`
- `tests/test_agent.py::test_fallback_plan`: the same `S3` validation error.
- `tests/test_agent.py::test_streamlit_demo`: `TypeError: 'NoneType' object is not subscriptable` because report generation left the result unset.
- `tests/test_api.py::test_demo_lifecycle_sources_exports_save_chat`: `AssertionError: The model returned unknown citation IDs. Please retry: S3`, status `failed` instead of `completed`.
- `tests/test_api.py::test_session_isolation_and_persistence`: the same error and status mismatch.
- `tests/test_api.py::test_real_events_visible_before_job_completion`: `AssertionError: assert 'failed' == 'completed'` after the same report error.
- `tests/test_resilience.py::test_wrapped_json_plan_is_used`: the same `S3` validation error.

Exact browser failures, each timing out after 5,000 ms waiting for
`getByRole('heading', { name: 'Executive summary', exact: true })`:

- `connected demo: report, real events, chat, exports, saved history and themes`
- `upload PDF and ask grounded document question`
- `responsive results and tablet workspace`
- `PDF draft can be resumed, edited, and used for research`

The mobile navigation test passed. The initial sandboxed browser command could
not bind `127.0.0.1:8001`; Python API/Streamlit tests also stalled under that
sandbox. The complete baseline and final runs used the same commands with local
networking enabled through execution permissions. No tests or assertions were
disabled to address this runtime constraint.

Full baseline logs: `/tmp/ai-research-python-baseline-local.log`,
`/tmp/ai-research-e2e-baseline-local.log`, and
`/tmp/ai-research-build-baseline.log`.

## Fix–test–verify results

| Iteration/check | Passed | Failed | Result |
| --- | ---: | ---: | --- |
| Demo fix, targeted Python | 14 | 0 | 1 deliberately deselected Streamlit test; included in full run |
| Demo fix, full Python | 32 | 0 | Passed |
| Demo fix, browser | 5 | 0 | Passed |
| Demo fix, build | — | — | Passed |
| New citation regressions before validation fix | 15 | 5 | Confirmed missing repair and unknown-ID validation gaps |
| Validation fix, targeted Python | 29 | 0 | 1 deliberately deselected Streamlit test; included in full run |
| Final citation/API targeted Python | 41 | 0 | Passed |
| Final full Python | 55 | 0 | Passed in 3.17 s, 1 existing deprecation warning |
| Final browser | 5 | 0 | Passed in 21.6 s |
| Final production build | — | — | Passed in 3.37 s, 1,861 modules |

Final logs: `/tmp/ai-research-targeted-final.log`,
`/tmp/ai-research-python-final.log`, `/tmp/ai-research-e2e-final.log`, and
`/tmp/ai-research-build-final.log`.

## Acceptance and limits

- Passed: structured offline reports, evidence-dependent PDF findings, valid
  square/Unicode citations, unknown and missing citation repair, bounded retry
  exhaustion, rejection of invalid repaired responses, and consistent source
  IDs through analysis, report, and references.
- Passed: an API job with persistently invalid citations becomes `failed`, has
  no result or completion event, and cannot export a report.
- Existing tests passed: PDF extraction/retrieval, PDF-only and follow-up chat,
  history, saved reports, persistence/isolation, Markdown/JSON/printed PDF
  exports, API routes, events, document editing, desktop/mobile/tablet layouts,
  and offline demo behavior.
- All automated model/search responses are deterministic fixtures or mocks.
  No paid or live research API calls were made. Live research is **unverified**;
  the environment reports no configured secret bindings or provider capabilities.
- Citation validation establishes ID membership and required citation presence;
  it does not prove factual accuracy or support for every individual claim.
- No remaining test failures or implementation blockers. The existing
  Starlette/TestClient deprecation warning remains. Final diff review found no
  unintended frontend, configuration, credential, dependency, or database changes;
  `git diff --check` passed. Changes remain uncommitted.

## Files changed and local verification

- `research_agent/tools.py`: demo dispatch, evidence selection, repair handling.
- `research_agent/core.py`: citation validation/repair, note splitting, source IDs.
- `tests/test_citations.py`: 27 deterministic regression cases.
- `tests/test_api.py`: one invalid-report lifecycle regression.
- `docs/demo-report-verification.md`: this record.

From the existing checkout, with local networking available:

```bash
cd /workspace/ai-research-agent
.venv/bin/python -m pytest -q
(cd frontend && npm run build)
(cd frontend && PYTHON=/workspace/ai-research-agent/.venv/bin/python CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium npm run test:e2e)
```

Review tracked changes and new files without staging or committing:

```bash
cd /workspace/ai-research-agent
git status --short --branch
git diff --check
git diff origin/main -- research_agent/core.py research_agent/tools.py tests/test_api.py
git diff --no-index -- /dev/null tests/test_citations.py
git diff --no-index -- /dev/null docs/demo-report-verification.md
```

The two `--no-index` commands return exit code 1 when displaying a new file's diff.
