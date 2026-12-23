"""Session-source resolution and bounded, complete-passage retrieval.

Scores rank candidates; they never establish semantic support or answerability.
This module does not fetch URLs or invent source IDs.
"""
import re
from bisect import bisect_right
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from research_agent.context import byte_size
from research_agent.evidence import canonical_url

MAX_SOURCE_BYTES = 128000
SECTION_HEADING = re.compile(
    r'(?m)^[ \t]*(?:(?P<marks>#{1,6})[ \t]+(?P<markdown>[^\r\n]+)|'
    r'(?P<number>\d{1,2}(?:\.\d{1,2})*[.)]?)[ \t]+(?P<numbered>[^\r\n]{1,160})|'
    r'(?P<plain>(?:(?:Study|Research|Methodological)[ \t]+)?Limitations?'
    r'(?: of (?:this|the|our) (?:study|review|meta[ -]analysis)'
    r'| and (?:future (?:directions|research)|strengths|implications))?'
    r'|Strengths and limitations|Discussion|Conclusions?|Results|Methods|Forecasts'
    r'|Summary|Abstract|Introduction|References):?)'
    r'[ \t\r]*$', re.I)


def section_headings(text):
    """Recognize article structure without treating numbered prose as a heading."""
    headings, parents = [], []
    for match in SECTION_HEADING.finditer(text):
        label = (match.group('markdown') or match.group('numbered') or
                 text[match.start():match.end()]).strip().rstrip('# :')
        if not match.group('marks') and label.endswith(('.', '!', '?')):
            continue
        if match.group('number') and not label[:1].isupper() and not limitations_heading(label):
            continue
        # Plain/numbered headings are short structural lines, not paragraphs.
        if not match.group('marks') and len(label) > 160:
            continue
        level = (len(match.group('marks')) if match.group('marks') else
                 len(match.group('number').rstrip('.)').split('.')) if match.group('number') else 2)
        # Publisher extraction can mix numbered and Markdown heading levels.
        # Front matter/bibliography cannot inherit a previous limitations scope.
        if re.match(r'^(?:Summary|Abstract|References|Bibliography)\b', label, re.I):
            while parents and any(limitations_heading(value) for _, value in parents):
                parents.pop()
        while parents and parents[-1][0] >= level:
            parents.pop()
        path = [value for _, value in parents] + [label[:160]]
        raw = match.group()
        headings.append({'start': match.start() + len(raw) - len(raw.lstrip()),
                         'end': match.end() - (len(raw) - len(raw.rstrip())),
                         'label': label[:160], 'path': path})
        parents.append((level, label[:160]))
    return headings


def limitations_heading(label):
    label = re.sub(r'^\d+(?:\.\d+)*[.)]?[ \t]+', '', label)
    return bool(re.match(r'(?:(?:study|research|methodological)\s+)?limitations?\b'
                         r'|strengths\s+and\s+limitations?\b', label, re.I))


def section_context(path):
    # Do not repeat the paper's title in every ranking document or evidence
    # header. Preserve a limitations ancestor when its child has another name.
    for index, label in enumerate(path):
        if limitations_heading(label):
            return ' / '.join(path[index:])
    return path[-1] if path else ''


class FollowupGroundingError(ValueError):
    def __init__(self, message, diagnostics):
        super().__init__(message)
        self.diagnostics = diagnostics


def fetch_failure_reason(error):
    """Classify failures without copying exception messages or HTTP bodies."""
    for _ in range(3):
        if isinstance(error, TimeoutError) or 'timeout' in type(error).__name__.lower():
            return 'timeout'
        code = getattr(getattr(error, 'response', None), 'status_code', None)
        if isinstance(code, int):
            return 'provider_http_' + str(code)
        error = getattr(error, '__cause__', None)
        if error is None:
            break
    return 'provider_unavailable'


def exact_quote_requested(question):
    return bool(re.search(r'\b(quote|quotation|verbatim)\b', question, re.I))


def comparison_requested(question):
    return bool(re.search(r'\b(compare|comparison|contrast|differences?|similarities?|versus|vs)\b', question, re.I))


