import pytest

from research_agent.core import Agent, Source, SYSTEM, check_citations, extract_citation_ids
from research_agent.tools import DemoLLM, DemoSearch
from research_agent.context import ContextBudget


HEADINGS = [
    'Executive summary', 'Research approach', 'Key findings',
    'Comparison and discussion', 'Limitations', 'Conclusion',
]


@pytest.mark.parametrize('whitespace', ['', '\n', '\n  \t'])
def test_demo_report_dispatch_uses_evidence_ids_not_prompt_examples(whitespace):
    prompt = '''REPORT: Topic: arbitrary topic
Valid examples: [S1], [S2], [S3].
Use only these valid source IDs:

S7, S10

SOURCE ANALYSES:
SOURCE S7
A supplied finding [S7].
SOURCE S10
Another supplied finding [S10].

PDF EXCERPTS:
'''
    report = DemoLLM().complete('', whitespace + prompt)
    assert extract_citation_ids(report) == {'S7', 'S10'}
    assert all('## ' + heading in report for heading in HEADINGS)
    assert 'A supplied finding' in report
    assert 'Another supplied finding' in report


@pytest.mark.parametrize('topic,evidence', [
    ('Solar energy', 'Solar panels convert sunlight into electricity.'),
    ('Wind energy', 'Wind turbines convert moving air into electricity.'),
])
def test_demo_pdf_report_preserves_evidence_and_ids(topic, evidence):
    pdf = Source('S1', 'supplied.pdf', 'supplied.pdf, page 1', evidence, 'pdf')
    result = Agent(DemoLLM(), DemoSearch()).run(topic, [pdf])
    body = result['report'].split('## References', 1)[0]
    sources = [Source(**s) for s in result['sources']]
    assert check_citations(body, sources) == {'S1', 'S2', 'S3'}
    assert evidence in body
    assert all('## ' + heading in body for heading in HEADINGS)
    for source, note in zip(sources[1:], result['analyses']):
        assert extract_citation_ids(note) == {source.id}
        assert source.text in note
    assert '[S1] supplied.pdf — supplied.pdf, page 1' in result['report']


@pytest.mark.parametrize('text', ['Evidence [S1] [S10]', 'Evidence 【 S1 】 [ S10 ]'])
def test_valid_citations_are_accepted(text):
    sources = [Source(sid, sid, sid, 'evidence') for sid in ('S1', 'S10')]
    assert check_citations(text, sources) == {'S1', 'S10'}


class ScriptedLLM(DemoLLM):
    """Replace one stage only; every response remains deterministic and offline."""
    def __init__(self, stage, responses):
        self.stage = stage
        self.responses = iter(responses)
        self.prompts = []

    def complete(self, system, prompt):
        intent = prompt.lstrip()
        analysis = intent.startswith(('BATCH SOURCE ANALYSIS', 'REWRITE THE BATCH SOURCE ANALYSIS.'))
        report = intent.startswith(('REPORT:', 'REWRITE THE COMPLETE RESEARCH REPORT.'))
        if (self.stage == 'analysis' and analysis) or (self.stage == 'report' and report):
            self.prompts.append(prompt)
            return next(self.responses)
        return super().complete(system, prompt)


VALID_ANALYSIS = 'SOURCE S1\nRetrieval finding [S1].\n\nSOURCE S2\nLimitation finding [S2].'
VALID_REPORT = '\n\n'.join('## ' + heading + '\nGrounded report 【S1】 [S2]' for heading in HEADINGS)


@pytest.mark.parametrize('bad', [VALID_ANALYSIS + '\nInvented [S99]', 'Only one finding [S1]'])
def test_batch_analysis_repairs_unknown_or_missing_ids_once(bad):
    llm = ScriptedLLM('analysis', [bad, VALID_ANALYSIS])
    result = Agent(llm, DemoSearch()).run('arbitrary topic')
    assert len(llm.prompts) == 2
    assert [extract_citation_ids(note) for note in result['analyses']] == [{'S1'}, {'S2'}]
    assert '[S99]' not in result['report']


