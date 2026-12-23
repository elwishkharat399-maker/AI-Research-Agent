# Follow-up evidence retrieval — verified engineering fix

This note describes the 12 October 2026 follow-up fix layered on the existing
uncommitted evidence-quality upgrade. The original transferable patch and prior
work are preserved. No commit, push, merge, reset, rebase or patch reapplication
was performed. Branch: `codex/final-polish`; HEAD remains
`4968dd7427941f0c56ec0a9dec3ff6275ac45d9d`.

## Confirmed causes and pipeline trace

The reported session ID was queried in the configured application database and
workspace databases using read-only SQLite connections. It is absent here.
Consequently, this work cannot identify the exact contents of that remote/local
installation's stored Frontiers source or certify the cause of that particular
saved response. The following implementation defects were reproduced with
deterministic fixtures using the exact reported question:

1. **Collection and storage discarded later text.** `Agent.run` and PDF extraction
   stored only the first 16,000 characters. A paper's limitations section can occur
   after that position. Source text is now retained up to a bounded 128,000 UTF-8
   bytes with an explicit `content_truncated` flag. Older records are not rewritten.
2. **Follow-up retrieval imposed the same cutoff and split quotations.** The old
   `retrieve` scanned only the first 16,000 characters in overlapping 1,400-character
   slices, then clipped those slices again to fit context. A complete 1,986-character
   statement was absent even when the overall prompt had room. Follow-ups now use
   complete paragraphs or complete sentence groups and original character offsets;
   oversized complete passages are excluded with diagnostics, rather than clipped.
3. **Ranking mixed unrelated context into the query.** `Agent.answer` concatenated
   topic, chat history and question. It did not resolve the cited study before
   retrieval. It now resolves current-session IDs, URLs, dated study descriptions,
   exact titles, and descriptions connected to existing report citations. Report
   prose helps locate a registry record; it never becomes supporting evidence.
4. **The validator accepted a single sentence only.** The exact requested complete
   paragraph contained two adjacent sentences and failed despite being fully
   present in source and prompt. Grounding now accepts contiguous complete original
   passages. Complete-passage requests also reject selecting only the first sentence
   and omitting its following qualifiers. Explicit single-sentence requests retain
   the existing complete-statement guard.
5. **There was no source refresh or diagnostic explanation.** A model abstention was
   accepted and returned verbatim without tracing available records, selected chunks
   or missing original text. A resolved source can now be refreshed through the
   existing web-search/raw-content adapter, and the decision is returned with safe
   diagnostics. Search summaries cannot fulfill original-source quotation requests.
6. **Untrusted report/history context crowded a resolved source.** A 4K regression
   showed a complete passage excluded because report and history took half the
   remaining space. Resolved-source follow-ups now allocate only one twelfth to
   each; generic follow-ups retain the existing quarter allocations. Model input
   limits remain enforced. Named PDFs retain all matching page records instead
   of resolving their shared filename to only the first page.

The frontend request was correct: `Chat.jsx` sends `session_id` and `question` to
`POST /api/chat` through `services/api.js`. Pydantic trims/validates the question.
`ResearchService.chat` claims only that session, reconstructs its `Source` records
from the stored report or PDF registry, and passes report/topic/history to the
agent. It now also preserves the session's depth/domain configuration and returns
the diagnostics. The API and frontend retain diagnostics for a rejected quotation
without appending a failed chat to history. Successful messages and diagnostics
survive session reloads. Streamlit uses the same corrected `Agent.answer` path.

## Retrieval, grounding and recovery behavior

- Resolution uses only the current registry. An explicitly requested foreign URL,
  unknown source ID, or mismatched URL/ID cannot trigger a fetch from another session.
- The original question and source section headings drive TF-IDF ranking. Limited
  forecast/limitations vocabulary expansion is recorded. Positive scores rank
  candidates; they do not prove semantic support. There is no separate neural
  reranker or automatic factual-truth judge.
- Heading-only units are excluded as evidence. A standalone `Limitations` heading
  helps locate its following paragraph and is exposed as source framing. The
  heading cannot substitute for the supporting passage.