def numbered_comparison_ids(question):
    """Interpret source shorthand, not years, measurements or report findings."""
    if not comparison_requested(question):
        return set()
    number = r'[1-9]\d{0,2}'
    pair = rf'({number})\s*(?:,\s*|and\s+|&\s*|vs\.?\s+|versus\s+)({number})'
    match = re.fullmatch(rf'\s*(?:please\s+)?compare\s+(?:sources?\s+)?{pair}[?.!]?\s*', question, re.I)
    if not match:
        match = re.fullmatch(rf'\s*what\s+(?:is|are)\s+{pair}\s*[,;]?\s*compare\s+both[?.!]?\s*', question, re.I)
    if not match:
        match = re.search(rf'\bsources?\s+{pair}(?![\w.])', question, re.I)
    return {f'S{int(value)}' for value in match.groups()} if match else set()


def strip_url_metadata(answer, sources, extract_ids):
    """A registered URL can accompany a quotation, but is never evidence."""
    used = extract_ids(answer)
    known = {s.location for s in sources if s.id in used and s.kind == 'web'}
    blocks = []
    for block in re.split(r'\n\s*\n', answer):
        match = re.fullmatch(r'\s*(?:Source(?: URL)?|URL):\s*<?(https?://[^\s>]+)>?\s*', block, re.I)
        if match:
            if match.group(1) not in known:
                raise ValueError('The provided source URL does not match its cited session source.')
        else:
            blocks.append(block)
    return '\n\n'.join(blocks)


def diagnostic_location(source):
    """Keep URLs useful, omitting any credentials in legacy metadata."""
    if source.kind != 'web':
        return source.location[:240]
    try:
        url = urlsplit(source.location)
        host = url.hostname or ''
        if ':' in host:
            host = '[' + host + ']'
        if url.port is not None:
            host += ':' + str(url.port)
        query = urlencode([(key, value) for key, value in parse_qsl(url.query)
                           if not re.search(r'key|token|secret|password|credential|signature', key, re.I)])
        return urlunsplit((url.scheme, host, url.path, query, ''))
    except ValueError:
        return 'Invalid stored URL'


def resolve_sources(question, sources, report=''):
    known = {s.id: s for s in sources}
    ids = {value.upper() for value in re.findall(r'\bS\d+\b', question, re.I)}
    numbered = numbered_comparison_ids(question)
    ids.update(numbered)
    urls = re.findall(r'https?://[^\s<>]+', question)
    url_ids, unknown_urls = set(), []
    for value in urls:
        value = value.rstrip('.,;)]')
        try:
            matched = {s.id for s in sources if s.kind == 'web' and canonical_url(s.location) == canonical_url(value)}
        except (ValueError, AttributeError):
            matched = set()
        if not matched:
            unknown_urls.append(True)
        url_ids.update(matched)
    if ids - known.keys() or unknown_urls or (ids and urls and not ids <= url_ids):
        return [], 'source_not_in_session'
    if ids or urls:
        return [s.id for s in sources if s.id in (ids or url_ids)], ('numbered_sources' if numbered else 'citation_id') if ids else 'url'
    # Resolve bibliographic descriptions only when the stated year/type/title
    # actually match stored metadata. The report's prose is not source evidence.
    years = re.findall(r'\b(?:19|20)\d{2}\b', question)
    study = next((p for p in [r'meta[ -]analysis', r'systematic review', r'randomi[sz]ed trial']
                  if re.search(p, question, re.I)), None)
    if re.search(r'\b(cited|source|paper|study|article|meta.analysis)\b', question, re.I) and (years or study):
        matched = []
        for source in sources:
            metadata = source.title + ' ' + source.location
            description = metadata + (' ' + source.text[:2048] if source.kind == 'web' else '')
            if all(year in metadata for year in years) and (not study or re.search(study, description, re.I)):
                matched.append(source.id)
        if matched:
            return matched, 'bibliographic_metadata' if len(matched) == 1 else 'ambiguous_metadata'
        # Report descriptions may name a dated study whose source title is
        # generic. Use the citation only to locate an existing registry record;
        # never use report prose as supporting evidence or create a new source.
        report_matches = set()
        for paragraph in re.split(r'\n\s*\n', report.split('## References',1)[0]):
            if all(year in paragraph for year in years) and (not study or re.search(study, paragraph, re.I)):
                report_matches.update(sid for sid in re.findall(r'(?<!\\)\[(S\d+)\]', paragraph) if sid in known)
        if report_matches:
            return [s.id for s in sources if s.id in report_matches], 'report_citation'
    title_matches = []
    for source in sources:
        title = ' '.join(source.title.casefold().split())
        if len(title) >= 12 and title in ' '.join(question.casefold().split()):
            title_matches.append(source.id)
    if title_matches:
        return title_matches, 'title' if len(title_matches) == 1 else 'ambiguous_title'
    return [], 'question_ranking'