@pytest.mark.parametrize('bad', [VALID_ANALYSIS + '\nInvented [S99]', 'Only one finding [S1]'])
def test_batch_analysis_rejects_persistent_validation_failure(bad):
    llm = ScriptedLLM('analysis', [bad, bad])
    agent = Agent(llm, DemoSearch())
    with pytest.raises(ValueError):
        agent.run('arbitrary topic')
    assert len(llm.prompts) == 2
    assert not any(event['stage'] in ('Synthesize', 'Complete') for event in agent.events)


def test_batch_analysis_rejects_unknown_id_introduced_by_repair():
    llm = ScriptedLLM('analysis', ['Missing citations', VALID_ANALYSIS + '\nInvented [S99]'])
    with pytest.raises(ValueError, match='unknown.*|S99'):
        Agent(llm, DemoSearch()).run('arbitrary topic')
    assert len(llm.prompts) == 2


@pytest.mark.parametrize('bad', ['Invented claim [S99]', 'No evidence citation'])
def test_report_repairs_unknown_or_missing_ids_once(bad):
    llm = ScriptedLLM('report', [bad, VALID_REPORT])
    result = Agent(llm, DemoSearch()).run('arbitrary topic')
    assert len(llm.prompts) == 2
    body = result['report'].split('## References', 1)[0]
    assert body == VALID_REPORT.replace('【S1】', '[S1]') + '\n\n'
    assert '[S99]' not in result['report']
    assert 'arbitrary topic' in llm.prompts[1]
    assert 'Retrieval selects document excerpts' in llm.prompts[1]


@pytest.mark.parametrize('bad', ['Invented claim [S99]', 'No evidence citation'])
def test_report_rejects_persistent_validation_failure(bad):
    llm = ScriptedLLM('report', [bad, bad])
    agent = Agent(llm, DemoSearch())
    with pytest.raises(ValueError):
        agent.run('arbitrary topic')
    assert len(llm.prompts) == 2
    assert not any(event['stage'] == 'Complete' for event in agent.events)


def test_report_rejects_unknown_id_introduced_by_repair():
    llm = ScriptedLLM('report', ['Missing citations', 'Claim [S1] and invented [S99]'])
    with pytest.raises(ValueError, match='unknown.*|S99'):
        Agent(llm, DemoSearch()).run('arbitrary topic')
    assert len(llm.prompts) == 2


def test_valid_analysis_and_report_need_no_repair():
    llm = ScriptedLLM('analysis', [VALID_ANALYSIS.replace('[S', '【S').replace(']', '】')])
    result = Agent(llm, DemoSearch()).run('arbitrary topic')
    assert len(llm.prompts) == 1
    assert [extract_citation_ids(note) for note in result['analyses']] == [{'S1'}, {'S2'}]
    llm = ScriptedLLM('report', [VALID_REPORT])
    Agent(llm, DemoSearch()).run('arbitrary topic')
    assert len(llm.prompts) == 1


def test_analysis_split_preserves_repeated_citations_and_multi_digit_ids():
    sources = [Source(sid, sid, sid, 'evidence') for sid in ('S1', 'S10')]
    llm = ScriptedLLM('analysis', [
        '## SOURCE S1\nFirst [S1]. More evidence [S1].\n\n'
        '## SOURCE S10\nOther evidence 【S10】.'
    ])
    notes = Agent(llm, DemoSearch()).analyze_sources('topic', sources)
    assert notes == [
        '## SOURCE S1\nFirst [S1]. More evidence [S1].',
        '## SOURCE S10\nOther evidence [S10].',
    ]


def test_followup_rejects_unknown_citations_and_accepts_abstention():
    class Reply:
        def __init__(self, text):
            self.text = text

        def complete(self, *args):
            return self.text

    sources = [Source('S1', 'document', 'page 1', 'evidence')]
    with pytest.raises(ValueError, match='unknown'):
        Agent(Reply('Claim [S99]'), DemoSearch()).answer('Question?', sources)
    abstention = 'The supplied evidence does not answer this question.'
    assert Agent(Reply(abstention), DemoSearch()).answer('Question?', sources) == abstention


