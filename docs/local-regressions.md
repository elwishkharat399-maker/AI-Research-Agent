# Local regression fix verification

Branch: `codex/fix-local-regressions`, based on fetched `origin/main` commit
`b9f31ba`. The existing checkout was clean. No environment was recreated, no
worktree was created, and no `.env`, credentials or user database was modified.

## Reproduction and root causes

The Windows report listed 10 failures and 128 passes. On this Linux checkout,
the identical **10 failures and 128 passes** were reproduced by selecting the
hosted provider's default 8K context budget:

```bash
LLM_PROVIDER=openai_compatible .venv/bin/python -m pytest -q
```

Before edits, focused citation/context/API tests passed **49/49** with the 16K
default but failed **10/49** with the hosted configuration. This establishes a
configuration-dependent implementation failure; it does not establish that
Windows itself caused it. Native Windows execution is not available here.
Seven added explicit-budget regression cases failed **7/7** before the fix.

The batching estimate divided available space by the maximum excerpt size per
source (2,400 bytes). At 8K it selected one source, even when a small two-source
response and its evidence fit. Consequently, multi-source responses were checked
against a single-source registry. A missing second source could appear valid in
the first small batch, advance to another call and exhaust the fixture's response
iterator (`StopIteration`). Valid responses needed unnecessary repairs or calls.

Recovery halved the entire input envelope without a floor. The hosted envelope
fell from 5,632 to 2,816 to 1,408 bytes. The last envelope could not fit instructions
and minimum evidence, so analysis stopped before the third provider attempt.
Initial singleton batches also prevented a real oversized-batch split event.

Repair prompts allocated prior output before reserving evidence. If repair
construction raised `BatchBudgetError`, the outer analysis loop could split and
restart smaller batches, resetting the citation-repair allowance and changing
the response's source registry.

## Implementation changes

- Try a multi-source pair even when two maximum excerpts would not fit. Prompt
  construction allocates smaller excerpts under the same input envelope. If
  actual instructions, escaped metadata and minimum evidence do not fit, split
  the batch and emit the existing `Splitting the analysis batch` context event.
- Reuse the exact retrieval-header calculation in budget accounting. Reserve
  metadata plus real evidence, rather than accepting an empty excerpt for a
  source with large metadata. Escape outer analysis metadata consistently.
- Validate original and repaired responses against the same exact batch. The
  citation validator was **not weakened or widened to the entire registry**.
  A source known globally but absent from the actual prompt remains invalid.
- Reserve minimum evidence before allocating the capped prior response. Tight
  repairs can shorten or omit prior output while retaining original source IDs.
  If a repair cannot preserve its original batch, fail rather than restarting
  smaller analyses and resetting the repair allowance.
- Share the existing 2,048-byte minimum input requirement with recovery. Recovery
  never shrinks below it or raises the configured envelope. Analysis excerpts
  also shrink after each provider rejection, so the three exhaustion requests
  contain progressively smaller evidence. At the minimum envelope, or if a
  builder cannot change its rejected prompt, fail without resending it.

At most two context reductions and one citation-repair response remain allowed.
Provider HTTP retries, output limits, logical-call limits, time limits, source-ID
provenance, six report sections, strict unknown-citation rejection and failed
session export protection remain intact.

## Final results — 2026-10-10

| Check | Exact result | Status |
| --- | --- | --- |
| Focused citation/context/API suite, hosted configuration | **63 passed, 0 failed**, 1 warning (2.16 s) | PASS |
| Full Python suite, 16K default | **152 passed, 0 failed**, 1 warning (6.20 s) | PASS |
| Full Python suite, hosted 8K default | **152 passed, 0 failed**, 1 warning (4.96 s) | PASS |
| Frontend unit suite | **7 passed, 0 failed**, 0 skipped (164.80 ms) | PASS |
| Browser suite, hosted configuration | **10 passed, 0 failed** (31.6 s) | PASS |
| Production frontend build | **Passed**, 1,861 modules (3.55 s) | PASS |
| Final whitespace/diff and staged-file review | No unintended files or credential patterns found | PASS |
| Native Windows execution | Runtime unavailable in this environment | NOT RUN |
| Live-provider verification | No configured credentials; no paid requests | BLOCKED |

