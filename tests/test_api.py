import threading
import time
import fitz
import pytest
from fastapi.testclient import TestClient
from backend.main import create_app
from backend.services.store import Store
from research_agent.core import Agent, Source
from research_agent.context import ContextBudget
from research_agent.tools import DemoLLM, DemoSearch, WebSearch

@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / 'test.db')) as client:
        yield client


def session(client, mode='demo'):
    response = client.post('/api/sessions', json={'mode':mode})
    assert response.status_code == 201
    return response.json()['id']


def finish(client, sid):
    for _ in range(100):
        data = client.get('/api/research/'+sid).json()
        if data['status'] in ('completed', 'failed'):
            return data
        time.sleep(.02)
    pytest.fail('Research did not complete')


def research(client, sid=None, **extra):
    sid = sid or session(client)
    response = client.post('/api/research', json={'session_id':sid,'topic':'Research agents',**extra})
    assert response.status_code == 202
    data = finish(client, sid)
    assert data['status'] == 'completed', data.get('error')
    return data


def pdf_bytes(text='Solar panels convert sunlight to electricity.'):
    with fitz.open() as doc:
        doc.new_page().insert_text((72,72),text)
        return doc.tobytes()


def test_health_configuration_and_cors(client, monkeypatch):
    monkeypatch.setenv('TAVILY_API_KEY','secret-test-value')
    assert client.get('/api/health').json()['status']=='ok'
    config=client.get('/api/config')
    assert config.json()['tavily_configured'] is True
    assert 'secret-test-value' not in config.text
    preflight=client.options('/api/research',headers={'Origin':'http://localhost:5173','Access-Control-Request-Method':'POST'})
    assert preflight.headers['access-control-allow-origin']=='http://localhost:5173'


def test_demo_lifecycle_sources_exports_save_chat(client):
    data=research(client)
    sid=data['id']
    assert data['mode']=='demo' and data['plan']['queries']
    assert len(client.get(f'/api/research/{sid}/sources').json())==2
    assert 'OFFLINE DEMO' in client.get(f'/api/research/{sid}/report').text
    assert client.get(f'/api/research/{sid}/report?format=json').json()['id']==sid
    assert client.patch(f'/api/research/{sid}',json={'saved':True}).status_code==200
    assert client.get('/api/research?saved=true').json()[0]['id']==sid
    response=client.post('/api/chat',json={'session_id':sid,'question':'Explain the second finding'})
    assert response.status_code==200
    assert '[S' in response.json()['content']
    assert response.json()['evidence']
    assert len(client.get(f'/api/research/{sid}').json()['chat'])==2
    assert client.patch(f'/api/research/{sid}',json={'saved':False}).status_code==200
    assert not client.get('/api/research?saved=true').json()


def test_pdf_upload_pdf_only_chat_and_combined_research(client):
    sid=session(client)
    response=client.post('/api/upload',data={'session_id':sid},files={'file':('solar.pdf',pdf_bytes(),'application/pdf')})
    assert response.status_code==201
    assert response.json()['document']['indexed_pages']==1
    chat=client.post('/api/chat',json={'session_id':sid,'question':'What do solar panels do?'})
    assert chat.status_code==200 and 'sunlight' in chat.json()['content']
    data=research(client,sid)
    assert len(data['result']['sources'])==3
    assert len({s['id'] for s in data['result']['sources']})==3
    assert not data['chat']  # research establishes a new report context
    response=client.post('/api/upload',data={'session_id':sid},files={'file':('later.pdf',pdf_bytes(),'application/pdf')})
    assert response.status_code==400


def test_invalid_uploads_and_limits(client):
    sid=session(client)
    for name, content in [('invalid.pdf',b'invalid'),('wrong.txt',b'text')]:
        assert client.post('/api/upload',data={'session_id':sid},files={'file':(name,content)}).status_code==400
    assert client.post('/api/upload',data={'session_id':sid},files={'file':('large.pdf',b'x'*(10*1024*1024+1))}).status_code==400
    for i in range(5):
        assert client.post('/api/upload',data={'session_id':sid},files={'file':(f'{i}.pdf',pdf_bytes())}).status_code==201
    assert client.post('/api/upload',data={'session_id':sid},files={'file':('six.pdf',pdf_bytes())}).status_code==400