@pytest.mark.parametrize('stage', ['analysis', 'report'])
@pytest.mark.parametrize('bad', ['Invented [S99]', 'No citations'])
def test_demo_can_handle_actual_repair_prompts(stage, bad):
    class FailOnce(DemoLLM):
        calls = 0

        def complete(self, system, prompt):
            intent = prompt.lstrip()
            selected = (
                intent.startswith(('BATCH SOURCE ANALYSIS', 'REWRITE THE BATCH SOURCE ANALYSIS.'))
                if stage == 'analysis' else
                intent.startswith(('REPORT:', 'REWRITE THE COMPLETE RESEARCH REPORT.'))
            )
            if selected:
                self.calls += 1
                if self.calls == 1:
                    return bad
            return super().complete(system, prompt)

    llm = FailOnce()
    result = Agent(llm, DemoSearch()).run('arbitrary topic')
    assert llm.calls == 2
    assert all('## ' + heading in result['report'] for heading in HEADINGS)
    assert '[S99]' not in result['report']


def test_headerless_analysis_preserves_valid_evidence():
    llm = ScriptedLLM('analysis', ['First finding [S1]. Second finding [S2].'])
    result = Agent(llm, DemoSearch()).run('topic')
    assert all(note == 'First finding [S1]. Second finding [S2].' for note in result['analyses'])
    assert len(llm.prompts) == 1


def test_nonconsecutive_pdf_ids_remain_unique_through_report_and_references():
    pdfs = [Source(sid, sid + '.pdf', 'page 1', 'PDF evidence', 'pdf') for sid in ('S2', 'S4')]
    result = Agent(DemoLLM(), DemoSearch()).run('topic', pdfs)
    ids = [source['id'] for source in result['sources']]
    assert ids == ['S2', 'S4', 'S3', 'S5']
    sources = [Source(**s) for s in result['sources']]
    assert check_citations(result['report'].split('## References')[0], sources) == set(ids)
    assert [extract_citation_ids(note) for note in result['analyses']] == [{'S3'}, {'S5'}]
    assert [source.id for source in pdfs] == ['S2', 'S4']
    assert all(f'[{sid}]' in result['report'].split('## References')[1] for sid in ids)


def test_duplicate_pdf_ids_are_rejected():
    pdfs = [Source('S1', name, 'page 1', 'evidence', 'pdf') for name in ('one.pdf', 'two.pdf')]
    with pytest.raises(ValueError, match='unique source IDs'):
        Agent(DemoLLM(), DemoSearch()).run('topic', pdfs)


@pytest.mark.parametrize('response', [VALID_ANALYSIS, 'First finding [S1]. Second finding [S2].'])
def test_small_multi_source_analysis_uses_its_complete_registry_at_hosted_budget(response):
    llm = ScriptedLLM('analysis', [response])
    llm.context_budget = ContextBudget(8192, 2048)
    result = Agent(llm, DemoSearch()).run('topic')
    assert len(llm.prompts) == 1
    assert 'Sources available: S1, S2' in llm.prompts[0]
    assert len(result['analyses']) == 2
    assert extract_citation_ids(result['report']) == {'S1', 'S2'}


@pytest.mark.parametrize('bad', ['Only one finding [S1]', VALID_ANALYSIS + '\nUnknown [S99]'])
@pytest.mark.parametrize('persistent', [False, True])
def test_hosted_budget_repairs_once_against_the_original_batch(bad, persistent):
    llm = ScriptedLLM('analysis', [bad, bad if persistent else VALID_ANALYSIS])
    llm.context_budget = ContextBudget(8192, 2048)
    agent = Agent(llm, DemoSearch())
    if persistent:
        with pytest.raises(ValueError, match='unknown|Missing'):
            agent.run('topic')
        assert not any(event['stage'] == 'Synthesize' for event in agent.events)
    else:
        result = agent.run('topic')
        assert [extract_citation_ids(note) for note in result['analyses']] == [{'S1'}, {'S2'}]
    assert len(llm.prompts) == 2
    assert all('Sources available: S1, S2' in prompt for prompt in llm.prompts)


def test_tight_repair_budget_keeps_original_registry_without_restarting_analysis():
    llm = ScriptedLLM('analysis', ['Unknown [S99]. ' * 100, VALID_ANALYSIS])
    llm.context_budget = ContextBudget(4096, 1536)
    result = Agent(llm, DemoSearch()).run('topic')
    assert len(llm.prompts) == 2
    assert all('Sources available: S1, S2' in prompt for prompt in llm.prompts)
    assert all(len((prompt + SYSTEM).encode()) <= llm.context_budget.input_bytes for prompt in llm.prompts)
    assert '[S99]' not in result['report']
