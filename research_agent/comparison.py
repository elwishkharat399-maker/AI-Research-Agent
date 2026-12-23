"""Source-by-source comparisons of retrieved evidence, without invented synthesis.

Each displayed passage still goes through the normal quotation validator.
Application-authored headings and availability notes are not model claims.
"""
import re

from research_agent.context import byte_size
from research_agent.followup import retrieve_passages, exact_quote_requested
from research_agent.grounding import validate_grounding


def comparison_query(question, topic, title):
    query = re.sub(r'\bS\d+\b|\b\d+\b', ' ', question, flags=re.I)
    query = re.sub(r'\b(compare|comparison|contrast|differences?|similarities?|versus|vs|'
                   r'sources?|these|those|two|both|between|their|the|on|and|in|of|what|is|are|'
                   r'please|quote|quotations?|verbatim|passages?|complete|supporting)\b', ' ', query, flags=re.I)
    query = ' '.join(re.findall(r'\w+', query))
    # A generic comparison needs a topic, not an alphabetical first-page fallback.
    return query or ' '.join((topic, title))


def evidence_comparison(question, sources, topic, budget, header, quote_text, extract_ids, metadata_text):
    per_source = max(0, min(3200, (budget - 2 * len(sources)) // len(sources)))
    sections, evidence_blocks, selected = [], [], []
    counts = ('candidate_chunks', 'heading_only_excluded_chunks', 'navigation_excluded_chunks',
              'truncated_tail_excluded_chunks', 'zero_score_chunks', 'budget_excluded_chunks',
              'intent_candidate_chunks', 'intent_selected_chunks', 'intent_budget_excluded_chunks')
    trace = {key: 0 for key in counts}
    trace.update(ranking='comparison_per_source', selected_chunks=selected,
                 evidence_budget_bytes=budget, selected_evidence_bytes=0,
                 complete_paragraphs=True, query_categories=['comparison'],
                 highest_ranked_excluded_chunks=[], source_outcomes=[])
    original_only = exact_quote_requested(question)
    for source in sources:
        heading = f'### {source.id} — {metadata_text(source.title)}'
        summary = source.provenance == 'search_excerpt'
        original = source.kind == 'pdf' or source.provenance in ('extracted_page_text', 'synthetic_fixture')
        if original_only and not original:
            sections.append(heading + '\n\nOriginal source text is unavailable; a search summary cannot supply an original-source quotation.')
            trace['source_outcomes'].append({'source_id': source.id, 'status': 'original_text_unavailable'})
            continue
        query = comparison_query(question, topic, source.title)
        evidence, detail = retrieve_passages(
            query, [source], per_source, header, quote_text,
            complete_paragraphs=True, exclude_navigation=True, max_chunks=2)
        for key in counts:
            trace[key] += detail[key]
        trace['highest_ranked_excluded_chunks'].extend(detail['highest_ranked_excluded_chunks'][:2])
        if not detail['selected_chunks']:
            status = 'budget_excluded' if detail['budget_excluded_chunks'] else 'no_relevant_passage'
            message = ('A complete relevant passage did not fit the comparison budget. Ask about this source separately.'
                       if status == 'budget_excluded' else
                       'No relevant non-navigation passage was retrieved for this source. This does not mean the full source has no answer.')
            sections.append(heading + '\n\n' + message)
            trace['source_outcomes'].append({'source_id': source.id, 'status': status})
            continue
        # Validate each source independently: a comparison must never demand
        # that one statement occur identically in both unrelated sources.
        candidate = '\n\n'.join(quote_text(source.text[c['start']:c['end']]) + f' [{source.id}]'
                                for c in detail['selected_chunks'])
        grounded = validate_grounding(candidate, [source], evidence, extract_ids, quote_text, complete_passages=True)
        label = ('Search-summary excerpt — not verified against the original article.' if summary else
                 'Retrieved source text.' if original else 'Stored excerpt — extraction provenance is unverified.')
        sections.append(heading + '\n\n' + label + '\n\n' + grounded)
        evidence_blocks.append(evidence)
        selected.extend(detail['selected_chunks'])
        trace['source_outcomes'].append({'source_id': source.id,
                                        'status': 'search_summary' if summary else 'retrieved_excerpt'})
    evidence = '\n\n'.join(evidence_blocks)
    trace['selected_evidence_bytes'] = byte_size(evidence)
    answered = len({c['source_id'] for c in selected})
    note = ('Evidence was retrieved for every requested source.' if answered == len(sources) else
            'Evidence is incomplete for one or more requested sources; a full comparison is not supported.')
    content = ('## Source comparison\n\n' + note +
               '\n\nThe passages below are grouped by source for comparison. They are not a generated verdict about agreement, superiority, or causation.\n\n' +
               '\n\n'.join(sections))
    return content, evidence, trace