def passage_spans(text, complete_paragraphs=False, target_bytes=1400, *, headings=None):
    """Return original offsets; never slice inside a sentence to fit a budget."""
    # A heading followed by a single newline is framing, not part of the quote.
    # Retain heading units separately so their exclusion is accurately counted.
    headings = section_headings(text) if headings is None else headings
    boundaries, previous = [], 0
    for heading in headings:
        boundaries.append((previous, heading['start']))
        boundaries.append((heading['start'], heading['end']))
        previous = heading['end']
    boundaries.append((previous, len(text)))
    for a, b in boundaries:
        yield from paragraph_spans(text[a:b], a, complete_paragraphs, target_bytes)


def paragraph_spans(text, offset, complete_paragraphs, target_bytes):
    for match in re.finditer(r'.+?(?=\n[ \t\r]*\n|\Z)', text, re.S):
        raw = match.group()
        start = offset + match.start() + len(raw) - len(raw.lstrip())
        end = offset + match.end() - (len(raw) - len(raw.rstrip()))
        if start >= end:
            continue
        paragraph = text[start - offset:end - offset]
        if complete_paragraphs or byte_size(paragraph) <= target_bytes:
            yield start, end
            continue
        # Long prose in legacy PDF pages may have no blank lines. Keep complete
        # sentences together; a long single sentence remains a single unit.
        begin, finish = None, None
        for sentence in re.finditer(r'\S.*?(?:[.!?](?=\s)|\Z)', paragraph, re.S):
            a, b = sentence.span()
            if begin is not None and byte_size(paragraph[begin:b]) > target_bytes:
                yield start + begin, start + finish
                begin = None
            if begin is None:
                begin = a
            finish = b
        if begin is not None:
            yield start + begin, start + finish


def navigation_only(text):
    """Conservative page-chrome filter; retain prose containing inline links."""
    prose = re.sub(r'!?\[[^\]]*\]\([^\n)]*\)', '', text)
    prose = re.sub(r'https?://\S+|<[^>]+>', '', prose)
    words = re.findall(r'\w+', prose)
    if not words:
        return True
    if len(words) <= 8 and not re.search(r'[.!?](?:\s|$)', prose):
        return True
    return bool(re.match(r'^\s*(?:accept all cookies|manage cookies|cookie preferences|'
                         r'all rights reserved|copyright\b|sign in to continue|subscribe to our newsletter)', prose, re.I))