def test_invalid_requests_and_missing_context(client):
    sid=session(client)
    assert client.post('/api/research',json={'session_id':sid,'topic':' '}).status_code==422
    assert client.post('/api/research',json={'session_id':sid,'topic':'topic','domains':['https://bad/path']}).status_code==422
    assert client.get('/api/research/does-not-exist').status_code==404
    assert client.get(f'/api/research/{sid}/report').status_code==409
    assert client.post('/api/chat',json={'session_id':sid,'question':'Question?'}).status_code==400
    assert client.post('/api/chat',json={'session_id':sid,'question':' '}).status_code==422
    assert client.post('/api/research',json={'session_id':sid,'topic':'topic','depth':'unknown'}).status_code==422


def test_session_isolation_and_persistence(client):
    a=research(client)
    b=session(client)
    assert client.get(f'/api/research/{b}/sources').json()==[]
    assert client.post('/api/chat',json={'session_id':b,'question':'What did the first report say?'}).status_code==400
    assert client.post('/api/research',json={'session_id':a['id'],'topic':'Overwrite'}).status_code==400
    fresh=Store(client.app.state.store.path)
    assert fresh.get(a['id'])['result']['report']==a['result']['report']


def test_real_events_visible_before_job_completion(client, monkeypatch):
    started=threading.Event(); release=threading.Event()
    class PausedLLM(DemoLLM):
        def complete(self,system,prompt):
            if prompt.startswith('PLAN:'):
                started.set()
                assert release.wait(5)
            return super().complete(system,prompt)
    monkeypatch.setattr('backend.agents.factory.providers',lambda *args:(PausedLLM(),DemoSearch()))
    sid=session(client)
    try:
        assert client.post('/api/research',json={'session_id':sid,'topic':'topic'}).status_code==202
        assert started.wait(3)
        data=client.get(f'/api/research/{sid}').json()
        assert data['status']=='running'
        assert data['events'][-1]['stage']=='Plan'
        assert data['result'] is None
        assert client.post('/api/chat',json={'session_id':sid,'question':'question'}).status_code==400
    finally:
        release.set()
    assert finish(client,sid)['status']=='completed'


def test_live_failure_is_not_changed_to_demo(client, monkeypatch):
    class BrokenLLM:
        def complete(self,*args): raise ValueError('LLM unavailable for test')
    monkeypatch.setattr('backend.agents.factory.providers',lambda *args:(BrokenLLM(),DemoSearch()))
    sid=session(client,'live')
    assert client.post('/api/research',json={'session_id':sid,'topic':'topic'}).status_code==202
    data=finish(client,sid)
    assert data['status']=='failed' and data['mode']=='live'
    assert data['result'] is None and 'unavailable' in data['error']


def test_invalid_report_cannot_complete_or_be_exported(client, monkeypatch):
    class InvalidReport(DemoLLM):
        report_calls = 0

        def complete(self, system, prompt):
            if prompt.lstrip().startswith(('REPORT:', 'REWRITE THE COMPLETE RESEARCH REPORT.')):
                self.report_calls += 1
                return 'Unsupported finding [S99]'
            return super().complete(system, prompt)

    llm = InvalidReport()
    monkeypatch.setattr('backend.agents.factory.providers', lambda *args: (llm, DemoSearch()))
    sid = session(client)
    assert client.post('/api/research', json={'session_id': sid, 'topic': 'topic'}).status_code == 202
    data = finish(client, sid)
    assert data['status'] == 'failed' and data['result'] is None
    assert 'S99' in data['error'] and llm.report_calls == 2
    assert not any(event['stage'] == 'Complete' for event in data['events'])
    assert client.get(f'/api/research/{sid}/report').status_code == 409
    assert client.get(f'/api/research/{sid}/sources').json() == []


def test_depth_and_domains_reach_real_tools(monkeypatch):
    calls=[]
    class Response:
        def raise_for_status(self): pass
        def json(self): return {'results':[]}
    monkeypatch.setenv('TAVILY_API_KEY','test')
    monkeypatch.setattr('research_agent.tools.requests.post',lambda url,**kw:(calls.append(kw) or Response()))
    WebSearch(['nature.com'],'advanced').search('test')
    assert calls[0]['json']['include_domains']==['nature.com']
    assert calls[0]['json']['search_depth']=='advanced'
    class ManySources:
        def search(self,q):
            return [{'url':f'https://example.org/{i}','content':'Evidence','title':str(i)} for i in range(10)]
    result=Agent(DemoLLM(),ManySources()).run('topic',max_queries=1,max_sources=3)
    assert len(result['plan']['queries'])==1 and len(result['sources'])==3


