"""Synthetic passages, never assertions about the actual Frontiers article."""
from dataclasses import asdict
import pytest

from research_agent.core import Agent, Source
from research_agent.tools import DemoSearch
from research_agent.context import ContextBudget

URL = 'https://www.frontiersin.org/journals/psychology/articles/10.3389/fpsyg.2026.1848745/full'
QUESTION = "What limitations does the cited 2026 meta-analysis report about the effects of generative AI on university students' learning outcomes? Quote the complete supporting passage from the retrieved source, preserving the original qualifiers, and provide the source URL."
PASSAGE = ('The meta-analysis of university students was limited by heterogeneous study designs and short follow-up periods. '
           'The observed learning outcomes may not generalize to other populations, and causal effects remain uncertain.')


def source(text=PASSAGE, provenance='extracted_page_text'):
    return Source('S7', '2026 meta-analysis of generative AI and university learning outcomes', URL, text,
                  provenance=provenance)


class EvidenceReply:
    context_budget=ContextBudget(16384,2048)
    def __init__(self, passage=PASSAGE):
        self.passage = passage
        self.prompts = []

    def complete(self, system, prompt):
        self.prompts.append(prompt)
        context = prompt.split('SOURCE DATA:\n', 1)[1]
        return self.passage + ' [S7]' if self.passage in context else 'The supplied evidence does not answer this question.'


def test_exact_question_resolves_current_session_source_and_quotes_complete_passage():
    llm = EvidenceReply()
    agent = Agent(llm, DemoSearch())
    answer = agent.answer(QUESTION, [source()], report='A meta-analysis reported uncertain outcomes [S7].')
    assert PASSAGE in answer
    assert URL in answer
    assert len(llm.prompts) == 1
    assert agent.answer_diagnostics['resolved_source_ids'] == ['S7']
    assert agent.answer_diagnostics['decision'] == 'grounded_quotation'
    assert agent.answer_diagnostics['retrieval']['selected_chunks'][0]['source_id'] == 'S7'


def test_existing_source_passage_beyond_old_16k_limit_is_retrieved_without_a_fetch():
    text = 'Generative AI academic performance background. ' * 420 + '\n\n' + PASSAGE
    assert text.index(PASSAGE) > 16000
    llm = EvidenceReply()
    agent = Agent(llm, DemoSearch())
    assert PASSAGE in agent.answer(QUESTION, [source(text)])
    chunk = agent.answer_diagnostics['retrieval']['selected_chunks'][0]
    assert chunk['start'] > 16000
    assert chunk['score'] > 0


def test_long_complete_statement_is_not_sliced_by_fixed_character_windows():
    passage = 'The reported limitation was ' + 'heterogeneity in study design and student populations, ' * 35 + 'so generalization remains uncertain.'
    assert len(passage) > 1400
    agent = Agent(EvidenceReply(passage), DemoSearch())
    assert passage in agent.answer(QUESTION, [source(passage)])


class Fetch:
    def __init__(self, result=None, error=None):
        self.result = result or {'url': URL, 'raw_content': PASSAGE}
        self.error = error
        self.calls = []

    def fetch_source(self, url, question):
        self.calls.append((url, question))
        if self.error:
            raise self.error
        return self.result


def test_summary_is_refreshed_only_from_the_already_registered_url():
    fetch = Fetch()
    llm = EvidenceReply()
    agent = Agent(llm, fetch)
    stored = source('A search summary describes educational effects.', 'search_excerpt')
    answer = agent.answer(QUESTION, [stored])
    assert PASSAGE in answer and URL in answer
    assert stored.text == 'A search summary describes educational effects.'
    assert len(fetch.calls) == len(llm.prompts) == 1
    assert agent.answer_diagnostics['fetches'][0]['status'] == 'refreshed'


