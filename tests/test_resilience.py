import requests
import pytest
from research_agent.core import Agent
from research_agent.tools import LLM, DemoLLM, DemoSearch


def test_wrapped_json_plan_is_used():
    class Wrapped(DemoLLM):
        def complete(self, system, prompt):
            return 'Here is the plan:\n{"objective":"Targeted question", "queries":["specific query"]}\nDone.' if prompt.startswith('PLAN:') else super().complete(system, prompt)
    result = Agent(Wrapped(), DemoSearch()).run('topic')
    assert result['plan']['queries'] == ['specific query']
    assert not any('fallback' in event['detail'] for event in result['events'])


def failure(status, retry_after='0'):
    response = requests.Response()
    response.status_code = status
    response.headers['Retry-After'] = retry_after
    response._content = b'{"error":"private-provider-details"}'
    return response


def test_short_model_rate_limit_is_retried_once(monkeypatch):
    ok = requests.Response()
    ok.status_code = 200
    ok._content = b'{"message":{"content":"Evidence [S1]"}}'
    responses = iter([failure(429), ok])
    delays = []
    monkeypatch.setenv('LLM_PROVIDER', 'ollama')
    monkeypatch.setattr('research_agent.tools.requests.post', lambda *a, **kw: next(responses))
    monkeypatch.setattr('research_agent.tools.time.sleep', delays.append)
    assert LLM().complete('system', 'prompt') == 'Evidence [S1]'
    assert delays == [1]


def test_long_limit_is_actionable_without_exposing_provider_details(monkeypatch):
    monkeypatch.setenv('LLM_PROVIDER', 'ollama')
    monkeypatch.setattr('research_agent.tools.requests.post', lambda *a, **kw: failure(429, '60'))
    with pytest.raises(ValueError, match='rate limit') as error:
        LLM().complete('system', 'prompt')
    assert 'private-provider-details' not in str(error.value)


def test_model_auth_error_is_not_retried(monkeypatch):
    calls = []
    monkeypatch.setenv('LLM_PROVIDER', 'ollama')
    monkeypatch.setattr('research_agent.tools.requests.post', lambda *a, **kw: (calls.append(1) or failure(401)))
    with pytest.raises(ValueError, match='rejected the API key'):
        LLM().complete('system', 'prompt')
    assert len(calls) == 1