- The existing answerability instruction remains: the model must abstain if the
  passages do not answer. Every accepted substantive answer still matches complete
  original source text actually supplied to the model, with citations bound to the
  registry. Altered qualifiers, unknown citations, wrong URLs and unavailable text
  remain rejected. Normalization permits whitespace, initial case and an optional
  final full stop; case-sensitive units and meaningful punctuation are preserved.
- For a resolved source with missing/summary/unrecorded-provenance text, or after
  a model abstention, one refresh cycle can inspect at most two registered web URLs.
  Each request has at most a 20-second timeout bounded by the remaining agent time.
  The adapter uses the existing Tavily search endpoint with `include_raw_content`;
  it selects the richest raw-content result with the same canonical URL. It neither
  substitutes another URL nor invokes a new provider or treats a URL as evidence.
- Refreshed content remains local to the answer. Stored report/source records and
  citation IDs are preserved. A future follow-up may need to refresh again; this
  change does not introduce a persistent full-page cache or a database migration.
- There is one grounding repair allowance shared across refresh recovery, with at
  most three answer-generation stages. Existing provider/context retry bounds,
  model-call limits and time budgets remain in effect.
- Requested URLs are supplied from the registry after grounding. A provider's
  separate `Source URL:` line is accepted only if it matches its cited source; it
  is removed before grounding and cannot become supporting evidence.
- Offline demo answers now retain the complete retrieved unit, including adjacent
  qualifiers, and continue to carry the offline-demo label.

Open **Retrieval diagnostics** in the chat to inspect:

- `available_sources`: IDs, locations, kind, stored byte count, provenance,
  truncation flag and whether the source is cited in the report body.
- `resolved_source_ids` / `resolution`: source lookup and ambiguity.
- `fetches`: refreshed/unavailable/summary-only/empty/mismatched/failed status,
  bounded content size and safe failure classification where available.
- `retrieval`: candidate counts; heading-only, truncated-tail, zero-score and
  budget exclusions; selected chunk IDs, source IDs, URLs, offsets, sections and
  lexical relevance scores.
- `attempts`, `decision`, `validation_error` where applicable, model-call count
  and context reductions.

Diagnostics do not contain the question, conversation history, source-body text,
API keys, raw HTTP bodies or exception messages. Credential-bearing URL metadata
is redacted there. The existing separate **Retrieved evidence** control intentionally
shows the bounded passages actually supplied to the model.

## Changed files in this task

| File | Purpose |
| --- | --- |
| `research_agent/core.py` | Bounded source storage, follow-up resolution/refresh, generation/recovery bounds and diagnostics. |
| `research_agent/followup.py` (new) | Source resolution, paragraph/sentence spans, section-aware ranking, safe diagnostics and URL-metadata validation. |
| `research_agent/grounding.py` | Validate contiguous original passages and preserve complete-passage qualifiers. |
| `research_agent/tools.py` | Refresh a registered URL through existing raw-content search; keep complete demo quotations. |
| `backend/services/research.py` | Preserve session depth/domains and return/persist answer diagnostics. |
| `backend/main.py` | Include safe diagnostics on grounding-error responses while retaining HTTP 400 semantics. |
| `frontend/src/components/Chat.jsx` | Optional diagnostics expanders for successful/insufficient and rejected answers. |
| `frontend/src/services/api.js` | Retain diagnostics on API errors. |
| `frontend/src/types/contracts.js` | Document optional truncation metadata. |
| `tests/test_followup_retrieval.py` (new) | 32 deterministic Python cases, including exact-question, refresh, guard, budget, API, isolation, multi-page PDF and URL regressions. |
| `frontend/src/services/api.test.js` | One regression for error-diagnostic preservation. |
| `frontend/e2e/followup.spec.js` (new) | Two browser cases using real agent retrieval/grounding and mocked model/network responses. |
| This document | Trace, root causes, recovery boundaries, verification and manual procedure. |

The remaining pre-existing evidence-quality files were not changed by this task.
The original patch SHA-256 remains
`3b8162183a772bb6f407beacea0cfbf5470436b262a3f2f4a59b630e5eb48e1c`.