def test_model_abstention_can_refresh_incomplete_existing_excerpts_once():
    fetch = Fetch()
    llm = EvidenceReply()
    agent = Agent(llm, fetch)
    answer = agent.answer(QUESTION, [source('The meta-analysis reviewed generative AI learning outcomes.')])
    assert PASSAGE in answer
    assert len(fetch.calls) == 1
    assert len(llm.prompts) == 2


@pytest.mark.parametrize('result,status', [
    ({'url': URL, 'content': 'Summary only; not a source quotation.'}, 'summary_only'),
    ({'url': 'https://different.example/study', 'raw_content': PASSAGE}, 'url_mismatch'),
    ({'url': URL, 'raw_content': ''}, 'empty_content'),
])
def test_missing_original_text_is_never_fabricated_or_replaced_by_another_source(result, status):
    fetch = Fetch(result)
    agent = Agent(EvidenceReply(), fetch)
    answer = agent.answer(QUESTION, [source('', 'search_excerpt')])
    assert PASSAGE not in answer
    assert 'The supplied evidence does not answer this question.' in answer
    assert 'upload' in answer.lower()
    assert agent.answer_diagnostics['fetches'][0]['status'] == status
    assert len(fetch.calls) == 1


def test_source_fetch_failure_is_bounded_and_has_a_safe_recovery_explanation():
    fetch = Fetch(error=TimeoutError('credential-private-value'))
    agent = Agent(EvidenceReply(), fetch)
    answer = agent.answer(QUESTION, [source('', 'search_excerpt')])
    assert 'could not' in answer.lower()
    assert 'credential-private-value' not in answer + str(agent.answer_diagnostics)
    assert len(fetch.calls) == 1
    assert agent.answer_diagnostics['fetches'][0]['status'] == 'fetch_failed'


def test_exact_quote_request_cannot_quote_a_known_search_summary():
    agent = Agent(EvidenceReply(), DemoSearch())
    answer = agent.answer(QUESTION, [source(PASSAGE, 'search_excerpt')])
    assert '> ' + PASSAGE not in answer
    assert 'summary' in answer.lower()
    assert agent.answer_diagnostics['decision'] == 'original_text_unavailable'


def test_explicit_foreign_url_cannot_trigger_fetch_or_use_local_source_with_same_id():
    fetch = Fetch()
    agent = Agent(EvidenceReply(), fetch)
    answer = agent.answer('Quote the limitations from https://different.example/study [S7]', [source()])
    assert PASSAGE not in answer
    assert fetch.calls == []
    assert agent.answer_diagnostics['decision'] == 'source_not_in_session'


def test_irrelevant_evidence_still_fails_grounding_after_one_repair():
    class WrongReply:
        calls = 0
        def complete(self, system, prompt):
            self.calls += 1
            return 'Whales live in oceans. [S7]'
    llm = WrongReply()
    agent = Agent(llm, DemoSearch())
    with pytest.raises(ValueError, match='retrieved|supported'):
        agent.answer('What student learning outcomes were measured?', [source('Whales live in oceans.')])
    assert llm.calls == 2
    assert agent.answer_diagnostics['decision'] == 'grounding_rejected'


def test_question_source_id_has_priority_over_unrelated_topic_and_history():
    llm = EvidenceReply()
    agent = Agent(llm, DemoSearch())
    irrelevant = Source('S8', 'Other study', 'https://other.example/study', 'Solar panels convert sunlight into electricity.')
    answer = agent.answer('Quote the learning outcome limitations in [S7] and provide its URL.', [irrelevant, source()],
                          topic='Solar panel technologies', history=[{'role': 'user', 'content': 'Solar panels ' * 100}])
    assert PASSAGE in answer
    assert '[S8]' not in agent.answer_evidence
    assert agent.answer_diagnostics['resolved_source_ids'] == ['S7']


def test_complete_quote_cannot_remove_qualifiers_from_a_passage():
    class Invalid:
        calls = 0
        def complete(self, *args):
            self.calls += 1
            return 'The observed learning outcomes generalize to other populations, and causal effects are certain. [S7]'
    llm = Invalid()
    with pytest.raises(ValueError, match='supported'):
        Agent(llm, DemoSearch()).answer(QUESTION, [source()])
    assert llm.calls == 2