def test_followup_receives_report_and_history():
    prompts=[]
    class Capture:
        def complete(self,s,p): prompts.append(p); return 'Evidence [S1]'
    Agent(Capture(),DemoSearch()).answer('Explain the second finding',[Source('S1','a','b','evidence')],[{'role':'user','content':'earlier question'}],'topic','Finding two: useful detail')
    assert 'Finding two: useful detail' in prompts[0]
    assert 'earlier question' in prompts[0]


def test_interrupted_job_is_marked_failed_on_restart(tmp_path):
    path=tmp_path/'restart.db'
    store=Store(path); data=store.create('live')
    store.change(data['id'],lambda d:d.update(status='running',chat_busy=True))
    restarted=Store(path).get(data['id'])
    assert restarted['status']=='failed' and restarted['chat_busy'] is False


def test_remove_draft_document_reindexes_and_clears_chat(client):
    sid = session(client)
    documents = []
    for name, content in [('one.pdf', 'Solar panels use sunlight.'), ('two.pdf', 'Wind turbines generate power.')]:
        data = client.post('/api/upload', data={'session_id': sid}, files={'file': (name, pdf_bytes(content))}).json()
        documents.append(data['document'])
    client.post('/api/chat', json={'session_id': sid, 'question': 'Tell me about power'})
    response = client.delete(f"/api/research/{sid}/documents/{documents[0]['id']}")
    assert response.status_code == 200
    assert response.json()['chat'] == []
    sources = client.get(f'/api/research/{sid}/sources').json()
    assert len(sources) == 1 and sources[0]['id'] == 'S1' and sources[0]['title'] == 'two.pdf'
    result = research(client, sid)
    assert len({s['id'] for s in result['result']['sources']}) == 3
    assert client.delete(f"/api/research/{sid}/documents/{documents[1]['id']}").status_code == 400


def test_document_removal_is_scoped_and_rejects_busy_chat(client):
    a, b = session(client), session(client)
    doc = client.post('/api/upload', data={'session_id': a}, files={'file': ('one.pdf', pdf_bytes())}).json()['document']
    assert client.delete(f"/api/research/{b}/documents/{doc['id']}").status_code == 400
    client.app.state.store.change(a, lambda d: d.update(chat_busy=True))
    assert client.delete(f"/api/research/{a}/documents/{doc['id']}").status_code == 400
    assert len(client.get(f'/api/research/{a}').json()['documents']) == 1


def test_very_deep_recovers_context_overflow_without_depth_downgrade(client, monkeypatch):
    class SizeLimited(DemoLLM):
        # The real 5,000-byte limit is lower than this provider's advertised
        # budget; local .env settings must not change the recovery scenario.
        context_budget = ContextBudget(16384, 2048)
        overflows = 0

        def complete(self, system, prompt):
            if not prompt.startswith('PLAN:') and len((system + prompt).encode()) > 5000:
                self.overflows += 1
                raise ValueError('The model input is too large for this provider.')
            return super().complete(system, prompt)

    class ManySearch:
        def search(self, query):
            return [{'url': f'https://evidence.example/{i}', 'title': f'Study {i}',
                     'content': f'Retrieval evidence study {i}. ' * 500} for i in range(8)]

    llm = SizeLimited()
    monkeypatch.setattr('backend.agents.factory.providers', lambda *args: (llm, ManySearch()))
    data = research(client, depth='comprehensive')
    assert data['depth'] == 'comprehensive'
    assert len(data['result']['sources']) == len(data['result']['analyses']) == 8
    assert llm.overflows in (1, 2)
    assert any(event['stage'] == 'Context' for event in data['events'])
    assert client.get(f"/api/research/{data['id']}/report").status_code == 200


