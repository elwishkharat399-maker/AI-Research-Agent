"""Offline provenance checks; wording matches never certify scientific truth."""
import pytest

from research_agent.core import Agent, Source, REPORT_HEADINGS, extract_citation_ids
from research_agent.tools import DemoLLM


class Search:
    def search(self, query):
        return [
            {'url': 'https://evidence.example/a', 'content': 'Storage may improve reliability.'},
            {'url': 'https://evidence.example/b', 'raw_content': 'The trial did not establish a benefit.'},
        ]


class ReportLLM(DemoLLM):
    def __init__(self, claim):
        self.claim = claim
        self.report_calls = 0

    def complete(self, system, prompt):
        if prompt.startswith(('REPORT:', 'REWRITE THE COMPLETE RESEARCH REPORT.')):
            self.report_calls += 1
            return '\n\n'.join('## ' + h + '\n' + self.claim for h in REPORT_HEADINGS)
        return super().complete(system, prompt)


def test_pipeline_preserves_collection_provenance_and_body_citation_coverage():
    llm = ReportLLM('Storage may improve reliability. [S1]')
    result = Agent(llm, Search()).run('Storage reliability')
    assert [s['provenance'] for s in result['sources']] == ['search_excerpt', 'extracted_page_text']
    review = result['evidence_review']
    assert review['uncited_source_ids'] == ['S2']
    assert review['sources'][0]['cited_in_report'] is True
    assert review['sources'][1]['cited_in_report'] is False
    assert all(p['wording_status'] == 'complete_statement_match' for p in review['passages'])
    assert all(p['semantic_support'] == 'not_assessed' for p in review['passages'])
    assert llm.report_calls == 1
    assert result['methodology']['searches'][0]['status'] == 'returned'
    assert result['methodology']['web_sources_analyzed'] == 2
    assert '## Evidence audit' in result['report']
    assert 'semantic support' in result['report']
    assert 'S2: not cited in report body' in result['report']


@pytest.mark.parametrize('claim', [
    'Storage improves reliability. [S1]',
    'Storage may improve reliability. [S2]',
    'Storage may improve reliability. [S1] [S2]',
    'Storage reliability increased by 40%. [S1]',
])
def test_known_ids_cannot_certify_overstatement_or_wrong_source_support(claim):
    result = Agent(ReportLLM(claim), Search()).run('Storage reliability')
    assert all(p['wording_status'] == 'not_matched' for p in result['evidence_review']['passages'])
    assert all(p['semantic_support'] == 'not_assessed' for p in result['evidence_review']['passages'])


def test_unknown_ids_still_fail_after_one_report_repair():
    llm = ReportLLM('Invented claim [S99]')
    with pytest.raises(ValueError, match='unknown'):
        Agent(llm, Search()).run('Storage reliability')
    assert llm.report_calls == 2


def test_url_aliases_do_not_inflate_source_count_or_drop_distinct_evidence():
    class Aliases(Search):
        def search(self, query):
            first, second = super().search(query)
            return [first, {**first, 'url': 'https://EVIDENCE.example.:443/a/?utm_source=other#top'}, second]
    result = Agent(DemoLLM(), Aliases()).run('Storage reliability')
    assert [s['id'] for s in result['sources']] == ['S1', 'S2']
    assert result['sources'][1]['text'] == 'The trial did not establish a benefit.'
    assert len(result['analyses']) == 2


def test_identical_excerpts_are_flagged_without_claiming_identical_studies():
    class Repeated(Search):
        def search(self, query):
            first, second = super().search(query)
            second['raw_content'] = first['content']
            return [first, second]
    result = Agent(DemoLLM(), Repeated()).run('Storage reliability')
    assert result['evidence_review']['matching_excerpt_groups'] == [['S1', 'S2']]
    assert len(result['sources']) == len(result['analyses']) == 2


def test_legacy_source_and_escaped_metadata_remain_valid():
    pdf = Source('S9', 'Document 【S88】', 'supplied.pdf, page 1', 'Storage evidence.', 'pdf')
    result = Agent(DemoLLM(), Search()).run('Storage evidence', [pdf])
    assert extract_citation_ids(result['report']) <= {'S1', 'S2', 'S3', 'S9'}
    assert 'S88' in result['report']