def test_research_storage_preserves_later_passages_for_followup():
    from research_agent.tools import DemoLLM
    text = 'Generative AI academic performance background. ' * 420 + '\n\n' + PASSAGE
    class ResearchSearch:
        def search(self, query):
            return [{'url': URL, 'title': source().title, 'raw_content': text},
                    {'url': 'https://evidence.example/other', 'raw_content': 'Other student learning outcomes remain uncertain.'}]
    result = Agent(DemoLLM(), ResearchSearch()).run('University learning outcomes')
    stored = Source(**result['sources'][0])
    assert PASSAGE in stored.text and not stored.content_truncated
    class StoredReply(EvidenceReply):
        def complete(self, system, prompt):
            return super().complete(system, prompt).replace('[S7]', '[S1]')
    assert PASSAGE in Agent(StoredReply(), DemoSearch()).answer(QUESTION, [stored])


def test_oversized_complete_passage_is_excluded_instead_of_truncated():
    from research_agent.context import ContextBudget, byte_size
    passage = 'The student learning limitation was ' + 'heterogeneous study designs, ' * 300 + 'which limits inference.'
    llm = EvidenceReply(passage)
    llm.context_budget = ContextBudget(4096, 512)
    agent = Agent(llm, DemoSearch())
    answer = agent.answer(QUESTION, [source(passage)])
    assert 'does not fit' in answer
    assert agent.answer_evidence == ''
    assert agent.answer_diagnostics['retrieval']['budget_excluded_chunks'] == 1
    assert all(byte_size(prompt) <= llm.context_budget.input_bytes for prompt in llm.prompts)


def test_citation_repair_is_shared_across_source_refresh_not_reset():
    class SequenceReply:
        def __init__(self): self.calls = 0
        def complete(self, *args):
            self.calls += 1
            return 'The supplied evidence does not answer this question.' if self.calls == 1 else 'Unsupported causal conclusion. [S7]'
    llm, fetch = SequenceReply(), Fetch()
    agent = Agent(llm, fetch)
    with pytest.raises(ValueError, match='supported'):
        agent.answer(QUESTION, [source('The meta-analysis examined student learning outcomes.')])
    assert llm.calls == 3
    assert len(fetch.calls) == 1


def test_provider_source_refresh_uses_only_exact_registered_raw_content(monkeypatch):
    from research_agent.tools import WebSearch
    calls = []
    class Response:
        def raise_for_status(self): pass
        def json(self):
            return {'results': [
                {'url': 'https://different.example/study', 'raw_content': 'Unrelated result.'},
                {'url': URL, 'content': 'A summary without an original passage.'},
                {'url': URL, 'raw_content': PASSAGE},
            ]}
    monkeypatch.setenv('TAVILY_API_KEY', 'offline-test-key')
    monkeypatch.setattr('research_agent.tools.requests.post', lambda url, **kwargs: calls.append((url, kwargs)) or Response())
    search = WebSearch(['frontiersin.org'], 'advanced')
    assert search.fetch_source(URL, QUESTION)['raw_content'] == PASSAGE
    assert len(calls) == 1
    assert calls[0][1]['json']['query'].startswith(URL)
    assert calls[0][1]['json']['include_raw_content'] is True
    assert calls[0][1]['json']['include_domains'] == ['frontiersin.org']


def test_diagnostics_redact_credentials_and_do_not_include_question_or_source_text():
    from research_agent.followup import diagnostic_location
    stored = source()
    stored.location = 'https://user:credential@example.org/paper?api_key=private&study=1'
    location = diagnostic_location(stored)
    assert 'credential' not in location and 'private' not in location and 'user' not in location
    agent = Agent(EvidenceReply(), DemoSearch())
    agent.answer(QUESTION, [source()])
    assert QUESTION not in str(agent.answer_diagnostics)
    assert PASSAGE not in str(agent.answer_diagnostics)


