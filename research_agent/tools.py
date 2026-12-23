import math
import os
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit

import requests

from research_agent.context import ContextBudget, ContextLimitError, ProviderError, byte_size
from research_agent.evidence import canonical_url


def retry_delay(value):
    """Respect short Retry-After values, including HTTP dates, without long sleeps."""
    try:
        delay = float(value)
    except (TypeError, ValueError):
        try:
            delay = (parsedate_to_datetime(value) - datetime.now(timezone.utc)).total_seconds()
        except (TypeError, ValueError, OverflowError):
            delay = 2
    return max(1, delay) if math.isfinite(delay) else 2


def model_request(url, **kwargs):
    """At most two HTTP attempts. Context/auth failures never retry unchanged."""
    for attempt in range(2):
        try:
            response = requests.post(url, **kwargs)
        except (requests.Timeout, requests.ConnectionError):
            if attempt:
                raise
            time.sleep(2)
            continue
        try:
            response.raise_for_status()
            return response
        except requests.HTTPError:
            if attempt or response.status_code not in (429, 500, 502, 503, 504):
                raise
            delay = retry_delay(response.headers.get('Retry-After', '2'))
            if delay > 10:
                raise
            time.sleep(delay)


def endpoint(base, suffix, setting):
    try:
        parsed = urlsplit(base.strip())
        valid = (parsed.scheme in ('http', 'https') and parsed.hostname
                 and not parsed.username and not parsed.password and not parsed.query and not parsed.fragment)
        parsed.port
    except (ValueError, AttributeError):
        valid = False
    if not valid:
        raise ValueError(f'{setting} must be an http(s) URL without credentials, a query or a fragment.')
    base = base.strip().rstrip('/')
    return base if base.endswith(suffix) else base + suffix


def context_http_error(response):
    if response.status_code == 413:
        return True
    if response.status_code not in (400, 422):
        return False
    # Inspect classification only; never return or log the raw body.
    try:
        error = response.json().get('error', {})
        if isinstance(error, dict):
            text = str(error.get('code', '')) + ' ' + str(error.get('message', ''))
        else:
            text = str(error)
        return any(phrase in text.lower() for phrase in (
            'context_length_exceeded', 'maximum context length', 'context window',
            'too many tokens', 'input is too large', 'prompt is too long', 'input length exceeds',
        ))
    except (ValueError, TypeError, AttributeError):
        return False


def model_text(response, provider):
    try:
        data = response.json()
        if not isinstance(data, dict):
            raise ProviderError('The model provider returned an invalid response object.')
        if provider == 'ollama':
            if data.get('done_reason') == 'length' or data.get('done') is False:
                raise ProviderError('The model output was truncated. Increase LLM_OUTPUT_TOKENS within the model context limit.')
            return data['message']['content']
        choice = data['choices'][0]
        if not isinstance(choice, dict):
            raise ProviderError('The model provider returned an invalid response choice.')
        if choice.get('finish_reason') == 'length':
            raise ProviderError('The model output was truncated. Increase LLM_OUTPUT_TOKENS within the model context limit.')
        if choice.get('finish_reason') in ('content_filter', 'tool_calls', 'function_call'):
            raise ProviderError('The model did not complete a text response. Check provider restrictions and chat-model support.')
        return choice['message']['content']
    except ProviderError:
        raise
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise ProviderError('The model provider returned an invalid response. Check the configured chat endpoint.') from exc


