"""Offline comparison regressions: source identity, balanced retrieval, grounding."""
from dataclasses import asdict

import pytest
from fastapi.testclient import TestClient

from backend.main import create_app
from research_agent.context import ContextBudget, byte_size
from research_agent.core import Agent, Source
from research_agent.followup import resolve_sources
from research_agent.tools import DemoSearch


FIRST = 'Unity supports C# game development. Small teams should evaluate licensing before choosing it.'
SECOND = 'Godot supports open-source game development. Teams should test platform support before adopting it.'


def sources():
    return [Source('S1', 'Game engine recommendations', 'https://one.example/game',
                   '[Contact us](https://one.example/contact)\n\n[Game engines](https://one.example/menu)\n\n' + FIRST,
                   provenance='extracted_page_text'),
            Source('S2', 'Game engine recommendations', 'https://two.example/game', SECOND,
                   provenance='extracted_page_text')]


class NoGeneration:
    context_budget = ContextBudget(4096, 512)

    def complete(self, *args):
        raise AssertionError('Evidence comparisons must not generate unvalidated comparison claims')


@pytest.mark.parametrize('question', [
    'compare 1,2', 'Compare 1 and 2', 'compare sources 1 and 2',
    'what is 1 and 2 compare both', 'Compare sources 1 and 2 on game engines.',
    'Compare S1 and S2 on their game-engine recommendations.', 'compare s1 and s2',
])
def test_user_comparisons_resolve_and_preserve_both_sources_and_qualifiers(question):
    agent = Agent(NoGeneration(), DemoSearch())
    answer = agent.answer(question, sources(), topic='game development')
    assert FIRST in answer and SECOND in answer
    assert '### S1' in answer and '### S2' in answer
    assert '[Contact us]' not in answer and '[Game engines]' not in answer
    assert agent.answer_diagnostics['resolved_source_ids'] == ['S1', 'S2']
    assert agent.answer_diagnostics['model_calls'] == 0
    trace = agent.answer_diagnostics['retrieval']
    assert {c['source_id'] for c in trace['selected_chunks']} == {'S1', 'S2'}
    assert trace['navigation_excluded_chunks'] == 2
    assert byte_size(agent.answer_evidence) <= trace['evidence_budget_bytes']


@pytest.mark.parametrize('question', [
    'Compare 2024 and 2026', 'Compare 1.2 and 2.5', 'Compare findings 1 and 2',
    'Compare 1 and 2 percent growth', 'What is the difference between 1 and 2 mg?',
])
def test_numbers_in_years_measurements_or_findings_are_not_source_ids(question):
    assert resolve_sources(question, sources()) == ([], 'question_ranking')


def test_unknown_numeric_id_does_not_fall_back_to_another_source():
    agent = Agent(NoGeneration(), DemoSearch())
    answer = agent.answer('compare 1,99', sources())
    assert 'not registered' in answer
    assert FIRST not in answer and agent.answer_evidence == ''


def test_ambiguous_suggestion_requests_ids_instead_of_choosing_first_two():
    available = sources() + [Source('S3', 'Another article', 'https://three.example', 'Other game engines exist.')]
    agent = Agent(NoGeneration(), DemoSearch())
    answer = agent.answer('Compare these two sources', available)
    assert 'Which sources' in answer
    assert 'S1, S2, S3' in answer
    assert agent.answer_diagnostics['decision'] == 'comparison_needs_sources'
    assert agent.answer_evidence == ''


def test_two_source_session_can_resolve_comparison_suggestion():
    agent = Agent(NoGeneration(), DemoSearch())
    answer = agent.answer('Compare these two sources', sources(), topic='game development')
    assert FIRST in answer and SECOND in answer
    assert agent.answer_diagnostics['resolution'] == 'only_two_session_sources'


def test_search_summary_is_labelled_not_misrepresented_as_original_article():
    available = sources()
    available[1].provenance = 'search_excerpt'
    answer = Agent(NoGeneration(), DemoSearch()).answer('compare 1,2', available, topic='game development')
    assert 'Search-summary excerpt' in answer and SECOND in answer


def test_explicit_original_quote_request_cannot_quote_a_search_summary():
    available = sources()
    available[1].provenance = 'search_excerpt'
    answer = Agent(NoGeneration(), DemoSearch()).answer('Compare S1 and S2; quote complete game development passages.', available)
    assert FIRST in answer and SECOND not in answer
    assert 'Original source text is unavailable' in answer
    assert 'full comparison is not supported' in answer


def test_comparison_refreshes_only_requested_incomplete_registered_source():
    available = sources()
    available[1].provenance = 'search_excerpt'
    available[1].text = 'Search summary about game development.'
    class Fetch:
        calls = []
        def fetch_source(self, url, question):
            self.calls.append(url)
            return {'url': url, 'raw_content': SECOND}
    fetch = Fetch()
    agent = Agent(NoGeneration(), fetch)
    answer = agent.answer('compare 1,2', available, topic='game development')
    assert fetch.calls == ['https://two.example/game']
    assert SECOND in answer and 'Search-summary excerpt' not in answer
    assert available[1].text == 'Search summary about game development.'


def test_missing_source_evidence_is_explicit_and_does_not_borrow_other_source():
    available = sources()
    available[1].text = '[Contact us](https://two.example/contact)'
    agent = Agent(NoGeneration(), DemoSearch())
    answer = agent.answer('compare 1,2', available, topic='game development')
    assert FIRST in answer and 'full comparison is not supported' in answer
    assert 'No relevant non-navigation passage' in answer
    assert {c['source_id'] for c in agent.answer_diagnostics['retrieval']['selected_chunks']} == {'S1'}


def test_specific_unrelated_comparison_does_not_fall_back_to_generic_topic():
    agent = Agent(NoGeneration(), DemoSearch())
    answer = agent.answer('Compare S1 and S2 on whale migration.', sources(), topic='game development')
    assert FIRST not in answer and SECOND not in answer
    assert agent.answer_evidence == ''


def test_oversized_passage_does_not_starve_second_source_or_lose_qualifiers():
    available = sources()
    available[0].text = 'Game development ' * 1500 + 'requires caution.'
    agent = Agent(NoGeneration(), DemoSearch())
    answer = agent.answer('compare 1,2', available, topic='game development')
    assert 'did not fit' in answer and SECOND in answer
    assert available[0].text not in answer
    assert agent.answer_diagnostics['retrieval']['budget_excluded_chunks'] > 0


def test_api_comparison_is_persisted_without_modifying_report_or_sources(tmp_path, monkeypatch):
    monkeypatch.setattr('backend.agents.factory.providers', lambda *args: (NoGeneration(), DemoSearch()))
    with TestClient(create_app(tmp_path / 'test.db')) as client:
        sid = client.post('/api/sessions', json={'mode': 'live'}).json()['id']
        result = {'sources': [asdict(s) for s in sources()], 'report': 'An existing report [S1] [S2].'}
        client.app.state.store.change(sid, lambda d: d.update(status='completed', topic='game development', result=result))
        response = client.post('/api/chat', json={'session_id': sid, 'question': 'compare 1,2'})
        assert response.status_code == 200, response.text
        assert FIRST in response.json()['content'] and SECOND in response.json()['content']
        loaded = client.get('/api/research/' + sid).json()
        assert loaded['result'] == result
        assert loaded['chat'][-1] == response.json()
        assert client.app.state.store.get(sid)['chat_busy'] is False