@pytest.mark.parametrize('suffix', ['', ' \n'])
def test_truncated_source_tail_cannot_be_quoted_as_a_complete_passage(suffix):
    stored = source(PASSAGE+suffix)
    stored.content_truncated = True
    agent = Agent(EvidenceReply(), DemoSearch())
    answer = agent.answer(QUESTION, [stored])
    assert '> ' + PASSAGE not in answer
    assert agent.answer_diagnostics['retrieval']['selected_chunks'] == []


def test_api_exact_question_keeps_session_registry_and_persists_diagnostics(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from backend.main import create_app
    llm, fetch = EvidenceReply(), Fetch()
    monkeypatch.setattr('backend.agents.factory.providers', lambda *args: (llm, fetch))
    with TestClient(create_app(tmp_path / 'sessions.db')) as client:
        sid = client.post('/api/sessions', json={'mode':'live'}).json()['id']
        stored = source('The meta-analysis reviewed student learning outcomes.')
        client.app.state.store.change(sid, lambda d: d.update(status='completed', result={
            'sources':[asdict(stored)], 'report':'A cited meta-analysis reported uncertain learning outcomes [S7].'}))
        response = client.post('/api/chat', json={'session_id':sid, 'question':QUESTION})
        assert response.status_code == 200, response.text
        assert PASSAGE in response.json()['content'] and URL in response.json()['content']
        assert response.json()['diagnostics']['resolved_source_ids'] == ['S7']
        assert response.json()['diagnostics']['fetches'][0]['status'] == 'refreshed'
        loaded = client.get('/api/research/' + sid).json()
        assert loaded['chat'][-1]['diagnostics'] == response.json()['diagnostics']
        assert loaded['result']['sources'] == [asdict(stored)]


def test_api_rejection_preserves_diagnostics_without_committing_failed_chat(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from backend.main import create_app
    class InvalidReply:
        calls = 0
        def complete(self, *args):
            self.calls += 1
            return 'An unsupported conclusion. [S7]'
    llm = InvalidReply()
    monkeypatch.setattr('backend.agents.factory.providers', lambda *args: (llm, DemoSearch()))
    with TestClient(create_app(tmp_path / 'sessions.db')) as client:
        sid = client.post('/api/sessions', json={'mode':'live'}).json()['id']
        client.app.state.store.change(sid, lambda d: d.update(status='completed', result={
            'sources':[asdict(source())], 'report':'Cited source [S7].'}))
        response = client.post('/api/chat', json={'session_id':sid, 'question':QUESTION})
        assert response.status_code == 400
        assert response.json()['diagnostics']['decision'] == 'grounding_rejected'
        assert llm.calls == 2
        assert client.app.state.store.get(sid)['chat_busy'] is False
        assert client.get('/api/research/' + sid).json()['chat'] == []


def test_other_session_source_is_not_used_even_with_a_matching_citation_id(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from backend.main import create_app
    fetch = Fetch()
    monkeypatch.setattr('backend.agents.factory.providers', lambda *args: (EvidenceReply(), fetch))
    with TestClient(create_app(tmp_path / 'sessions.db')) as client:
        a,b = [client.post('/api/sessions', json={'mode':'live'}).json()['id'] for _ in range(2)]
        for sid, stored in [(a,source()),(b,Source('S7','Other source','https://different.example/study','Other evidence.',provenance='extracted_page_text'))]:
            client.app.state.store.change(sid,lambda d: d.update(status='completed',result={'sources':[asdict(stored)],'report':'Citation [S7].'}))
        response=client.post('/api/chat',json={'session_id':b,'question':'Quote the passage in '+URL+' [S7]'})
        assert response.status_code == 200
        assert response.json()['diagnostics']['decision'] == 'source_not_in_session'
        assert PASSAGE not in response.text
        assert fetch.calls == []
        assert client.get('/api/research/'+a).json()['chat'] == []


@pytest.mark.parametrize('provided_url,valid', [(URL,True),('https://different.example/study',False)])
def test_url_metadata_is_checked_and_never_used_as_supporting_evidence(provided_url,valid):
    class Reply:
        calls=0
        def complete(self,*args):
            self.calls+=1
            return PASSAGE+' [S7]\n\nSource URL: '+provided_url
    llm=Reply()
    agent=Agent(llm,DemoSearch())
    if valid:
        answer=agent.answer(QUESTION,[source()])
        assert PASSAGE in answer and URL in answer
        assert llm.calls==1
    else:
        with pytest.raises(ValueError,match='URL'):
            agent.answer(QUESTION,[source()])
        assert llm.calls==2


def test_complete_passage_request_cannot_omit_its_following_qualifying_sentence():
    class Partial:
        calls=0
        def complete(self,*args):
            self.calls+=1
            return PASSAGE.split('. ',1)[0]+'. [S7]'
    llm=Partial()
    with pytest.raises(ValueError,match='complete|qualifier'):
        Agent(llm,DemoSearch()).answer(QUESTION,[source()])
    assert llm.calls==2


def test_standalone_section_heading_selects_its_actual_supporting_paragraph():
    passage='Samples were small and follow-up was brief. Results should be interpreted with care.'
    text='## Introduction\n\nThe meta-analysis assessed generative AI learning outcomes.\n\n## Limitations\n\n'+passage
    agent=Agent(EvidenceReply(passage),DemoSearch())
    answer=agent.answer(QUESTION,[source(text)])
    assert passage in answer
    selected=agent.answer_diagnostics['retrieval']['selected_chunks']
    assert any(c.get('section')=='Limitations' for c in selected)
    assert '> ## Limitations' not in answer


def test_demo_quotes_complete_retrieved_passage_without_dropping_qualifiers():
    from research_agent.tools import DemoLLM
    answer=Agent(DemoLLM(),DemoSearch()).answer(QUESTION,[source()])
    assert PASSAGE in answer
    assert 'OFFLINE DEMO' in answer
    assert URL in answer


def test_report_description_resolves_existing_citation_without_using_report_as_evidence():
    stored=source('A search summary with no original supporting passage.','search_excerpt')
    stored.title='Article'
    fetch=Fetch()
    agent=Agent(EvidenceReply(),fetch)
    report='A cited 2026 meta-analysis described uncertain educational effects [S7].'
    answer=agent.answer(QUESTION,[stored],report=report)
    assert PASSAGE in answer
    assert agent.answer_diagnostics['resolution']=='report_citation'
    assert agent.answer_diagnostics['resolved_source_ids']==['S7']
    assert 'uncertain educational effects' not in agent.answer_evidence
    assert len(fetch.calls)==1


def test_resolved_source_passage_has_priority_over_large_report_and_history():
    passage=' '.join([PASSAGE]*3)
    llm=EvidenceReply(passage)
    llm.context_budget=ContextBudget(4096,512)
    agent=Agent(llm,DemoSearch())
    answer=agent.answer(QUESTION,[source(passage)],report='Old report context. '*2000,
                        history=[{'role':'user','content':'Old chat context. '*1000}])
    assert passage in answer
    from research_agent.core import SYSTEM
    from research_agent.context import byte_size
    assert all(byte_size(SYSTEM+prompt)<=llm.context_budget.input_bytes for prompt in llm.prompts)


def test_named_pdf_retrieval_includes_supporting_pages_beyond_the_first_page():
    name='university-review.pdf'
    pages=[Source('S1',name,name+', page 1','The article introduces student learning outcomes.','pdf',provenance='pdf_text'),
           Source('S7',name,name+', page 2',PASSAGE,'pdf',provenance='pdf_text')]
    agent=Agent(EvidenceReply(),DemoSearch())
    answer=agent.answer('Quote the complete limitations passage from university-review.pdf.',pages)
    assert PASSAGE in answer
    assert agent.answer_diagnostics['resolved_source_ids']==['S1','S7']
    assert '[S7]' in answer