class LLM:
    manages_retries = True

    def __init__(self):
        self.provider = os.getenv('LLM_PROVIDER', 'ollama').strip().lower()
        if self.provider not in ('ollama', 'openai_compatible'):
            raise ValueError('LLM_PROVIDER must be ollama or openai_compatible.')
        self.model = os.getenv('LLM_MODEL', 'llama3.2').strip()
        if not self.model:
            raise ValueError('LLM_MODEL must not be empty.')
        self.context_budget = ContextBudget.from_env(self.provider)
        self.request_timeout = 180
        self.token_parameter = os.getenv('LLM_OUTPUT_TOKEN_PARAMETER', 'max_tokens')
        if self.token_parameter not in ('max_tokens', 'max_completion_tokens'):
            raise ValueError('LLM_OUTPUT_TOKEN_PARAMETER must be max_tokens or max_completion_tokens.')
        self.send_temperature = os.getenv('LLM_SEND_TEMPERATURE', 'true').strip().lower()
        if self.send_temperature not in ('true', 'false'):
            raise ValueError('LLM_SEND_TEMPERATURE must be true or false.')

    def complete(self, system, prompt):
        if byte_size(system + prompt) > self.context_budget.input_bytes:
            raise ContextLimitError('The input is too large for the configured model context budget.')
        messages = [{'role': 'system', 'content': system}, {'role': 'user', 'content': prompt}]
        try:
            if self.provider == 'ollama':
                url = endpoint(os.getenv('OLLAMA_BASE_URL', 'http://localhost:11434'), '/api/chat', 'OLLAMA_BASE_URL')
                options = {'num_ctx': self.context_budget.context_tokens, 'num_predict': self.context_budget.output_tokens}
                if self.send_temperature == 'true':
                    options['temperature'] = 0.2
                response = model_request(url, json={'model': self.model, 'messages': messages, 'stream': False, 'options': options}, timeout=self.request_timeout)
                text = model_text(response, self.provider)
            else:
                base = os.getenv('LLM_BASE_URL', '')
                key = os.getenv('LLM_API_KEY', '')
                if not base or not key:
                    raise ValueError('Set LLM_BASE_URL and LLM_API_KEY in .env.')
                url = endpoint(base, '/chat/completions', 'LLM_BASE_URL')
                payload = {'model': self.model, 'messages': messages, self.token_parameter: self.context_budget.output_tokens}
                if self.send_temperature == 'true':
                    payload['temperature'] = 0.2
                response = model_request(url, headers={'Authorization': 'Bearer ' + key}, json=payload, timeout=self.request_timeout)
                text = model_text(response, self.provider)
        except requests.HTTPError as exc:
            response = exc.response
            status = response.status_code if response is not None else None
            if response is not None and context_http_error(response):
                raise ContextLimitError('The model input is too large for this provider context window.') from exc
            reasons = {
                400: 'The model rejected the request. Check supported chat parameters and model configuration.',
                401: 'The model provider rejected the API key. Check LLM_API_KEY.',
                402: 'The model provider has no available credits. Check your provider account.',
                403: 'Access to this model was denied. Check key permissions and model availability.',
                404: 'The model or endpoint was not found. Check LLM_BASE_URL and LLM_MODEL.',
                422: 'The model rejected the request parameters. Check model support and configuration.',
                429: 'The model provider rate limit was reached. Wait for its retry window, then start a new session.',
            }
            raise ProviderError(reasons.get(status, f'The model provider returned HTTP {status}. Retry when the service is available.')) from exc
        except requests.Timeout as exc:
            raise ProviderError('The model request timed out after bounded attempts. Check provider availability.') from exc
        except requests.RequestException as exc:
            raise ProviderError('LLM connection failed. Check the running server, endpoint and provider availability.') from exc
        except (KeyError, IndexError, TypeError, requests.exceptions.JSONDecodeError) as exc:
            raise ProviderError('The model provider returned an invalid response. Check the configured chat endpoint.') from exc
        if not isinstance(text, str) or not text.strip():
            raise ProviderError('The model returned an empty or invalid response.')
        return text


class WebSearch:
    def __init__(self, include_domains=None, search_depth='basic'):
        self.include_domains = include_domains or []
        self.search_depth = search_depth
        self.request_timeout = 45

    def search(self, query):
        key = os.getenv('TAVILY_API_KEY', '')
        if not key:
            raise ValueError('Set TAVILY_API_KEY in .env for live web research.')
        try:
            response = requests.post(
                'https://api.tavily.com/search', headers={'Authorization': 'Bearer ' + key},
                json={'query': query, 'max_results': 4, 'search_depth': self.search_depth,
                      'include_raw_content': True, 'include_domains': self.include_domains}, timeout=self.request_timeout)
            response.raise_for_status()
            results = response.json().get('results', [])
        except (requests.RequestException, ValueError, AttributeError) as exc:
            raise ProviderError('Web search failed. Check Tavily credentials, quota and connectivity.') from exc
        if not isinstance(results, list):
            raise ProviderError('Web search returned an invalid results list.')
        return results

    def fetch_source(self, url, question):
        """Use the existing search/raw-content mechanism for a registered URL.

        Search summaries and other result URLs cannot replace original-source
        passages. This performs one normal, timeout-bounded provider request.
        """
        try:
            parsed = urlsplit(url)
            if (parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username
                    or parsed.password or len(url) > 2048 or any(ord(c) < 32 for c in url)):
                raise ValueError()
            target = canonical_url(url)
        except (ValueError, AttributeError):
            raise ProviderError('The registered source URL is invalid; upload the source as a text PDF.') from None
        results = self.search(url + ' ' + question)
        matching = []
        for item in results:
            if not isinstance(item, dict):
                continue
            try:
                if canonical_url(item.get('url', '')) == target:
                    matching.append(item)
            except (ValueError, AttributeError, TypeError):
                continue
        return max(matching, key=lambda item: len(item.get('raw_content') or '')
                   if isinstance(item.get('raw_content'), str) else 0) if matching else {'url': url, 'raw_content': ''}