def retrieve_passages(question, sources, max_bytes, header, quote_text, *, complete_paragraphs=False, context_reference=False,
                      exclude_navigation=False, max_chunks=10):
    headings = {s.id: section_headings(s.text) for s in sources}
    candidates = [(s, start, end) for s in sources
                  for start, end in passage_spans(s.text, complete_paragraphs,
                                                  max(48, min(1400, max_bytes - byte_size(header(s)) - 2)),
                                                  headings=headings[s.id])]
    positions = {sid: [h['start'] for h in values] for sid, values in headings.items()}
    heading_spans = {sid: {(h['start'], h['end']) for h in values} for sid, values in headings.items()}
    chunks, sections = [], []
    heading_excluded = navigation_excluded = 0
    for s,a,b in candidates:
        if s.content_truncated and b == len(s.text.rstrip()):
            continue
        if (a, b) in heading_spans[s.id]:
            heading_excluded += 1
            continue
        if exclude_navigation and navigation_only(s.text[a:b]):
            navigation_excluded += 1
            continue
        chunks.append((s,a,b))
        index = bisect_right(positions[s.id], a) - 1
        sections.append(headings[s.id][index]['path'] if index >= 0 else [])
    trace = {'candidate_chunks': len(candidates), 'heading_only_excluded_chunks':heading_excluded,
             'truncated_tail_excluded_chunks':len(candidates)-len(chunks)-heading_excluded-navigation_excluded,
             'navigation_excluded_chunks': navigation_excluded,
             'zero_score_chunks': 0, 'budget_excluded_chunks': 0,
             'selected_chunks': [], 'ranking': 'question_and_section_tfidf', 'complete_paragraphs': complete_paragraphs,
             'query_categories': [], 'evidence_budget_bytes': max_bytes, 'selected_evidence_bytes': 0,
             'intent_candidate_chunks': 0, 'intent_selected_chunks': 0, 'intent_budget_excluded_chunks': 0,
             'highest_ranked_excluded_chunks': []}
    if not chunks:
        return '', trace
    documents = [s.text[start:end] + '\n' + section_context(section) for (s,start,end),section in zip(chunks,sections)]
    # Preserve the existing forecast/uncertainty vocabulary when questions use
    # a category name instead of its source wording. These terms rank passages;
    # the model must still decide answerability and quote the actual evidence.
    query = question
    if re.search(r'\bforecast\w*\b', question, re.I):
        query += ' expect projected prediction could might may will'
        trace['query_categories'].append('forecast')
    if re.search(r'\blimitation\w*\b', question, re.I):
        query += ' limited limitation limitations uncertainty bias heterogeneous caution'
        trace['query_categories'].append('limitations')
    priorities = [int('limitations' in trace['query_categories'] and any(limitations_heading(h) for h in path))
                  for path in sections]
    trace['intent_candidate_chunks'] = sum(priorities)
    if 'limitations' in trace['query_categories']:
        trace['ranking'] = 'section_intent_then_question_tfidf'
    try:
        matrix = TfidfVectorizer(stop_words='english').fit_transform(documents + [query])
        scores = cosine_similarity(matrix[-1], matrix[:-1]).ravel().tolist()
    except ValueError:
        scores = [0.0] * len(chunks)
    trace['zero_score_chunks'] = sum(score == 0 for score in scores)
    # Section intent orders candidates; a score still ranks passages within each
    # group. Neither signal certifies semantic support or bypasses grounding.
    ranked = sorted((i for i in range(len(chunks)) if scores[i] > 0),
                    key=lambda i: (priorities[i], scores[i]), reverse=True)
    if not ranked and context_reference:
        # "Explain the second finding" is a report-reference request, not an
        # independent lexical query. Keep this fallback explicit and auditable.
        ranked = list(range(len(chunks)))
        trace['ranking'] = 'context_reference'
    blocks, seen, remainder = [], set(), max_bytes
    for i in ranked:
        source, start, end = chunks[i]
        text = source.text[start:end]
        key = (source.id, text)
        if key in seen:
            continue
        seen.add(key)
        path = sections[i]
        section = path[-1] if path else ''
        framing = header(source).rstrip('\n') + (' — section: ' + quote_text(section_context(path)) if path else '') + '\n'
        block = framing + quote_text(text)
        record = {'chunk_id': f'{source.id}:{start}-{end}', 'source_id': source.id,
                  'location': diagnostic_location(source), 'start': start, 'end': end,
                  'score': round(scores[i], 6), 'section': section, 'section_path': path,
                  'intent_priority': priorities[i], 'passage_bytes': byte_size(text), 'block_bytes': byte_size(block)}
        if byte_size(block) + 2 > remainder:
            trace['budget_excluded_chunks'] += 1
            trace['intent_budget_excluded_chunks'] += priorities[i]
            if len(trace['highest_ranked_excluded_chunks']) < 8:
                trace['highest_ranked_excluded_chunks'].append(dict(record, reason=(
                    'exceeds_total_budget' if byte_size(block) + 2 > max_bytes else 'remaining_budget_exhausted')))
            continue
        blocks.append(block)
        remainder -= byte_size(block) + 2
        trace['intent_selected_chunks'] += priorities[i]
        trace['selected_chunks'].append(record)
        if len(blocks) >= max_chunks:
            break
    evidence = '\n\n'.join(blocks)
    trace['selected_evidence_bytes'] = byte_size(evidence)
    return evidence, trace
