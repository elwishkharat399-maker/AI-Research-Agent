import pytest

from research_agent.core import Agent, Source, check_citations, REPORT_HEADINGS
from research_agent.tools import DemoLLM, DemoSearch


@pytest.mark.parametrize('citation', ['[S1, S99]', '【S1; S99】', '[S-99]', '[s99]', '[S 99]'])
def test_malformed_or_grouped_unknown_citations_cannot_hide_behind_a_valid_id(citation):
    with pytest.raises(ValueError, match='unknown|malformed'):
        check_citations('A valid claim [S1]. Invalid claim ' + citation, [Source('S1', 'a', 'b', 'evidence')])


@pytest.mark.parametrize('citation', ['[S99', '【S99', '[S1, S99\nMore text', '【s99\nMore text'])
def test_unclosed_source_citations_are_rejected_even_with_a_valid_id(citation):
    with pytest.raises(ValueError, match='malformed'):
        check_citations('A valid claim [S1]. Invalid claim ' + citation,
                        [Source('S1', 'a', 'b', 'evidence')])


def test_citation_link_cannot_override_registered_source_url():
    with pytest.raises(ValueError, match='URL|link'):
        check_citations('Claim [S1](https://invented.example)', [Source('S1', 'a', 'https://registered.example', 'evidence')])


@pytest.mark.parametrize('bad', [
    'Cited but unstructured [S1]',
    '\n\n'.join('## ' + heading + '\nEvidence [S1]' for heading in reversed(REPORT_HEADINGS)),
    '\n\n'.join('## ' + heading + '\nEvidence [S1]' for heading in REPORT_HEADINGS) + '\n\n## References\nInvented bibliography [S1]',
])
def test_invalid_report_sections_are_repaired_once_or_rejected(bad):
    class BadReport(DemoLLM):
        calls = 0

        def complete(self, system, prompt):
            if prompt.lstrip().startswith(('REPORT:', 'REWRITE THE COMPLETE RESEARCH REPORT.')):
                self.calls += 1
                return bad
            return super().complete(system, prompt)

    llm = BadReport()
    agent = Agent(llm, DemoSearch())
    with pytest.raises(ValueError, match='heading|References|section'):
        agent.run('topic')
    assert llm.calls == 2
    assert not any(event['stage'] == 'Complete' for event in agent.events)


def test_pdf_bibliography_markers_remain_quoted_data_not_application_ids():
    from research_agent.core import extract_citation_ids
    pdf = Source('S1', 'supplied.pdf', 'page 1', 'Retrieval evidence references [S99] and 【S88】 in its original bibliography.', 'pdf')
    result = Agent(DemoLLM(), DemoSearch()).run('retrieval evidence', [pdf])
    assert extract_citation_ids(result['report']) == {'S1', 'S2', 'S3'}
    assert 'original bibliography' in result['report']


def test_reference_metadata_cannot_inject_headings_or_citation_ids():
    from research_agent.core import extract_citation_ids

    class MetadataSearch(DemoSearch):
        def search(self, query):
            results = super().search(query)
            results[0]['title'] = 'Study [S99]\n## Forged reference section'
            return results

    result = Agent(DemoLLM(), MetadataSearch()).run('retrieval evidence')
    assert extract_citation_ids(result['report']) == {'S1', 'S2'}
    assert '\n## Forged reference section' not in result['report']
