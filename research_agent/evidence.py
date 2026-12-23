"""Deterministic provenance review, not a semantic or scientific fact checker."""
import re
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

from research_agent.grounding import canonical, statements


def canonical_url(url):
    """Deduplicate validated HTTP URLs without discarding meaningful parameters."""
    parsed = urlsplit(url)
    host = parsed.hostname.lower().rstrip('.')
    if ':' in host:
        host = '[' + host + ']'
    port = parsed.port
    if port is not None and (parsed.scheme, port) not in {('http', 80), ('https', 443)}:
        host += ':' + str(port)
    query = urlencode(sorted((key, value) for key, value in parse_qsl(parsed.query, keep_blank_values=True)
                             if not key.lower().startswith('utm_') and key.lower() not in {'fbclid', 'gclid'}))
    return urlunsplit((parsed.scheme, host, parsed.path.rstrip('/'), query, ''))


def review_report(report, sources, analyzed_ids, extract_ids):
    """Compare complete passages with original statements, never inferred claims.

    Call before appending references or the audit so those cannot inflate coverage.
    An unmatched passage may be a valid paraphrase; even a match may be irrelevant
    or false. Neither case establishes semantic support, independence or truth.
    """
    original_statements = {source.id: {canonical(s) for s in statements(source.text)} for source in sources}
    cited = extract_ids(report)
    passages = []
    # Isolate section headings even when the model omits a blank line after them.
    for block in re.split(r'\n\s*\n|(?m:^##[^\n]*\n?)', report):
        if not block.strip():
            continue
        ids = sorted(extract_ids(block))
        claim = re.sub(r'(?<!\\)\[(S\d+)\](?:\([^\n)]*\))?', '', block).strip()
        claim = re.sub(r'^\s*(?:>\s*|[-*]\s+)', '', claim).strip().strip('"“”')
        matched = bool(ids) and all(canonical(claim) in original_statements.get(sid, set()) for sid in ids)
        passages.append({
            'text': block.strip(), 'source_ids': ids,
            'wording_status': 'complete_statement_match' if matched else ('not_matched' if ids else 'no_citation'),
            'semantic_support': 'not_assessed',
        })
    groups = {}
    for source in sources:
        # Whitespace equivalence is evidence of matching excerpts only, not
        # proof that two URLs are the same study. Do not discard either record.
        key = ' '.join(source.text.split())
        if key:
            groups.setdefault(key, []).append(source.id)
    return {
        'semantic_support': 'not_assessed',
        'sources': [{'id': s.id, 'provenance': s.provenance,
                     'included_in_synthesis': s.id in analyzed_ids, 'cited_in_report': s.id in cited}
                    for s in sources],
        'uncited_source_ids': [s.id for s in sources if s.id not in cited],
        'matching_excerpt_groups': [ids for ids in groups.values() if len(ids) > 1],
        'passages': passages,
    }


def audit_markdown(review, methodology):
    """Application-owned appendix containing only registry IDs and fixed labels."""
    lines = [
        '## Evidence audit',
        'This is a selective evidence overview, not a systematic review. Citation IDs identify records; '
        'they do not establish semantic support or scientific accuracy. A complete statement wording match '
        'is not a truth, relevance, causality or independence check. Unmatched wording can be a valid '
        'paraphrase and requires human review. No semantic support has been independently assessed.',
        f"Recorded collection: {len(methodology['searches'])} search attempts; "
        f"{methodology['web_sources_analyzed']} web sources analyzed; "
        f"{methodology['pdf_pages_in_synthesis']} PDF pages included in synthesis out of "
        f"{methodology['pdf_pages_supplied']} supplied. Selection used provider order and the configured budget. "
        'Search excerpts and extracted text do not demonstrate a screenshot, direct browser observation, '
        'successful public access, complete study methods or an exhaustive literature search.',
    ]
    labels = {'search_excerpt': 'search excerpt only', 'extracted_page_text': 'provider-extracted page text',
              'pdf_text': 'uploaded PDF text', 'synthetic_fixture': 'offline synthetic fixture',
              'unspecified': 'collection provenance not recorded'}
    for source in review['sources']:
        coverage = 'cited in report body' if source['cited_in_report'] else 'not cited in report body'
        synthesis = 'included in synthesis' if source['included_in_synthesis'] else 'not included in synthesis'
        lines.append(f"- {source['id']}: {coverage}; {synthesis}; " + labels.get(source['provenance'], labels['unspecified']) + '.')
    for ids in review['matching_excerpt_groups']:
        lines.append('Matching source excerpts: ' + ', '.join(ids) + '. Independence and study identity are unverified.')
    for i, passage in enumerate(review['passages'], 1):
        ids = ', '.join(passage['source_ids']) or 'none'
        label = passage['wording_status'].replace('_', ' ')
        lines.append(f"- Passage {i} (in report order): {label}; cited IDs: {ids}; semantic support: not assessed.")
    return '\n\n'.join(lines)
