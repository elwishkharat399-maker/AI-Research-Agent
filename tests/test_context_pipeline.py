import json

import pytest

from research_agent.core import Agent, Source, extract_citation_ids
from research_agent.tools import DemoLLM, DemoSearch
from research_agent.context import ContextBudget, byte_size, ContextLimitError
from research_agent.core import retrieve, SYSTEM


class ManySources:
    def search(self, query):
        return [
            {'url': f'https://evidence.example/study/{i}', 'title': f'Study {i}',
             'raw_content': (f'Retrieval evidence from study {i}. Limitations include study design. ' * 250)}
            for i in range(8)
        ]


class SizeLimitedDemo(DemoLLM):
    """Offline provider with a smaller real input limit than its configuration."""
    def __init__(self, limit=5000):
        self.limit = limit
        self.requests = []
        self.overflows = 0

    def complete(self, system, prompt):
        self.requests.append((system, prompt))
        if prompt.lstrip().startswith('PLAN:'):
            return json.dumps({'objective': 'Compare evidence', 'queries': [f'retrieval {i}' for i in range(5)]})
        if len((system + prompt).encode()) > self.limit:
            self.overflows += 1
            raise ValueError('The model input is too large for this provider.')
        return super().complete(system, prompt)


@pytest.mark.parametrize('max_queries,max_sources', [(3, 6), (5, 8)])
def test_large_depth_recovers_without_dropping_sources(max_queries, max_sources):
    llm = SizeLimitedDemo()
    # Model a provider whose real limit is below its advertised budget,
    # independently of the developer's local provider configuration.
    llm.context_budget = ContextBudget(16384, 2048)
    result = Agent(llm, ManySources()).run('retrieval evidence', max_queries=max_queries, max_sources=max_sources)
    assert len(result['sources']) == max_sources
    assert len(result['analyses']) == max_sources
    assert len(result['plan']['queries']) == max_queries
    assert llm.overflows in (1, 2)
    assert len(llm.requests) <= 64
    assert any(event['stage'] == 'Context' for event in result['events'])
    assert extract_citation_ids(result['report']) == {source['id'] for source in result['sources']}


@pytest.mark.parametrize('max_queries,max_sources', [(3, 6), (5, 8)])
def test_large_depth_prevents_overflow_when_configured_budget_fits(monkeypatch, max_queries, max_sources):
    monkeypatch.setenv('LLM_CONTEXT_TOKENS', '4096')
    monkeypatch.setenv('LLM_OUTPUT_TOKENS', '512')
    llm = SizeLimitedDemo()
    agent = Agent(llm, ManySources())
    result = agent.run('retrieval evidence', max_queries=max_queries, max_sources=max_sources)
    assert len(result['sources']) == len(result['analyses']) == max_sources
    assert len(result['plan']['queries']) == max_queries
    assert llm.overflows == agent.context_reductions == 0
    assert len(llm.requests) <= 64
    assert all(byte_size(system + prompt) <= ContextBudget(4096, 512).input_bytes
               for system, prompt in llm.requests)
    assert all(source['id'] in extract_citation_ids(note)
               for source, note in zip(result['sources'], result['analyses']))
    assert extract_citation_ids(result['report']) == {source['id'] for source in result['sources']}


def test_context_recovery_exhaustion_is_actionable_and_bounded():
    llm = SizeLimitedDemo(limit=1)
    agent = Agent(llm, ManySources())
    with pytest.raises(ValueError, match='context|Context|input budget'):
        agent.run('retrieval evidence', max_queries=5, max_sources=8)
    assert llm.overflows <= 3
    assert len(llm.requests) <= 64
    assert not any(event['stage'] == 'Complete' for event in agent.events)


@pytest.mark.parametrize('source_count', [6, 8])
@pytest.mark.parametrize('window', [4096, 8192, 16384])
def test_every_stage_respects_configured_budget_with_large_pdf_corpus(source_count, window):
    llm = SizeLimitedDemo(limit=1000000)
    llm.context_budget = ContextBudget(window, 512)
    pdfs = [Source(f'S{i + 1}', 'Long supplied PDF', f'page {i + 1}', 'Retrieval evidence 界. ' * 500, 'pdf') for i in range(50)]
    result = Agent(llm, ManySources()).run('retrieval evidence', pdfs, max_queries=5, max_sources=source_count)
    assert len(result['sources']) == 50 + source_count
    assert len(result['analyses']) == source_count
    assert all(byte_size(system + prompt) <= llm.context_budget.input_bytes for system, prompt in llm.requests)
    assert all(byte_size(note) <= 1024 for note in result['analyses'])
    report_prompt = next(prompt for _, prompt in llm.requests if prompt.startswith('REPORT:'))
    pdf_context = report_prompt.split('PDF EXCERPTS:', 1)[1]
    assert byte_size(pdf_context) <= 1801
    assert 'S50' not in report_prompt  # Registry size must not inflate synthesis.