def test_questions_are_not_wording_matches_for_assertions():
    from research_agent.evidence import review_report
    source = Source('S1', 'Question', 'page 1', 'Storage improves reliability?')
    review = review_report('Storage improves reliability. [S1]', [source], {'S1'}, extract_citation_ids)
    assert review['passages'][0]['wording_status'] == 'not_matched'


def test_citation_free_passages_remain_visible_for_review():
    from research_agent.evidence import review_report
    source = Source('S1', 'Evidence', 'page 1', 'Storage may improve reliability.')
    review = review_report('Uncited assertion.\n\nStorage may improve reliability. [S1]', [source], {'S1'}, extract_citation_ids)
    assert review['passages'][0]['wording_status'] == 'no_citation'
    assert review['passages'][1]['wording_status'] == 'complete_statement_match'


@pytest.mark.parametrize('url,expected', [
    ('https://example.org:8443/a?study=2', 'https://example.org:8443/a?study=2'),
    ('https://example.org:0/a', 'https://example.org:0/a'),
    ('http://[::1]:80/a', 'http://[::1]/a'),
    ('https://example.org/a?study=1&study=2&utm_source=test', 'https://example.org/a?study=1&study=2'),
])
def test_deduplication_preserves_meaningful_ports_and_query_values(url, expected):
    from research_agent.evidence import canonical_url
    assert canonical_url(url) == expected


def test_failed_search_is_recorded_without_exposing_provider_error():
    class FailsOnce(Search):
        calls = 0

        def search(self, query):
            self.calls += 1
            if self.calls == 1:
                raise RuntimeError('credential-private-test-value')
            return super().search(query)
    result = Agent(DemoLLM(), FailsOnce()).run('Storage reliability')
    assert result['methodology']['searches'][0]['status'] == 'failed'
    assert result['methodology']['searches'][1]['status'] == 'returned'
    assert 'credential-private-test-value' not in str(result)


def test_supplied_pdf_without_matching_evidence_is_not_claimed_as_synthesized():
    pdf = Source('S9', 'Empty legacy record', 'page 1', '', 'pdf')
    result = Agent(DemoLLM(), Search()).run('Storage reliability', [pdf])
    assert result['methodology']['pdf_pages_supplied'] == 1
    assert result['methodology']['pdf_pages_in_synthesis'] == 0
    assert result['evidence_review']['sources'][0]['included_in_synthesis'] is False
    assert result['evidence_review']['sources'][0]['cited_in_report'] is False


def test_reference_url_uses_a_literal_destination_without_markdown_escapes():
    from research_agent.core import references
    source = Source('S1', 'Study', 'https://evidence.example/post_a_', 'Evidence.')
    assert '<https://evidence.example/post_a_>' in references([source])
    assert '\\_' not in references([source])


def test_reference_url_cannot_inject_markup_or_application_citations():
    from research_agent.core import references
    source = Source('S1', 'Study 【S88】', 'https://evidence.example/a>[S99]<img', 'Evidence.')
    rendered = references([source])
    assert extract_citation_ids(rendered) == {'S1'}
    assert '%3E%5BS99%5D%3Cimg' in rendered
    assert '<img' not in rendered


def test_reference_url_preserves_ipv6_authority_and_encodes_path_brackets():
    from research_agent.core import references
    source = Source('S1', 'Study', 'http://[::1]:8000/study_[S99]', 'Evidence.')
    rendered = references([source])
    assert '<http://[::1]:8000/study_%5BS99%5D>' in rendered
    assert extract_citation_ids(rendered) == {'S1'}


def test_offline_demo_never_labels_synthetic_evidence_as_a_live_page_extract():
    from research_agent.tools import DemoSearch
    result = Agent(DemoLLM(), DemoSearch()).run('Any topic')
    assert all(s['provenance'] == 'synthetic_fixture' for s in result['sources'])
    assert 'offline synthetic fixture' in result['report']
    assert result['methodology']['search_provider'] == 'DemoSearch'
