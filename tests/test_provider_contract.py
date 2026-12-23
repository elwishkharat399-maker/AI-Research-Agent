import json
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime

import pytest
import requests

from research_agent.context import ContextBudget, ContextLimitError, ProviderError, byte_size
from research_agent.core import Agent
from research_agent.tools import LLM, DemoSearch, WebSearch, retry_delay


@pytest.fixture(autouse=True)
def provider_config(monkeypatch):
    monkeypatch.setenv('LLM_PROVIDER', 'ollama')
    monkeypatch.setenv('LLM_MODEL', 'fixture-model')
    for name in ('LLM_CONTEXT_TOKENS', 'LLM_OUTPUT_TOKENS', 'LLM_OUTPUT_TOKEN_PARAMETER', 'LLM_SEND_TEMPERATURE'):
        monkeypatch.delenv(name, raising=False)


def response(status=200, payload=None, retry_after=None):
    result = requests.Response()
    result.status_code = status
    result._content = json.dumps(payload if payload is not None else {'message': {'content': 'Evidence [S1]'}}).encode()
    if retry_after is not None:
        result.headers['Retry-After'] = retry_after
    return result


@pytest.mark.parametrize('status,error', [
    (413, 'private-provider-details'),
    (400, {'code': 'context_length_exceeded', 'message': 'private-provider-details'}),
    (400, 'input length exceeds context window'),
    (422, {'message': 'maximum context length exceeded'}),
])
def test_size_errors_are_classified_without_retrying_unchanged(monkeypatch, status, error):
    calls = []
    monkeypatch.setattr('research_agent.tools.requests.post', lambda *args, **kw: calls.append(kw) or response(status, {'error': error}))
    with pytest.raises(ContextLimitError) as exc:
        LLM().complete('system', 'prompt')
    assert 'private-provider-details' not in str(exc.value)
    assert len(calls) == 1


@pytest.mark.parametrize('status', [400, 401, 402, 403, 404, 422])
def test_non_context_errors_fail_fast_and_do_not_leak_details(monkeypatch, status):
    calls = []
    # Auth failures stay auth failures even if their body mentions a context window.
    error = {'message': 'context window private-provider-details'} if status in (401, 403) else 'private-provider-details'
    monkeypatch.setattr('research_agent.tools.requests.post', lambda *args, **kw: calls.append(1) or response(status, {'error': error}))
    with pytest.raises(ProviderError) as exc:
        LLM().complete('system', 'prompt')
    assert not isinstance(exc.value, ContextLimitError)
    assert 'private-provider-details' not in str(exc.value)
    assert len(calls) == 1


@pytest.mark.parametrize('status', [429, 500, 502, 503, 504])
def test_transient_http_error_recovers_in_two_attempts(monkeypatch, status):
    responses = iter([response(status, {'error': 'private'}, '0'), response()])
    delays = []
    monkeypatch.setattr('research_agent.tools.requests.post', lambda *args, **kw: next(responses))
    monkeypatch.setattr('research_agent.tools.time.sleep', delays.append)
    assert LLM().complete('system', 'prompt') == 'Evidence [S1]'
    assert delays == [1]


def test_agent_does_not_multiply_transport_rate_limit_attempts(monkeypatch):
    calls, delays = [], []
    monkeypatch.setattr('research_agent.tools.requests.post', lambda *args, **kw: calls.append(1) or response(429, {'error': 'private'}, '60'))
    monkeypatch.setattr('research_agent.tools.time.sleep', delays.append)
    with pytest.raises(ProviderError, match='rate limit'):
        Agent(LLM(), DemoSearch()).run('topic')
    assert calls == [1] and delays == []


@pytest.mark.parametrize('error', [requests.Timeout('private endpoint'), requests.ConnectionError('private endpoint')])
def test_network_failures_have_bounded_attempts_and_safe_messages(monkeypatch, error):
    calls, delays = [], []

    def post(*args, **kwargs):
        calls.append(1)
        raise error

    monkeypatch.setattr('research_agent.tools.requests.post', post)
    monkeypatch.setattr('research_agent.tools.time.sleep', delays.append)
    with pytest.raises(ProviderError) as exc:
        LLM().complete('system', 'prompt')
    assert len(calls) == 2 and delays == [2]
    assert 'private endpoint' not in str(exc.value)


@pytest.mark.parametrize('payload', [[], 'wrong', {'message': {}}, {'message': {'content': None}}, {'message': {'content': ''}}])
def test_invalid_ollama_responses_are_rejected(monkeypatch, payload):
    monkeypatch.setattr('research_agent.tools.requests.post', lambda *args, **kw: response(payload=payload))
    with pytest.raises(ProviderError, match='invalid|empty'):
        LLM().complete('system', 'prompt')


def test_invalid_json_is_not_exposed(monkeypatch):
    result = response()
    result._content = b'private invalid provider response'
    monkeypatch.setattr('research_agent.tools.requests.post', lambda *args, **kw: result)
    with pytest.raises(ProviderError, match='invalid response') as exc:
        LLM().complete('system', 'prompt')
    assert 'private invalid' not in str(exc.value)


@pytest.mark.parametrize('provider,key', [('openai_compatible', 'LLM_API_KEY'), ('tavily', 'TAVILY_API_KEY')])
def test_missing_credentials_make_no_request(monkeypatch, provider, key):
    monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr('research_agent.tools.requests.post', lambda *a, **kw: pytest.fail('Unexpected network request'))
    if provider == 'tavily':
        with pytest.raises(ValueError, match='TAVILY_API_KEY'):
            WebSearch().search('topic')
    else:
        monkeypatch.setenv('LLM_PROVIDER', provider)
        with pytest.raises(ValueError, match='LLM_API_KEY'):
            LLM().complete('system', 'prompt')


