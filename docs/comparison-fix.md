# Source comparison fix — 24 October 2026

## What failed

In the reported Live session, `compare 1,2` resolved no source IDs and selected no evidence. `Compare these two sources` was ambiguous among eight sources and its lexical fallback selected page navigation. The explicit `Compare S1 and S2 on their game-engine recommendations.` reached the quotation validator, where a generated comparison could not satisfy the rule that each substantive paragraph be a complete passage from every source it cited.

## Changes

- `research_agent/followup.py`: recognizes narrowly scoped numbered comparison shorthand and case-insensitive S IDs, without interpreting years, measurements, or numbered report findings as sources. Comparison retrieval can exclude navigation-only fragments.
- `research_agent/comparison.py`: retrieves a separate, bounded allocation of complete relevant passages from each requested source. Each passage still passes the existing grounding validator. Displays source-specific evidence, preserves qualifiers, labels search summaries, and explains missing evidence or budget limits. Does not generate a free-form comparison verdict or claim the sources agree.
- `research_agent/core.py`: routes resolved source comparisons through the evidence-comparison path; ambiguous source requests ask for IDs. If the session has exactly two sources, the generic comparison suggestion can use those two. Refreshes only incomplete requested sources through the existing provider, at most two registered URLs; does not overwrite stored sources or reports.
- `tests/test_comparison.py`: regression coverage for shorthand, source identity, ambiguity, summaries, complete quotations, balanced budgets, irrelevant evidence, and API persistence.
- `frontend/e2e/comparison.spec.js`: real backend comparison from the existing UI, including persistence after reload. No UI implementation or styling changes.
- `pytest.ini`: limits default discovery to `tests`, so ZIP-extraction smoke-check copies under `tmp` are not collected as duplicate tests.
- `scripts/prepare_submission.py`: includes the new test configuration; all new modules and tests are included automatically.

The normal non-comparison follow-up path and its grounding validator are unchanged. The LLM/provider configuration, research workflow, and frontend remain unchanged. Evidence comparisons intentionally do not call the LLM to invent connective claims; their source excerpts are selected and validated directly. This is an evidence comparison, not an independently verified semantic synthesis.

## Verification

- Full Python suite: **303 passed**, one existing Starlette/httpx deprecation warning.
- Frontend unit tests: **13 passed**.
- Browser suite: **21 passed**, including the new connected comparison test.
- Frontend production build: **passed**.
- Both reported prompts replayed over HTTP against a temporary copy of the real session using the configured source provider: **200**, both S1 and S2 represented, diagnostics persisted. The provider returned only a search summary for S2, so it remained explicitly labelled as such.
- All **47 original sessions** compared before/after replay: unchanged. No reports, source registries, or conversation history in the original database were rewritten by the verification.
- The project backend was restarted on port 8000 after confirming no active research/chat jobs. It still uses the original `data/research.db`.

The first unrestricted pytest collection encountered duplicate test modules in earlier ZIP-extraction smoke-check folders. The `pytest.ini` change fixed collection; the complete rerun above passed. No test files or user data were deleted.

## Try it

Refresh the existing research page and submit `compare 1,2` or `Compare S1 and S2 on their game-engine recommendations.` The old failed messages remain in history; the new reply should have a Source comparison heading and separate S1/S2 sections. `Compare these two sources` asks which IDs you mean when more than two sources exist.

For a summary-only source, use its original text PDF in a new PDF workspace when an original-source quotation is required. The application must not pretend a search summary is a verified article passage.

## Submission

Run `.\.venv-local\Scripts\python.exe scripts\prepare_submission.py` from the project folder. Submit the newest timestamped ZIP under `submission`, not the root-level ZIP that contains local secrets/data. See `LOCAL_SUBMISSION.md` for installation and startup commands. Existing local `.env`, research history, backups, environments, dependencies, and build outputs are excluded from the clean archive.