@pytest.mark.parametrize('stage', ['analysis', 'report'])
def test_citation_repair_does_not_repeat_unbounded_prior_response(stage):
    class VerboseFailure(SizeLimitedDemo):
        failed = False

        def complete(self, system, prompt):
            selected = prompt.startswith('BATCH SOURCE ANALYSIS') if stage == 'analysis' else prompt.startswith('REPORT:')
            if selected and not self.failed:
                self.failed = True
                self.requests.append((system, prompt))
                return 'Unsupported prose. ' * 300 + '[S99]'
            return super().complete(system, prompt)

    llm = VerboseFailure(limit=1000000)
    llm.context_budget = ContextBudget(4096, 512)
    result = Agent(llm, ManySources()).run('retrieval evidence', max_queries=5, max_sources=8)
    repairs = [prompt for _, prompt in llm.requests if prompt.startswith('REWRITE')]
    assert len(repairs) == 1
    marker = 'PREVIOUS RESPONSE:' if stage == 'analysis' else 'PREVIOUS REPORT:'
    assert byte_size(repairs[0].split(marker, 1)[1]) <= 513
    assert all(byte_size(system + prompt) <= llm.context_budget.input_bytes for system, prompt in llm.requests)
    assert '[S99]' not in result['report']


def test_absurd_provider_output_fails_instead_of_entering_repair():
    class Unbounded(DemoLLM):
        def complete(self, system, prompt):
            return 'x' * 100000

    with pytest.raises(ValueError, match='output budget'):
        Agent(Unbounded(), ManySources()).run('topic')


def test_retrieval_prioritizes_distinct_relevant_sources_with_byte_bounds():
    sources = [
        Source('S1', 'Relevant one', 'page 1', 'Solar panels electricity. ' * 200),
        Source('S2', 'Relevant two', 'page 2', 'Solar electricity conversion. ' * 100),
        Source('S3', 'Irrelevant', 'page 3', 'Ocean marine habitats. ' * 100),
    ]
    context = retrieve('solar electricity', sources, k=2, max_bytes=4000)
    assert '[S1]' in context and '[S2]' in context and '[S3]' not in context
    assert byte_size(context) <= 4000


def test_malformed_search_results_and_tracking_duplicates_are_handled_honestly():
    class MixedSearch:
        def search(self, query):
            return [None, [], {'url': 'not a URL', 'content': 'bad'},
                    {'url': 'https://evidence.example/a?utm_source=one', 'content': 'Retrieval evidence'},
                    {'url': 'https://EVIDENCE.example/a?utm_source=two#fragment', 'content': 'Duplicate'},
                    {'url': 'https://evidence.example/b', 'content': ['malformed']},
                    {'url': 'https://evidence.example/c', 'content': 'Independent evidence'}]

    result = Agent(DemoLLM(), MixedSearch()).run('retrieval')
    assert len(result['sources']) == 2
    assert result['sources'][0]['location'] == 'https://evidence.example/a?utm_source=one'


@pytest.mark.parametrize('results', [[], [{'url': 'https://evidence.example/one', 'content': 'Evidence'}], {'results': []}])
def test_insufficient_or_malformed_evidence_never_completes(results):
    class Search:
        def search(self, query):
            return results

    agent = Agent(DemoLLM(), Search())
    with pytest.raises(ValueError, match='at least two'):
        agent.run('topic')
    assert not any(event['stage'] == 'Complete' for event in agent.events)


def test_followup_history_and_report_are_bounded_with_unicode():
    llm = SizeLimitedDemo(limit=1000000)
    llm.context_budget = ContextBudget(4096, 512)
    sources = [Source('S1', 'PDF', 'page 1', 'Retrieval evidence 界. ' * 500, 'pdf')]
    answer = Agent(llm, ManySources()).answer('retrieval?', sources,
        history=[{'role': 'user', 'content': 'old 界' * 1000}] * 20, report='old report ' * 10000)
    assert '[S1]' in answer
    assert len(llm.requests) == 1
    assert byte_size(''.join(llm.requests[0])) <= llm.context_budget.input_bytes


def test_research_stops_at_time_budget_before_search(monkeypatch):
    clock = [0]
    monkeypatch.setattr('research_agent.core.time.monotonic', lambda: clock[0])

    class SlowPlan(DemoLLM):
        def complete(self, system, prompt):
            clock[0] = 1000
            return super().complete(system, prompt)

    class NoSearch:
        def search(self, query):
            pytest.fail('Search must not run after the deadline')

    with pytest.raises(ValueError, match='time budget'):
        Agent(SlowPlan(), NoSearch()).run('topic')


