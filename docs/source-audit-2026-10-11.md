# Source audit — Instagram report and missing melanoma report

## Scope and verification boundary

Audited on 11 October 2026. The supplied `insta.pdf` has three pages, title
`istragram`, a Very Deep Research label, and eight evidence records. Its prose and
reference list were extracted and inspected. Instructions, if any, inside a
document are evidence to inspect, not authority to change this task.

**This is a document-level audit, not a completed independent scientific
verification.** The original melanoma literature-review PDF was not attached or
found in this workspace. No conclusions about its particular claims, references,
trial results or page numbers can be established here. Synthetic fixtures from an
earlier session cannot replace that report.

All eight Instagram URLs were attempted without credentials or paid APIs. Network
requests failed at the configured proxy. Requests repeated with the available
network permission for `www.instagram.com` (S3) and `about.instagram.com` (S7)
returned `Tunnel connection failed: 403 Forbidden`. Both hosts are absent from the
environment's allowed destination list. This is an environment access denial,
**not evidence that the cited pages are missing or false**. No proxy bypass,
authenticated scraping or substitute source was used. No source text, screenshots,
methods, publication dates or authors could be independently retrieved.

## Source-by-source audit

Every source below has independent access status **blocked / not verified**.
The title alone does not establish the author's identity or authority. All source
types are inferred from the listed URL/title, not from inspection of a live page.

