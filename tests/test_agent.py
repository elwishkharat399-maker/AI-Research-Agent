import json
import fitz
import pytest
from research_agent.core import Agent, Source, pdf_sources, retrieve, check_citations
from research_agent.tools import DemoLLM, DemoSearch, LLM, WebSearch


def test_complete_pipeline_and_followup():
    agent = Agent(DemoLLM(),DemoSearch())
    result = agent.run('Research agents')
    assert len(result['sources']) == 2
    assert '## References' in result['report']
    assert {e['stage'] for e in result['events']} >= {'Plan','Search','Retrieve','Analyze','Synthesize','Complete'}
    sources = [Source(**s) for s in result['sources']]
    assert '[S1]' in agent.answer('What is retrieval?',sources)


def test_pdf_extraction_and_empty():
    doc = fitz.open()
    doc.new_page().insert_text((72,72),'Solar power converts sunlight into electricity.')
    sources = pdf_sources(doc.tobytes(),'solar.pdf')
    assert sources[0].location == 'solar.pdf, page 1'
    assert 'sunlight' in retrieve('solar',sources)
    with pytest.raises(ValueError):
        pdf_sources(b'not a pdf','broken.pdf')
    empty = fitz.open()
    empty.new_page()
    with pytest.raises(ValueError,match='No extractable'):
        pdf_sources(empty.tobytes(),'scan.pdf')


def test_retrieval_relevance():
    sources = [Source('S1','Solar','page 1','Solar panels convert sunlight.'),Source('S2','Oceans','page 2','Ocean tides and marine habitats.')]
    assert '[S2]' in retrieve('marine ocean',sources,k=1)


def test_unknown_and_missing_citations():
    sources = [Source('S1','a','b','c')]
    with pytest.raises(ValueError,match='unknown'):
        check_citations('Claim [S99]',sources)
    with pytest.raises(ValueError,match='did not cite'):
        check_citations('Unsupported',sources)


def test_failed_search_does_not_fake_success():
    class Broken:
        def search(self,q):
            raise RuntimeError('failure')
    with pytest.raises(ValueError,match='at least two'):
        Agent(DemoLLM(),Broken()).run('topic')


def test_fallback_plan():
    class BadPlan(DemoLLM):
        def complete(self,s,p):
            return 'bad json' if p.startswith('PLAN:') else super().complete(s,p)
    result = Agent(BadPlan(),DemoSearch()).run('topic')
    assert len(result['plan']['queries']) == 3
    assert any('fallback' in e['detail'] for e in result['events'])


def test_pdf_ids_and_web_ids_unique():
    result = Agent(DemoLLM(),DemoSearch()).run('topic',[Source('S1','pdf','page 1','evidence','pdf')])
    ids = [s['id'] for s in result['sources']]
    assert len(ids)==len(set(ids))==3


def test_http_adapters(monkeypatch):
    calls=[]
    class Response:
        def raise_for_status(self): pass
        def json(self):
            return {'message':{'content':'ok'},'choices':[{'message':{'content':'ok'}}],'results':[{'url':'https://example.org'}]}
    def post(url,**kwargs):
        calls.append((url,kwargs))
        return Response()
    monkeypatch.setattr('research_agent.tools.requests.post',post)
    monkeypatch.setenv('LLM_PROVIDER','ollama')
    assert LLM().complete('system','prompt') == 'ok'
    assert calls[-1][1]['json']['stream'] is False
    monkeypatch.setenv('LLM_PROVIDER','openai_compatible')
    monkeypatch.setenv('LLM_BASE_URL','https://example.org/v1')
    monkeypatch.setenv('LLM_API_KEY','test')
    assert LLM().complete('system','prompt') == 'ok'
    assert calls[-1][0].endswith('/v1/chat/completions')
    monkeypatch.setenv('TAVILY_API_KEY','test')
    assert WebSearch().search('topic')
    assert calls[-1][1]['json']['include_raw_content'] is True


def test_topic_and_context_validation():
    agent=Agent(DemoLLM(),DemoSearch())
    with pytest.raises(ValueError): agent.run(' ')
    with pytest.raises(ValueError): agent.answer('question',[])


def test_streamlit_demo(monkeypatch):
    from streamlit.testing.v1 import AppTest
    from pathlib import Path
    prompts = []
    original = DemoLLM.complete
    def capture(self, system, prompt):
        if prompt.lstrip().startswith('ANSWER:'):
            prompts.append(prompt)
        return original(self, system, prompt)
    monkeypatch.setattr(DemoLLM, 'complete', capture)
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1] / 'app.py')).run(timeout=30)
    assert not app.exception
    app.text_input[0].set_value('Research agents')
    next(b for b in app.button if b.label=='Start research').click()
    app.run(timeout=30)
    assert not app.exception
    assert app.session_state['result']['sources']
    app.chat_input[0].set_value('What are the limitations?').run(timeout=30)
    assert not app.exception
    assert len(app.session_state['chat'])==2
    # Report context is intentionally bounded, especially with the hosted 8K
    # envelope. Verify that real report content reaches the prompt, without
    # requiring the entire report to bypass the context safeguard.
    summary = app.session_state['result']['report'].split('## Research approach')[0]
    assert 'Current report:\n' + summary in prompts[0]
    assert '## Research approach' in prompts[0].split('Current report:\n')[1].split('\nHistory:')[0]