@pytest.mark.parametrize('setting,value', [
    ('LLM_PROVIDER', 'unsupported'), ('LLM_MODEL', ''), ('LLM_CONTEXT_TOKENS', 'no'),
    ('LLM_CONTEXT_TOKENS', '1000'), ('LLM_OUTPUT_TOKENS', '90000'),
    ('LLM_SEND_TEMPERATURE', 'sometimes'), ('LLM_OUTPUT_TOKEN_PARAMETER', 'wrong'),
])
def test_invalid_configuration_fails_before_network(monkeypatch, setting, value):
    monkeypatch.setenv(setting, value)
    with pytest.raises(ValueError):
        LLM()


@pytest.mark.parametrize('url', ['ftp://provider.example', 'https://user:private@provider.example', 'https://provider.example?key=private', 'not a url'])
def test_invalid_endpoint_does_not_expose_url_or_credentials(monkeypatch, url):
    monkeypatch.setenv('OLLAMA_BASE_URL', url)
    with pytest.raises(ValueError, match='OLLAMA_BASE_URL') as exc:
        LLM().complete('system', 'prompt')
    assert 'private' not in str(exc.value)


def test_provider_specific_limits_output_parameters_and_existing_endpoint(monkeypatch):
    calls = []
    monkeypatch.setenv('LLM_PROVIDER', 'openai_compatible')
    monkeypatch.setenv('LLM_BASE_URL', 'https://provider.example/v1/chat/completions')
    monkeypatch.setenv('LLM_API_KEY', 'mock-only')
    monkeypatch.setenv('LLM_CONTEXT_TOKENS', '12288')
    monkeypatch.setenv('LLM_OUTPUT_TOKENS', '1536')
    monkeypatch.setenv('LLM_OUTPUT_TOKEN_PARAMETER', 'max_completion_tokens')
    monkeypatch.setenv('LLM_SEND_TEMPERATURE', 'false')
    monkeypatch.setattr('research_agent.tools.requests.post', lambda url, **kw: calls.append((url, kw)) or response(payload={'choices': [{'message': {'content': 'Evidence [S1]'}}]}))
    llm = LLM()
    assert llm.complete('system', 'prompt') == 'Evidence [S1]'
    assert llm.context_budget.context_tokens == 12288
    assert calls[0][0] == 'https://provider.example/v1/chat/completions'
    assert calls[0][1]['json']['max_completion_tokens'] == 1536
    assert 'temperature' not in calls[0][1]['json']
    assert calls[0][1]['timeout'] == 180


def test_oversized_unicode_request_is_rejected_before_http(monkeypatch):
    monkeypatch.setenv('LLM_CONTEXT_TOKENS', '4096')
    monkeypatch.setenv('LLM_OUTPUT_TOKENS', '512')
    monkeypatch.setattr('research_agent.tools.requests.post', lambda *a, **kw: pytest.fail('Unexpected network request'))
    with pytest.raises(ContextLimitError):
        LLM().complete('system', '界' * 2000)
    assert byte_size('界' * 2000) == 6000


def test_default_budgets_differ_by_provider():
    assert ContextBudget.from_env('ollama').context_tokens == 16384
    assert ContextBudget.from_env('openai_compatible').context_tokens == 8192


def test_retry_after_handles_dates_invalid_and_nonfinite_values():
    assert 25 <= retry_delay(format_datetime(datetime.now(timezone.utc) + timedelta(seconds=30))) <= 30
    assert retry_delay('bad') == 2
    assert retry_delay('nan') == 2
    assert retry_delay('-10') == 1


@pytest.mark.parametrize('provider,payload', [
    ('ollama', {'message': {'content': 'Partial [S1]'}, 'done_reason': 'length'}),
    ('ollama', {'message': {'content': 'Partial [S1]'}, 'done': False}),
    ('openai_compatible', {'choices': [{'message': {'content': 'Partial [S1]'}, 'finish_reason': 'length'}]}),
])
def test_truncated_provider_output_cannot_be_mistaken_for_completion(monkeypatch, provider, payload):
    monkeypatch.setenv('LLM_PROVIDER', provider)
    monkeypatch.setenv('LLM_BASE_URL', 'https://provider.example/v1')
    monkeypatch.setenv('LLM_API_KEY', 'mock-only')
    monkeypatch.setattr('research_agent.tools.requests.post', lambda *args, **kw: response(payload=payload))
    with pytest.raises(ProviderError, match='truncated.*LLM_OUTPUT_TOKENS'):
        LLM().complete('system', 'prompt')


@pytest.mark.parametrize('reason', ['content_filter', 'tool_calls', 'function_call'])
def test_noncompleted_chat_response_cannot_be_treated_as_a_report(monkeypatch, reason):
    monkeypatch.setenv('LLM_PROVIDER', 'openai_compatible')
    monkeypatch.setenv('LLM_BASE_URL', 'https://provider.example/v1')
    monkeypatch.setenv('LLM_API_KEY', 'mock-only')
    calls = []
    def incomplete(*args, **kwargs):
        calls.append(kwargs)
        return response(payload={'choices': [{'message': {'content': 'Partial [S1]'}, 'finish_reason': reason}]})
    monkeypatch.setattr('research_agent.tools.requests.post', incomplete)
    with pytest.raises(ProviderError, match='did not complete a text response'):
        LLM().complete('system', 'prompt')
    assert len(calls) == 1