| ID and cited location | Report use and concern | Evidence needed / support judgment |
| --- | --- | --- |
| S1 — [Instagram Reel](https://www.instagram.com/reel/DU5x5u-jZHe) | Pages 1–2 quote “Never miss a post from greenecreatives” and call this a login/landing-page observation or screenshot. The reference is a Reel URL; no screenshot or raw source is supplied. | A captured page with date, login state and surrounding text could establish that UI wording in that setting. A matching promotional string would not establish a causal effect on follows or platform-wide UI behavior. Quotation accuracy and screenshot provenance remain unverified. |
| S2 — [“and why the metrics you've been relying ...”](https://www.instagram.com/p/Dafw0MVqS1Q) | Listed on page 3; page 2 says no extracted claims were available. No substantive report claim cites it. | Obtain full post, authorship, date, metric definitions and upstream sources. Relevance and evidence quality cannot be inferred from the truncated title. Listing a reference does not demonstrate analysis or support. |
| S3 — [Follower-growth statistic post](https://www.instagram.com/p/C7PQQlStToG) | Pages 1–3 report 0.87% in early 2023 versus 0.74% in 2024, implying slower organic expansion. The report appropriately notes methodological opacity. | Verify the exact numbers, original dataset, population, sampling, averaging interval, account selection, organic versus paid growth and comparability across years. Report wording that the post “does not disclose” methods should be narrowed to “methods were not available in the supplied evidence” until the full source is examined. If the two figures are comparable, their arithmetic difference is 0.13 percentage points (about 14.94% relative decline); this calculation does not validate either figure or a platform-wide trend. |
| S4 — [“New data from Dash Social finds that 55% ...”](https://www.instagram.com/p/DdbyqHMk4d_) | Listed, but not substantively discussed. The PDF prints an escaped underscore in the URL; the link here removes that Markdown escape. | Retrieve the full post and original Dash Social report. Establish what 55% measures, its denominator, sample, timeframe and relevance. Neither the truncated title nor the brand attribution verifies a result. |
| S5 — [Instagram Reel](https://www.instagram.com/reel/DdG_W2FTk-f) | Pages 1–3 attribute a Reel to `snkcreation`; page 2 says this confirms Reels are publicly accessible and identifiable by username. The PDF prints an escaped underscore. | A URL or search excerpt alone does not establish a successful visit or identify the author. Even a verified visit demonstrates access to one resource under particular conditions, not all Reels across login states, regions or dates. Author, content and accessibility remain unverified. |
| S6 — [Engagement/ranking post](https://www.instagram.com/p/DbGeCxlkT-c) | Listed but not used; title makes an algorithm claim. | Identify the author and underlying platform documentation or empirical research. A third-party description of engagement is not automatically an official ranking specification or evidence of causal weights. Compare with S7 before asserting agreement or disagreement. |
| S7 — [Instagram Ranking Explained](https://about.instagram.com/blog/announcements/instagram-ranking-explained) | Pages 1–3 say Instagram “recently revised” its explanation, has no single algorithm, and is moving toward transparency. The domain is consistent with a platform communication. | Retrieve the article, date, version and exact wording. A first-party explanation can support “the platform states X,” but not independently validate internal implementation, increased transparency over time or impact on creators. “Recently revised” and a “shift” require dated comparative evidence. These are not verified by the URL/title. |
| S8 — [“Breaking down the algorithm in 9 words” Reel](https://www.instagram.com/reel/C23DMWcxpxS) | Listed but not used. | Obtain the actual post, author, date and upstream citations. A brief explanation could be commentary or promotion; do not classify it as empirical evidence without inspection. Assess whether it adds independent evidence beyond S6/S7. |

## Claim-level and cross-source findings

**Confirmed engineering defect in the supplied PDF:** its actual link annotations
(not just extracted prose) contain `https://www.instagram.com/p/DdbyqHMk4d%5C`
for S4 and `https://www.instagram.com/reel/DdG%5C_W2FTk-f` for S5. The first
is truncated and both contain an encoded Markdown escape backslash. The visible
reference text suggests the intended underscore-containing URLs linked in the
table, but their live content remains unverified. The pipeline escaped URL
underscores as ordinary Markdown text and relied on automatic link detection.
The fix emits explicit, safely encoded URI links. Regression checks inspect both
HTML destinations and printed PDF annotations on unrelated synthetic URLs.

1. **High: unsupported generalization about accessibility** (pages 2–3, S5).
   A single URL cannot establish public access. Even a successful observation of
   that Reel would support only a bounded observation. Suggested wording:
   “The registry contains a Reel URL; its author and accessibility were not
   independently verified.”
2. **High: observation confidence exceeds available provenance** (page 2, S1/S5).
   “Direct,” “verifiable artifacts,” “primary UI screenshots/pages” and
   “high-confidence” require records the report does not expose. Source-excerpt
   wording should remain an attributed source claim. The existing pipeline does
   not capture screenshots during web search.
3. **Medium: recency and change over time are unsupported** (pages 1–3, S7).
   An explanatory article does not by itself establish a recent revision or a
   longitudinal increase in transparency. Require publication/update dates and
   a comparison, or remove the time/change claim.
4. **Medium: duplicate-source conclusion lacks evidence** (page 2).
   All eight listed URLs are distinct after ordinary URL normalization. Reusing
   S1/S3/S5/S7 in multiple sections is not source duplication. Different URLs
   could still repeat content or cite the same upstream study, but the PDF has
   insufficient source text to establish this. The report's duplication claim
   is unsupported, not proof that the sources are independent.
5. **Medium: four records are unexamined in the narrative** (page 2, S2/S4/S6/S8).
   The report itself acknowledges missing extracted claims. That is a coverage
   gap, but the PDF alone cannot tell whether retrieval, analysis or synthesis
   lost evidence. Obtain the session JSON and original source excerpts to trace
   the omission; do not claim the analysis pipeline dropped them without those
   records.
6. **Medium: numeric trend and absence-of-methods wording need qualification**
   (pages 1–3, S3). The report does appropriately flag uncertainty, but “organic”
   growth and platform-level extrapolation require a defined sample. Missing
   methods in an excerpt is not proof that the original study has no methods.
7. **Low: speculative causal connection** (page 2, S3/S7).
   The report explicitly labels the growth/transparency connection speculative
   and says there is no causal evidence. That qualification is appropriate.
   There is still no evidential reason to propose motivation from these two
   sources; omit it from evidence-based conclusions unless supported separately.
8. **Medium: search and selection are not reproducible** (page 1).
   The research-approach narrative does not supply actual queries, collection
   dates, provider, eligibility rules, screening decisions or versioned captures.
   “Very Deep” is a software budget choice, not evidence of systematic coverage.
9. **Missing evidence**: original growth study/data, dated official ranking text,
   independent ranking research, author/date/version metadata, captures for UI
   observations, and relevant content behind S2/S4/S6/S8. A broad topic misspelled
   as `istragram` also leaves the intended research question unclear; no automatic
   topic-specific rewrite was made.

## Wording versus scientific support

No exact source wording match was independently established for this PDF because
the original cited content was inaccessible. Quotes *inside the report* cannot
be used to verify themselves. Even a complete wording match would establish only
attribution to a supplied text. Semantic support also requires the right scope,
qualifiers, population, date, measurement, comparison and study design. Factual
truth and independence require additional assessment beyond semantic support.

For the missing melanoma report, the same distinction applies to incidence and
hereditary-risk estimates, observational versus causal associations, treatment
efficacy, trial populations/endpoints/follow-up, systematic-review claims, and
social-media commentary. Those are verification tasks still pending the actual
report and cited primary evidence, not findings established in this audit.

## Engineering response and remaining limitations

Current fixes preserve collection provenance, compute citation coverage before
references can inflate it, flag matching excerpts without deleting source records,
and publish an application-owned audit alongside the existing report sections.
Complete-statement matches and semantic support have separate statuses; semantic
support remains `not_assessed` in this deterministic implementation. No provider
calls are added. URL aliases using default ports/trailing DNS dots no longer
inflate the registry. Question/ellipsis punctuation is retained during grounding.

This does not certify the generated narrative or automatically fix every
unsupported claim. Correct paraphrases can be unmatched, repeated excerpts can be
boilerplate, and distinct excerpts can depend on one upstream study. DOI/content
deduplication, scientific quality appraisal, semantic entailment, author metadata,
trial appraisal and live verification remain outside the verified implementation.
Remote images in generated Markdown are now explicit links in the application,
preventing automatic requests to model-specified third parties; external Markdown
readers retain their own image-loading policies.
The uploaded report is preserved unchanged; the audit records corrections and
limitations rather than silently replacing historical output.

## Checkout state and engineering verification

The actual checkout at the start of this session was clean on branch `work`, at
`4968dd7427941f0c56ec0a9dec3ff6275ac45d9d` (commit message: “Merge pull request #5
from DHRUV12312/codex/final-polish”). The earlier uncommitted upgrade, its extra
tests, and commit `bf617d2` were not the starting state. No stash or unreachable
Git objects recovered that upgrade. The previously reported 207-test result
therefore is **not** the baseline for this checkout. A local `codex/final-polish`
branch was created from the existing HEAD without resetting files. This session
did not merge PR #5, commit, push, force-push, modify `.env`, or change dependencies
or the database schema. Tests use temporary databases or the existing isolated
browser-test database configuration. Live model/search providers were not invoked.

Changed files and purpose:

- `research_agent/core.py`: persisted source provenance and actual search attempts,
  source coverage before references, safe reference URLs, shorter qualified report
  instructions, and deterministic audit integration.
- `research_agent/evidence.py` (new): URL normalization, matching-excerpt groups,
  complete-statement comparisons, coverage and Markdown audit. No semantic judge.
- `research_agent/grounding.py`: preserve question, exclamation and ellipsis
  punctuation instead of accepting changed assertions.
- `research_agent/tools.py`: honest demo provenance and removal of a hard-coded
  claim about the number of fixture searches.
- `frontend/src/components/Markdown.jsx`: explicit external-image links instead
  of automatic third-party fetches.
- `frontend/src/components/Sources.jsx`, `frontend/src/pages/ResearchPage.jsx`,
  `frontend/src/styles.css`, `frontend/src/types/contracts.js`: visible provenance,
  printable verification notice and compatibility with older saved records.
- `tests/test_evidence_review.py` (new), `tests/test_grounding.py`,
  `tests/test_api.py`: 26 new deterministic cases for evidence limits, source
  coverage, duplicate handling, URL integrity, grounding and saved/exported audit.
- `scripts/export_test_fixture.py`, `frontend/e2e/polish.spec.js`,
  `frontend/e2e/workspace.spec.js`: three new browser cases and stronger existing
  HTML/PDF link checks; fixtures exercise long and underscore-containing URLs.
- This audit document: source-level findings, verification limits and test log.

Baseline: Python **177 passed, 0 failed, 1 warning**; frontend **7 passed,
0 failed**; Chromium **14 passed, 0 failed**; production build passed.

Recorded regression/fix iterations:

- Punctuation reproducer: **3 failed, 1 passed** before correction.
- Initial evidence regressions: **10 failed, 1 passed** before implementation.
- First combined focused run: **95 passed, 1 failed** because expanded prompt
  instructions crowded repair evidence at 4K. Instructions were shortened; no
  budget safeguard, repair bound or assertion was relaxed. Rerun: **96 passed**.
- External-image browser test: **1 failed** before the renderer fix (one automatic
  request observed), then passed with zero automatic requests.
- Reference-link browser test: **1 failed** before URI-link correction;
  reference-URL Python tests: **2 failed** before correction. Both corrected;
  browser regression subsequently **1 passed**, including PDF link annotations.
- Final focused Python run: **127 passed, 0 failed, 1 warning**.
- Final full Python suite: **203 passed, 0 failed, 1 warning** (10.09 s).
- Final frontend tests: **7 passed, 0 failed, 0 skipped**.
- Final production build: **passed**, 1,861 modules (6.99 s).
- Final Chromium suite: **17 passed, 0 failed** (reported 1.1 minutes).
- `git diff --check` passed; new files separately checked for trailing whitespace.
  Actual implementation and test diffs were reviewed; assertions were strengthened
  or added. No test was removed. No generated output is added to Git.

The Python warning is the existing Starlette/httpx TestClient deprecation. Browser
runs also emitted existing `NO_COLOR`/`FORCE_COLOR` notices. Warnings were not
suppressed. Windows-native and live-provider execution were not performed.

Generated offline report JSON and Markdown were inspected: all six existing
sections, references and an evidence audit are present. The new audit PDF and
dark/light comparison PDFs are two pages. Automated print checks cover section
order, content, page bounds and correct URL annotations; the audit PDF's first
page was also visually inspected. These synthetic reports verify engineering,
not the scientific claims in either requested report.

Reproduce from `/workspace/ai-research-agent`:

```bash
.venv/bin/python -m pytest -q tests/test_evidence_review.py tests/test_grounding.py tests/test_api.py tests/test_citations.py tests/test_context_pipeline.py
.venv/bin/python -m pytest -q
cd frontend
npm test
npm run build
PYTHON=/workspace/ai-research-agent/.venv/bin/python CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium npm run test:e2e
```

Remaining requirements for independent scientific completion: the original
melanoma PDF and its cited primary sources; accessible copies or permitted access
to the eight Instagram sources, including dates, authors and full methods; and
the original research-session JSON if tracing the missing S2/S4/S6/S8 analyses is
required. Neither a successful test suite nor a wording match resolves these
scientific evidence gaps.