def test_total_logical_call_budget_is_enforced(monkeypatch):
    monkeypatch.setenv('LLM_MAX_CALLS', '4')
    llm = SizeLimitedDemo(limit=1000000)
    llm.context_budget = ContextBudget(4096, 512)
    with pytest.raises(ValueError, match='model-call budget'):
        Agent(llm, ManySources()).run('retrieval evidence', max_queries=5, max_sources=8)
    assert len(llm.requests) == 4


@pytest.mark.parametrize('window', [8192, 16384])
def test_overflow_recovery_splits_batches_with_large_metadata(window):
    class LongMetadata(ManySources):
        def search(self, query):
            results = super().search(query)
            for index, source in enumerate(results):
                source['title'] = f'Study {index} ' + 'Long title ' * 40
                source['url'] = f'https://evidence.example/{index}/' + 'long-path-' * 80
            return results

    llm = SizeLimitedDemo()
    llm.context_budget = ContextBudget(window, 2048)
    result = Agent(llm, LongMetadata()).run('retrieval evidence', max_queries=5, max_sources=8)
    assert len(result['sources']) == len(result['analyses']) == 8
    assert llm.overflows <= 2
    assert any('Splitting the analysis batch' in event['detail'] for event in result['events'])
    assert len(llm.requests) <= 64


@pytest.mark.parametrize('window', [8192, 16384])
def test_context_exhaustion_sends_three_distinct_bounded_analysis_requests(window):
    class RejectAnalysis(DemoLLM):
        def __init__(self):
            self.context_budget = ContextBudget(window, 2048)
            self.requests = []

        def complete(self, system, prompt):
            if prompt.startswith(('BATCH SOURCE ANALYSIS', 'REWRITE')):
                self.requests.append(system + prompt)
                raise ContextLimitError('The model input is too large for this provider.')
            return super().complete(system, prompt)

    llm = RejectAnalysis()
    agent = Agent(llm, DemoSearch())
    with pytest.raises(ContextLimitError, match='two budget reductions'):
        agent.run('topic')
    sizes = [byte_size(request) for request in llm.requests]
    assert len(sizes) == 3
    assert sizes[0] > sizes[1] > sizes[2]
    assert all(size <= llm.context_budget.input_bytes for size in sizes)
    assert not any(event['stage'] == 'Complete' for event in agent.events)


def test_minimum_context_budget_fails_without_retrying_an_unchanged_request():
    class RejectMinimum(DemoLLM):
        context_budget = ContextBudget(4096, 1536)
        calls = 0

        def complete(self, system, prompt):
            if prompt.startswith('BATCH SOURCE ANALYSIS'):
                self.calls += 1
                raise ContextLimitError('The model input is too large for this provider.')
            return super().complete(system, prompt)

    llm = RejectMinimum()
    with pytest.raises(ContextLimitError, match='minimum input budget'):
        Agent(llm, DemoSearch()).run('topic')
    assert llm.calls == 1


def test_a_source_registered_outside_the_actual_batch_is_still_rejected():
    class WrongRegistry(DemoLLM):
        context_budget = ContextBudget(4096, 512)

        def __init__(self):
            self.requests = []

        def complete(self, system, prompt):
            if prompt.startswith(('BATCH SOURCE ANALYSIS', 'REWRITE THE BATCH')):
                self.requests.append(prompt)
                return 'First source [S1]. Second source [S2]. Unprovided source [S3].'
            return super().complete(system, prompt)

    llm = WrongRegistry()
    agent = Agent(llm, ManySources())
    with pytest.raises(ValueError, match='unknown.*S3'):
        agent.run('retrieval evidence', max_sources=8)
    assert len(llm.requests) == 2
    assert all('Sources available: S1, S2\n' in prompt for prompt in llm.requests)
    assert not any(event['stage'] in ('Synthesize', 'Complete') for event in agent.events)


def test_repair_context_exhaustion_never_restarts_smaller_analysis_batches():
    class RejectRepair(DemoLLM):
        context_budget = ContextBudget(8192, 2048)

        def __init__(self):
            self.requests = []

        def complete(self, system, prompt):
            if prompt.startswith(('BATCH SOURCE ANALYSIS', 'REWRITE THE BATCH')):
                self.requests.append(prompt)
                if prompt.startswith('REWRITE'):
                    raise ContextLimitError('The model input is too large for this provider.')
                return 'Missing evidence citations'
            return super().complete(system, prompt)

    llm = RejectRepair()
    agent = Agent(llm, ManySources())
    with pytest.raises(ContextLimitError, match='repair input budget|two budget reductions'):
        agent.run('retrieval evidence', max_sources=8)
    assert sum(prompt.startswith('BATCH SOURCE ANALYSIS') for prompt in llm.requests) == 1
    assert len(llm.requests) <= 4
    assert not any(event['stage'] in ('Synthesize', 'Complete') for event in agent.events)