## Test evidence

Baseline focused suite: **72 passed, 1 warning**. The initial new reproducer had
**13 failed, 1 passed** against the old implementation. Later red checks separately
demonstrated omitted qualifiers, a heading separated from its paragraph, duplicate
summary/raw-content results, and partial demo quotations; each was corrected.
An intermediate diagnostics implementation error (`urlencode` given a generator)
was caught by the focused run and corrected before final verification.

Final verified results:

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest -q tests/test_followup_retrieval.py tests/test_grounding.py tests/test_api.py tests/test_context_pipeline.py tests/test_agent.py` | **114 passed, 0 failed, 1 warning**, 6.78 s |
| `.venv/bin/python -m pytest -q` | **235 passed, 0 failed, 1 warning**, 7.11 s |
| `cd frontend && npm test` | **8 passed, 0 failed, 0 skipped** |
| `cd frontend && npm run build` | **Passed**, 1,861 modules, 6.89 s |
| `cd frontend && PYTHON=/workspace/ai-research-agent/.venv/bin/python CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium npm run test:e2e` | **19 passed, 0 failed**, reported 1.3 minutes |
| `git diff --check` and whitespace checks for new files | **Passed** |

The complete new retrieval suite also passed under `LLM_CONTEXT_TOKENS=4096` and
`LLM_OUTPUT_TOKENS=512`: **32 passed, 0 failed, 1 warning**, 3.05 s.
The long-passage test double declares its own deterministic
context budget; the separate oversized-passage test explicitly exercises 4K
exclusion instead of weakening the guard.

The warning is the existing Starlette/httpx TestClient deprecation. No assertions
or tests were removed or weakened. Automated external calls are mocked; no paid
model/search calls were made. Existing PDF/RAG, exports, saved history, report
sections, provider failures, context recovery and session isolation pass their
current regression suites. Windows-native execution was not performed.

## Manual reproduction using the exact question

1. Run the updated backend/frontend in the installation containing your saved
   session. Open `/research/<your-session-id>`, or generate the
   university-learning report again using your configured providers. These changes
   are local and uncommitted; they are not available through a GitHub pull yet.
2. Confirm the current evidence library includes the registered source URL:
   `https://www.frontiersin.org/journals/psychology/articles/10.3389/fpsyg.2026.1848745/full`.
3. Submit exactly:

   > What limitations does the cited 2026 meta-analysis report about the effects of generative AI on university students' learning outcomes? Quote the complete supporting passage from the retrieved source, preserving the original qualifiers, and provide the source URL.

4. If original supporting text is available and the model answers from it, expect
   its complete unchanged passage, the current source ID, and the registered URL.
   Inspect **Retrieved evidence** and **Retrieval diagnostics**; verify the source
   resolution, original offsets/sections and any refresh status. A valid quotation
   is attribution to retrieved text, not independent scientific verification.
5. If only a summary, a missing record, unavailable source content, a fetch failure,
   an oversized passage or a model abstention remains, expect a precise available
   explanation and diagnostics. Use the actual `[S#]` or exact URL from the library
   to remove source ambiguity. Check live-provider configuration/access if refresh
   failed. Alternatively open the publisher page or start a new PDF workspace,
   upload an accessible text PDF and ask a document question there; completed
   report sessions retain their existing upload restrictions.

## Remaining independent-verification limitations

The original session is absent in this workspace. A public GET to the exact
Frontiers URL failed at the configured proxy with **403 Forbidden**; no original
publisher content was retrieved. Live model/search-provider replay and the actual
paper's limitations therefore remain **unverified**. The test passages using that
URL are explicitly synthetic and make no claims about the real article.

Search raw content is not guaranteed to contain the full page or every limitation.
Storage is capped at 128,000 UTF-8 bytes per source; incomplete tail units cannot
be quoted as complete passages. Complete paragraphs that exceed context are not
partially quoted. Ambiguous source descriptions require a source ID/URL for reliable
selection. Retrieved wording is not proof of semantic support, population validity,
causality or factual truth; the model's answerability decision can still abstain
despite useful evidence. These limits are surfaced rather than bypassed.
