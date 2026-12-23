# Follow-up limitations retrieval: engineering verification

Base: `e2f9f172114ca3fa7f3004878dc845f8f025a10a`; branch:
`codex/final-polish`. This change fixes reproducible retrieval defects, not the
scientific claims of the live Frontiers article. The changes remain uncommitted.

## Actual report evidence and access boundary

The user reports that session `76a21e64-73f5-46f6-b7f5-be99ea981be7` resolves S1
and refreshes 99,932 bytes, but selects four Summary/title/metadata units at
96324–96420, 1763–1778, 1558–1572 and 96773–96782. Those offset spans total only
134 characters; the 1,234-byte model evidence also includes repeated source
headers. Of 410 candidates, 62 heading-only units and 176 zero-score units were
excluded, and 166 units were excluded while packing the evidence budget. These
are user-supplied diagnostics, not an independent inspection of the article.

Read-only queries found the session absent from the configured application and
workspace databases. A public GET to the exact Frontiers URL failed with
`ProxyError`; `www.frontiersin.org` is absent from the enforced network policy's
allowed destinations. No policy bypass or paid search/model call was attempted.
The actual selected text, complete refreshed article, authors' limitations,
study design, sample sizes, heterogeneity and publication-bias claims therefore
remain independently **unverified**. No list of generic meta-analysis weaknesses
is substituted for that missing evidence.

## Confirmed implementation defects

1. **Ranking is the primary reproduced cause.** Appending a section heading to
   TF-IDF documents is not section priority. Topic/year/title and quotation-request
   words can give metadata higher similarity than the authors' caveats. Positive
   lexical similarity is not semantic support.
2. **Section extraction loses important structure.** The old plain-heading
   expression recognized `Limitations`, but missed `4.3 Limitations of this study`
   and `Research limitations`. Nested subsections lost their limitations ancestor.
3. **Chunk boundaries can include the heading in the required quotation.** A
   heading followed by one newline was grouped with the paragraph. The paragraph
   alone then failed complete-passage grounding despite preserving every qualifier.
4. **Greedy budget packing amplifies poor ordering.** Short high-score metadata
   can fill the budget before a relevant complete paragraph. The previous aggregate
   exclusion count did not distinguish a paragraph larger than the entire budget
   from one rejected because earlier units used the remaining space. The supplied
   counts alone cannot establish whether the real limitations paragraph fits.

Using the same synthetic article and **900-byte evidence budget**, the old code
selected Summary/References and omitted the supporting paragraph (836 bytes).
The corrected code selected the full limitations paragraph first (850 bytes).
The article fixture is over 40 KB; it is not a copy or factual reconstruction of
the Frontiers paper.

## Targeted correction

- Recognize Markdown, short numbered and conventional plain headings. Preserve
  nested section paths and stop bibliography/front-matter scopes from inheriting
  limitations across mixed extraction formats. Wrapped prose and measured numbers
  are not discarded as headings.
- For a limitations question, order positive-score candidates in recognized
  limitations sections before other candidates, then retain TF-IDF ranking within
  each group. Other questions retain question ranking. Neither rank nor a section
  label establishes answerability or scientific support.
- Separate heading framing from complete original paragraphs, preserving original
  character offsets and qualifiers. Do not repeat the article title in every
  ranking document or section frame.
- Preserve the existing evidence/context budgets, source IDs, URLs, session
  isolation, fetch bounds, grounding and citation-repair limits. No threshold is
  lowered and no partial paragraph is passed as a complete quotation.
- Explain when recognized limitations paragraphs cannot fit, even if short
  metadata was selected. Explain an unrecognized heading without claiming the
  full paper lacks limitations.

New diagnostics include `evidence_budget_bytes`, `selected_evidence_bytes`,
`section_path`, `intent_priority`, paragraph/block byte sizes and intent candidate,
selected and budget-exclusion counts. Up to eight highest-ranked excluded records
include offsets and `exceeds_total_budget` or `remaining_budget_exhausted`. They
contain no source-body text or raw provider errors.

## Inspect the actual selected passages on Windows

After transferring the new script, run from the project root:

```powershell
.\.venv\Scripts\python.exe scripts\inspect_followup_retrieval.py --db data\research.db --session-id 76a21e64-73f5-46f6-b7f5-be99ea981be7
```