class DemoSearch:
    """Synthetic fixtures, not a search engine. No network requests."""
    is_synthetic = True

    def search(self, query):
        return [
            {'title':'Synthetic fixture: retrieval', 'url':'https://example.org/demo-retrieval','raw_content':'Retrieval selects document excerpts relevant to a question. Source identifiers connect findings with evidence. This is synthetic demo data, not published research.'},
            {'title':'Synthetic fixture: limitations', 'url':'https://example.org/demo-limitations','raw_content':'A research assistant should report uncertainty. Search coverage and source quality limit its conclusions. This is synthetic demo data, not published research.'}]


class DemoLLM:
    """Deterministic UI/pipeline exercise; intentionally not an LLM."""
    def complete(self, system, prompt):
        import json
        import re
        prompt = prompt.lstrip()
        if prompt.startswith('PLAN:'):
            return json.dumps({'objective':'Offline demonstration of the research workflow','queries':['retrieval research','research limitations']})
        if prompt.startswith('ANALYZE:'):
            sid = re.search(r'\[S\d+\]',prompt).group()
            return f'Synthetic evidence illustrates retrieval and evidence limitations {sid}.'
        if prompt.startswith(('BATCH SOURCE ANALYSIS', 'REWRITE THE BATCH SOURCE ANALYSIS.')):
            data = prompt.split('SOURCE DATA:', 1)[1].split('PREVIOUS RESPONSE:', 1)[0]
            blocks = re.findall(
                r'^SOURCE (S\d+)\n=+\n(.*?)(?=^=+\nSOURCE S\d+\n=+\n|\Z)',
                data, re.MULTILINE | re.DOTALL,
            )
            notes = []
            for sid, block in blocks:
                evidence = block.split('Evidence:', 1)[1].strip().split('\n', 1)[1]
                # Source text is data; citation-like text in it is not an ID declaration.
                evidence = re.sub(r'\[\s*S\d+\s*\]|【\s*S\d+\s*】', '', evidence)
                notes.append(f'SOURCE {sid}\nRetrieved demo excerpt: {evidence.strip()[:600]} [{sid}]')
            return '\n\n'.join(notes)
        if prompt.startswith(('REPORT:', 'REWRITE THE COMPLETE RESEARCH REPORT.')):
            declaration = re.search(
                r'(?:Use only these valid source IDs:|VALID SOURCE IDS:)\s*\n+(S\d+(?:, S\d+)*)',
                prompt,
            )
            ids = declaration.group(1).split(', ') if declaration else []
            analyses = prompt.split('SOURCE ANALYSES:', 1)[1].split('PDF EXCERPTS:', 1)[0].strip()
            analyses = re.sub(r'(?m)^#{1,6}\s+(SOURCE\s+S\d+)', r'\1', analyses)
            pdfs = prompt.split('PDF EXCERPTS:', 1)[1].split('PREVIOUS REPORT:', 1)[0].strip()
            evidence = '\n\n'.join(part for part in (analyses, pdfs) if part)
            # Use only declared IDs appearing in the evidence, never prompt examples.
            used = set(re.findall(r'\[(S\d+)\]', evidence))
            cite = ' '.join(f'[{sid}]' for sid in ids if sid in used)
            return '\n\n'.join('## '+heading+'\n'+body for heading,body in [
                ('Executive summary','OFFLINE DEMO — supplied excerpts and synthetic web fixtures, not live topic research. '+cite),
                ('Research approach','The demo exercised planning, fixture retrieval, source analysis and synthesis.'),
                ('Key findings',evidence),
                ('Comparison and discussion','The fixtures illustrate evidence retrieval and limitations. '+cite),
                ('Limitations','No live web search or LLM was used. Do not submit this output as real research.'),
                ('Conclusion','Switch to Live mode to research your own topic.')])
        if prompt.startswith('ANSWER:'):
            from research_agent.grounding import DEMO_LABEL
            excerpt = prompt.split('SOURCE DATA:\n')[-1]
            quotes = []
            for sid, body in re.findall(r'^\[(S\d+)\] [^\n]*\n(.*?)(?=^\[S\d+\] |\Z)', excerpt, re.MULTILINE | re.DOTALL):
                # Follow-up retrieval supplies complete units. Keep adjacent
                # qualifiers instead of selecting just the second sentence.
                if body.strip():
                    quotes.append(body.strip() + f' [{sid}]')
            return DEMO_LABEL + '\n\n' + '\n\n'.join(quotes[:4]) if quotes else 'The supplied evidence does not answer this question.'
        excerpt = prompt.split('SOURCE DATA:\n')[-1][:1800]
        return 'OFFLINE DEMO — retrieved excerpts below; no LLM answer was generated.\n\n'+excerpt
