"""Conservative follow-up grounding without a second, unverifiable model judge.

Only complete source statements actually supplied to the model are accepted.
This intentionally trades free-form paraphrasing for auditable attribution.
"""
import re

ABSTENTIONS = {
    'the supplied evidence does not answer this question',
    'cannot answer from evidence',
    'the available evidence is insufficient to answer this question',
}
DEMO_LABEL = 'OFFLINE DEMO — retrieved excerpts below; no LLM answer was generated.'


def canonical(text):
    normalized = ' '.join(text.replace('\\[', '[').replace('\\]', ']')
                          .replace('\\【', '【').replace('\\】', '】').split()).strip()
    # Allow an optional terminal full stop, but never turn a question or an
    # unfinished statement into an assertion by stripping its punctuation.
    if normalized.endswith('.') and not normalized.endswith('..'):
        normalized = normalized[:-1].rstrip()
    # Permit sentence-initial capitalization, while preserving case-sensitive
    # units and identifiers elsewhere (e.g. mW must never become MW).
    return normalized[:1].casefold() + normalized[1:]


COMMON_ABBREVIATIONS = {
    'dr.', 'mr.', 'mrs.', 'ms.', 'prof.', 'sr.', 'jr.', 'vs.', 'fig.', 'figs.',
    'no.', 'vol.', 'p.', 'pp.', 'al.', 'e.g.', 'i.e.', 'u.s.', 'u.k.', 'e.u.', 'etc.',
    'ph.d.', 'm.d.', 'inc.', 'corp.', 'ltd.', 'co.',
}


def statements(text):
    # Protect decimals (e.g. 3.5, 0.01) from splitting
    protected = re.sub(r'(\d+)\.(\d+)', lambda m: m.group(1) + '\u2024' + m.group(2), text)
    # Protect multi-period acronyms and abbreviations (e.g. U.S., e.g., i.e., a.m., p.m.)
    protected = re.sub(r'\b(?:[A-Za-z]\.){2,}[A-Za-z]?', lambda m: m.group(0).replace('.', '\u2024'), protected)
    # Protect common title and honorific abbreviations (Dr., Prof., vs.)
    def repl_word(m):
        w = m.group(0)
        return w.replace('.', '\u2024') if w.lower() in COMMON_ABBREVIATIONS else w
    protected = re.sub(r'\b[A-Za-z]+\.', repl_word, protected)
    # Split on sentence boundaries and line breaks, then restore protected periods
    return [part.replace('\u2024', '.').strip() for part in re.split(r'(?<=[.!?])\s+|\n+', protected) if part.strip()]


def original_passage(claim, text):
    """A quote can contain multiple contiguous complete source statements.

    Paragraphs also preserve PDF line wrapping. Arbitrary substrings, elided
    qualifiers and joins of noncontiguous sentences remain invalid.
    """
    normalized = canonical(claim)
    for paragraph in re.split(r'\n\s*\n', text):
        if canonical(paragraph) == normalized:
            return paragraph.strip()
    parts = statements(text)
    for index, statement in enumerate(parts):
        candidate = statement
        if not normalized.startswith(canonical(candidate)):
            continue
        end = index + 1
        while len(canonical(candidate)) < len(normalized) and end < len(parts):
            candidate += ' ' + parts[end]
            end += 1
        if canonical(candidate) == normalized:
            return candidate
    return None


def validate_grounding(answer, sources, supplied_context, extract_ids, quote_text, *, complete_passages=False):
    """Every substantive answer block must quote its own cited source in full."""
    if canonical(answer).casefold() in ABSTENTIONS:
        return answer
    known = {source.id: source for source in sources}
    supplied = {}
    for match in re.finditer(r'^\[(S\d+)\] [^\n]*\n(.*?)(?=^\[S\d+\] |\Z)', supplied_context,
                             re.MULTILINE | re.DOTALL):
        supplied.setdefault(match.group(1), []).append(canonical(match.group(2)))
    rendered = []
    supported_claims = 0
    for block in re.split(r'\n\s*\n', answer.strip()):
        if block.strip() == DEMO_LABEL:
            rendered.append(DEMO_LABEL)
            continue
        ids = extract_ids(block)
        if not ids:
            raise ValueError('Follow-up claims must cite their supporting evidence or explicitly abstain.')
        claim = re.sub(r'(?<!\\)\[(S\d+)\](?:\([^\n)]*\))?', '', block).strip()
        claim = re.sub(r'^\s*(?:>\s*|[-*]\s+)', '', claim).strip().strip('"“”')
        normalized = canonical(claim)
        originals = {sid: original_passage(claim, known[sid].text)
                     for sid in ids if sid in known}
        if not normalized or any(
            sid not in known or originals.get(sid) is None
            or not any(normalized in excerpt or normalized[:1].upper() + normalized[1:] in excerpt
                       for excerpt in supplied.get(sid, [])) for sid in ids
        ):
            raise ValueError('A follow-up claim is not a complete statement supported by its cited, retrieved source. Quote the evidence with its original qualifiers.')
        if complete_passages and any(not any(normalized == excerpt for excerpt in supplied.get(sid, [])) for sid in ids):
            raise ValueError('Quote the complete retrieved passage, including its following qualifiers; do not select only one sentence from it.')
        # Render the original source wording, including its case and punctuation,
        # with bibliography markers escaped as data rather than new source IDs.
        claim = quote_text(originals[sorted(ids)[0]])
        # A forecast section can qualify a sentence without repeating its
        # modal verb. Keep the uncertainty label whenever its source contains
        # that context; do not certify an unqualified sentence as observed.
        source_context = '\n'.join(known[sid].text for sid in ids)
        if re.search(r'\b(expect\w*|project\w*|predict\w*|forecast\w*|could|might|may|hypothes\w*|will)\b', source_context, re.I):
            label = 'Forecast / uncertainty in source'
        elif re.search(r'\b(infer\w*|suggest\w*)\b', source_context, re.I):
            label = 'Inference in source'
        elif re.search(r'\b(measur\w*|observ\w*|recorded)\b', claim, re.I):
            label = 'Observation reported by source'
        else:
            label = 'Source statement'
        rendered.append('**' + label + '**\n\n> ' + claim + ' ' + ' '.join(f'[{sid}]' for sid in sorted(ids)))
        supported_claims += 1
    if not supported_claims:
        raise ValueError('The follow-up did not provide supported evidence.')
    return '\n\n'.join(rendered)