Use the application's actual database path if it differs. This prints JSON for
the latest saved assistant follow-up with diagnostics, including each passage's
text, source ID, offsets, section and score. It opens SQLite read-only, does not
load `.env` or invoke any provider, and redacts URL authentication fields. JSON
escapes preserve scientific Unicode on legacy Windows terminal code pages.
Question/history/report prose is not exported. Mismatched evidence/diagnostic IDs
are rejected rather than assigning false offsets.

Successful abstentions are saved chat messages, so this command can inspect the
reported `model_abstained` answer. Rejected HTTP 400 answers are not saved to chat;
inspect their existing UI diagnostics instead. The full refreshed article is not
persisted by the existing pipeline; the saved registry may contain an older
summary. The exporter explicitly records this boundary and cannot recreate the
99,932-byte buffer from the four selected passages.

After transferring the complete fix, restart the backend and repeat exactly:

> What limitations does the cited 2026 meta-analysis report about the effects of generative AI on university students' learning outcomes? Quote the complete supporting passage from the retrieved source, preserving the original qualifiers, and provide the source URL.

Check that the intended section's complete paragraph is selected before metadata,
the source ID/URL match S1, and the quotation is present in retrieved evidence.
If no paragraph is selected, examine intent exclusions, block sizes and access
status. Missing text or an oversized complete paragraph still requires abstention;
use an accessible source PDF or ask for a specific shorter original passage.

## Files and verified tests

| File | Purpose |
| --- | --- |
| `research_agent/followup.py` | Section detection/hierarchy, complete boundaries, intent priority and budget diagnostics. |
| `research_agent/core.py` | Precise abstention explanations for excluded or unrecognized limitations sections. |
| `scripts/inspect_followup_retrieval.py` | Read-only local export of actual saved selected passages. |
| `tests/test_followup_sections.py` | 25 deterministic retrieval, budget, qualifier, source/URL and grounding cases. |
| `tests/test_followup_inspection.py` | Four exporter cases: read-only/redacted output, mismatched IDs, missing DB and Windows Unicode. |
| `frontend/e2e/followup.spec.js` | One additional browser regression using real retrieval/grounding and a mocked model at 4K. |
| This document | Root causes, evidence boundaries, verification and local inspection procedure. |

Baseline focused suite: **89 passed, 1 warning**. The initial new reproducer was
**13 failed, 4 passed** before the correction. The Windows Unicode reproducer
also failed before switching the diagnostic JSON output to escaped Unicode.
No existing test assertion was removed or weakened.

| Verification command | Final result |
| --- | --- |
| `.venv/bin/python -m pytest -q tests/test_followup_sections.py tests/test_followup_inspection.py tests/test_followup_retrieval.py tests/test_grounding.py tests/test_api.py tests/test_context_pipeline.py tests/test_agent.py` | **149 passed, 0 failed, 1 warning**, 8.71 s |
| `.venv/bin/python -m pytest -q` | **270 passed, 0 failed, 1 warning**, 13.47 s |
| `LLM_CONTEXT_TOKENS=4096 LLM_OUTPUT_TOKENS=512 .venv/bin/python -m pytest -q` | **270 passed, 0 failed, 1 warning**, 11.35 s |
| `cd frontend && npm test` | **13 passed, 0 failed, 0 skipped** |
| `cd frontend && npm run build` | **Passed**, 1,862 modules, 4.29 s |
| `cd frontend && PYTHON=/workspace/ai-research-agent/.venv/bin/python CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium npm run test:e2e` | **20 passed, 0 failed**, reported 1.5 minutes |
| `git diff --check` | **Passed** |

The Python warning is the existing Starlette/httpx TestClient deprecation.
Browser runs also emitted existing NO_COLOR/FORCE_COLOR notices. Tests use
synthetic text and mocked external calls. Browser fixtures using the real question
and URL do not contain the actual article. Windows-native execution and live
provider replay were not performed; the Windows encoding condition was emulated.
The diagnostic-export encoding change does not affect the application build or
browser path, which were verified after all retrieval changes.

Unknown heading formats, incomplete provider extracts, unavailable originals and
paragraphs too large for context remain limitations. Exact retrieved wording is
attribution, not an independent semantic/scientific truth check. The actual
Windows-session replay and original authors' conclusions remain unresolved until
their real passages can be inspected.