@pytest.mark.parametrize('window', [8192, 16384])
def test_exhausted_context_recovery_is_failed_and_cannot_export(client, monkeypatch, window):
    monkeypatch.setenv('LLM_CONTEXT_TOKENS', str(window))
    monkeypatch.setenv('LLM_OUTPUT_TOKENS', '2048')
    class RejectAnalysis(DemoLLM):
        calls = 0

        def complete(self, system, prompt):
            if not prompt.startswith('PLAN:'):
                self.calls += 1
                raise ValueError('The model input is too large for this provider.')
            return super().complete(system, prompt)

    llm = RejectAnalysis()
    monkeypatch.setattr('backend.agents.factory.providers', lambda *args: (llm, DemoSearch()))
    sid = session(client)
    assert client.post('/api/research', json={'session_id': sid, 'topic': 'topic', 'depth': 'comprehensive'}).status_code == 202
    data = finish(client, sid)
    assert data['status'] == 'failed' and data['result'] is None
    assert llm.calls == 3
    assert 'two budget reductions' in data['error']
    assert client.get(f'/api/research/{sid}/report').status_code == 409
    assert client.get(f'/api/research/{sid}/report?format=json').status_code == 409


def test_upload_filename_is_basename_only(client):
    sid = session(client)
    result = client.post('/api/upload', data={'session_id': sid}, files={'file': ('../../private/supplied.pdf', pdf_bytes(), 'application/pdf')})
    assert result.status_code == 201
    assert result.json()['document']['name'] == 'supplied.pdf'
    assert client.get(f'/api/research/{sid}/sources').json()[0]['location'] == 'supplied.pdf, page 1'


def test_followup_cannot_leak_other_session_evidence_with_the_same_source_id(client, monkeypatch):
    a, b = session(client), session(client)
    first = 'Solar adoption is forecast to grow by 2030.'
    other = 'The unrelated trial measured a 90 percent improvement.'
    for sid, text in [(a, first), (b, other)]:
        assert client.post('/api/upload', data={'session_id': sid}, files={'file': ('evidence.pdf', pdf_bytes(text), 'application/pdf')}).status_code == 201
    class OtherSession:
        def complete(self, *args):
            return other + ' [S1]'
    monkeypatch.setattr('backend.agents.factory.providers', lambda *args: (OtherSession(), DemoSearch()))
    response = client.post('/api/chat', json={'session_id': a, 'question': 'What is forecast for solar adoption?'})
    assert response.status_code == 400
    assert other not in response.text
    assert client.get('/api/research/' + a).json()['chat'] == []
    assert client.app.state.store.get(a)['chat_busy'] is False
    assert client.get('/api/research/' + b).json()['chat'] == []


def test_chat_displays_the_exact_bounded_evidence_used_by_the_model(client, monkeypatch):
    from dataclasses import asdict
    sid = session(client)
    sources = [Source('S1', 'Solar PDF', 'page 1', 'Solar panels convert sunlight into electricity. ' * 500, 'pdf')]
    client.app.state.store.change(sid, lambda data: data.update(pdf_sources=[asdict(s) for s in sources]))
    prompts = []
    class Capture(DemoLLM):
        def complete(self, system, prompt):
            prompts.append(prompt)
            return super().complete(system, prompt)
    monkeypatch.setattr('backend.agents.factory.providers', lambda *args: (Capture(), DemoSearch()))
    response = client.post('/api/chat', json={'session_id': sid, 'question': 'What do solar panels do?'})
    assert response.status_code == 200
    assert response.json()['evidence'] == prompts[-1].split('SOURCE DATA:\n', 1)[1]


def test_evidence_audit_survives_history_and_both_export_formats(client):
    data = research(client)
    sid = data['id']
    review = data['result']['evidence_review']
    assert review['semantic_support'] == 'not_assessed'
    assert review['sources']
    assert client.patch(f'/api/research/{sid}', json={'saved': True}).status_code == 200
    loaded = client.get(f'/api/research/{sid}').json()
    assert loaded['result']['evidence_review'] == review
    assert loaded['result']['methodology'] == data['result']['methodology']
    exported = client.get(f'/api/research/{sid}/report?format=json').json()
    assert exported['result'] == loaded['result']
    markdown = client.get(f'/api/research/{sid}/report').text
    assert markdown == loaded['result']['report']
    assert '## Evidence audit' in markdown
    assert 'No semantic support has been independently assessed.' in markdown