The existing Starlette/httpx TestClient deprecation warning remains. No tests,
assertions or expected results were removed or weakened. Existing exhaustion and
metadata-splitting tests now run at both 8K and 16K with their original assertions.
Fourteen cases were added overall, including parametrization of existing tests.

New regressions cover valid structured/headerless multi-source output, one repair
against the original batch, strict persistent unknown/missing citations, tight
repair budgets, three distinct exhaustion requests, no retry at the input floor,
globally known but unprovided source IDs, repair overflow without batch restart,
large-metadata splitting, and failed API sessions that cannot export either format.

## Generated reports and diff review

Generated and inspected a real engine result with the 8K configured context,
eight synthetic sources and a provider rejecting inputs over 5,000 bytes. It
recovered from **one** size rejection in **seven** logical calls, retained all
eight source analyses and IDs S1–S8, and passed report/citation validation. Notes
explicitly show when evidence is shortened. Its Markdown and JSON are preserved
in `/tmp/local-regression-artifacts/very-deep-recovery.*`.

The connected browser suite generated actual report print PDFs under the hosted
configuration. Visually inspected all three rendered pages:

- Demo report: **1 page**, 40,029 bytes, 1,151 extracted text characters.
- Comparison report: **2 pages**, 53,936 bytes, 1,106 extracted text characters.

Six report sections and References are readable. The comparison table, citations
and long reference URL render without clipping. Browser checks verify heading
order, IDs, complete URLs and text bounds, and exclude chat/navigation content.
PDFs and page PNGs are in `/tmp/local-regression-artifacts`. These synthetic
reports are explicitly labeled as fixtures, not live topic research. Generated
outputs and test databases are ignored and not committed.

Reviewed the actual diff for registry widening, extra repair calls, budget growth,
unintended changes and credential exposure. No provider, API route, database or
frontend implementation was otherwise changed. No automated failures remain.
Live-provider compatibility, factual entailment and native Windows execution
remain unverified. This scoped review is not a security certification.

## Files changed

| File | Purpose |
| --- | --- |
| `research_agent/core.py` | Safe multi-source batching, exact metadata accounting, bounded repair allocation, shrinking evidence and no unchanged retries |
| `research_agent/context.py` | Share the existing minimum input size with recovery |
| `tests/test_citations.py` | Seven explicit-budget valid/invalid/repair regressions |
| `tests/test_context_pipeline.py` | Recovery, strict batch registry and repair restart regressions; split test at two budgets |
| `tests/test_api.py` | Preserve exact exhaustion/export assertions at both budgets |
| `README.md` | Link current results and distinguish historical/live verification |
| `docs/local-regressions.md` | Record reproduction, root causes, results and remaining limitations |

## Verification commands

From the Linux repository root:

```bash
LLM_PROVIDER=openai_compatible .venv/bin/python -m pytest -q tests/test_citations.py tests/test_context_pipeline.py tests/test_api.py::test_exhausted_context_recovery_is_failed_and_cannot_export
.venv/bin/python -m pytest -q
LLM_PROVIDER=openai_compatible .venv/bin/python -m pytest -q
(cd frontend && npm test)
(cd frontend && npm run build)
(cd frontend && LLM_PROVIDER=openai_compatible PYTHON="$PWD/../.venv/bin/python" CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium npm run test:e2e)
git diff --check
git diff origin/main...codex/fix-local-regressions
```

Use the installed Chromium path or Playwright's browser if `/usr/bin/chromium` is
unavailable. Final logs are `/tmp/local-python-default-final.log`,
`/tmp/local-python-hosted-final.log`, `/tmp/local-focused-final.log`,
`/tmp/local-frontend-final.log`, `/tmp/local-build-final.log` and
`/tmp/local-browser-final.log`. Before-fix failures are preserved in
`/tmp/local-full-hosted-before.log` and `/tmp/local-new-regressions-before.log`.

For the Windows checkout, fetch and select the review branch without discarding
local changes, then run the original command:

```powershell
git fetch origin
git switch codex/fix-local-regressions
.\.venv\Scripts\python.exe -m pytest -q
```

This task commits and publishes a separate branch for review. It does not
force-push, rewrite shared history, merge into `main` or deploy the application.
