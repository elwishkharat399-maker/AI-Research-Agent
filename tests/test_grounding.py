import pytest

from research_agent.core import Agent, Source, retrieve
from research_agent.grounding import statements
from research_agent.tools import DemoSearch


class Reply:
    def __init__(self, response):
        self.response = response
        self.prompts = []

    def complete(self, system, prompt):
        self.prompts.append(prompt)
        return self.response


FORECAST = 'Researchers expect transparent PV and tandem cells to expand by 2030.'
SOURCES = [Source('S1', 'Solar forecast', 'https://example.org/forecast', FORECAST),
           Source('S2', 'Measured storage', 'https://example.org/storage', 'The study measured storage capacity at 12 MWh.')]


@pytest.mark.parametrize('claim', [
    'Transparent PV and tandem cells are already deployed. [S1]',
    'Solar market share increased by 40%. [S1]',
    'The study measured storage capacity at 12 MWh. [S1]',
    'Transparent PV will expand by 2030. [S1]',
    'Solar market share increased by 40%.',
    'The study measured storage capacity at 12 MWh.',
    FORECAST + ' [S99]',
])
def test_unsupported_followup_claims_are_rejected_after_one_repair(claim):
    llm = Reply(claim)
    with pytest.raises(ValueError):
        Agent(llm, DemoSearch()).answer('Explain solar forecasts and storage', SOURCES)
    assert len(llm.prompts) == 2


def test_valid_forecast_retains_temporal_qualifiers_and_classification():
    llm = Reply(FORECAST + ' [S1]')
    answer = Agent(llm, DemoSearch()).answer('What are the solar forecasts?', SOURCES)
    assert FORECAST in answer and '[S1]' in answer
    assert 'Forecast / uncertainty' in answer
    assert 'already deployed' not in answer
    assert len(llm.prompts) == 1


def test_valid_quantitative_statement_is_accepted_from_its_correct_source():
    quote = SOURCES[1].text
    llm = Reply(quote + ' [S2]')
    answer = Agent(llm, DemoSearch()).answer('What storage capacity did the study measure?', SOURCES)
    assert quote in answer and '[S2]' in answer
    assert 'Observation reported by source' in answer
    assert len(llm.prompts) == 1


def test_relevant_active_report_is_context_but_not_an_independent_source():
    llm = Reply(FORECAST + ' [S1]')
    report = 'The report discusses transparent PV as a forecast [S1].'
    Agent(llm, DemoSearch()).answer('Explain that forecast', SOURCES, report=report)
    assert report in llm.prompts[0]
    bad = Reply('Solar market share increased by 40%. [S1]')
    with pytest.raises(ValueError, match='supported'):
        Agent(bad, DemoSearch()).answer('What happened to market share?', SOURCES,
                                       report='Solar market share increased by 40%. [S1]')


def test_insufficient_evidence_allows_an_explicit_abstention():
    response = 'The supplied evidence does not answer this question.'
    llm = Reply(response)
    assert Agent(llm, DemoSearch()).answer('What clinical outcomes were measured?', SOURCES) == response
    assert len(llm.prompts) == 1


def test_known_source_not_retrieved_for_this_question_cannot_support_a_claim():
    sources = [Source('S1', 'Solar', 'a', 'Solar panels convert sunlight into electricity.'),
               Source('S2', 'Other', 'b', 'Whales live in oceans.')]
    llm = Reply('Whales live in oceans. [S2]')
    with pytest.raises(ValueError, match='retrieved'):
        Agent(llm, DemoSearch()).answer('Explain solar panels and electricity', sources)


def test_negation_and_hypothesis_cannot_be_removed_from_evidence():
    source = Source('S1', 'Trial', 'a', 'The trial did not establish a clinical benefit.')
    with pytest.raises(ValueError, match='supported'):
        Agent(Reply('The trial established a clinical benefit. [S1]'), DemoSearch()).answer('Clinical benefit?', [source])


def test_source_inference_is_labeled_without_becoming_an_observation():
    quote = 'The authors infer that grid storage influences reliability.'
    answer = Agent(Reply(quote + ' [S1]'), DemoSearch()).answer('Grid reliability?', [Source('S1', 'Inference', 'a', quote)])
    assert 'Inference in source' in answer and quote in answer


def test_forecast_heading_context_is_not_labeled_as_an_observed_fact():
    source = Source('S1', 'Outlook', 'a', 'Forecasts:\nTransparent PV expands across buildings by 2030.')
    answer = Agent(Reply('Transparent PV expands across buildings by 2030. [S1]'), DemoSearch()).answer('PV outlook?', [source])
    assert 'Forecast / uncertainty in source' in answer


def test_empty_demo_label_is_not_a_grounded_answer():
    from research_agent.grounding import DEMO_LABEL
    llm = Reply(DEMO_LABEL)
    with pytest.raises(ValueError, match='supported evidence'):
        Agent(llm, DemoSearch()).answer('Solar forecast?', SOURCES)
    assert len(llm.prompts) == 2


def test_grounding_repair_can_succeed_without_extra_provider_calls():
    class Repair:
        def __init__(self):
            self.prompts = []

        def complete(self, system, prompt):
            self.prompts.append(prompt)
            return 'Already deployed. [S1]' if len(self.prompts) == 1 else FORECAST + ' [S1]'

    llm = Repair()
    answer = Agent(llm, DemoSearch()).answer('What is the solar forecast?', SOURCES)
    assert FORECAST in answer
    assert 'Already deployed' not in answer
    assert len(llm.prompts) == 2
    assert 'Grounding validation failed' in llm.prompts[-1]


def test_mixed_web_and_pdf_followup_preserves_both_source_ids():
    sources = [SOURCES[0], Source('S2', 'Storage PDF', 'storage.pdf page 1', SOURCES[1].text, 'pdf')]
    llm = Reply(FORECAST + ' [S1]\n\n' + SOURCES[1].text + ' [S2]')
    agent = Agent(llm, DemoSearch())
    answer = agent.answer('Compare transparent PV forecasts and measured storage capacity', sources)
    assert '[S1]' in answer and '[S2]' in answer
    assert FORECAST in answer and SOURCES[1].text in answer
    assert 'storage.pdf page 1' in agent.answer_evidence
    assert len(llm.prompts) == 1


def test_case_sensitive_quantitative_units_cannot_be_changed():
    source = Source('S1', 'Measurement', 'a', 'The sensor measured power at 12 mW.')
    llm = Reply('The sensor measured power at 12 MW. [S1]')
    with pytest.raises(ValueError, match='supported'):
        Agent(llm, DemoSearch()).answer('What power did the sensor measure?', [source])
    assert len(llm.prompts) == 2


def test_source_quotation_preserves_case_and_literal_bibliography_markers():
    source = Source('S1', 'PDF', 'page 1', 'power was measured at 12 mW in document reference [S99].', 'pdf')
    llm = Reply('Power was measured at 12 mW in document reference \\[S99\\]. [S1]')
    answer = Agent(llm, DemoSearch()).answer('What power was measured?', [source])
    assert 'power was measured at 12 mW' in answer
    assert '\\[S99\\]' in answer
    assert '[S1]' in answer
    assert len(llm.prompts) == 1


@pytest.mark.parametrize('ending', ['?', '...', '!'])
def test_assertion_cannot_replace_source_question_or_uncertain_punctuation(ending):
    source = Source('S1', 'Evidence', 'page 1', 'Storage improves reliability' + ending)
    llm = Reply('Storage improves reliability. [S1]')
    with pytest.raises(ValueError, match='supported'):
        Agent(llm, DemoSearch()).answer('Storage reliability?', [source])
    assert len(llm.prompts) == 2


def test_unchanged_source_question_remains_a_quotation():
    source = Source('S1', 'Evidence', 'page 1', 'Does storage improve reliability?')
    llm = Reply(source.text + ' [S1]')
    assert source.text in Agent(llm, DemoSearch()).answer('Storage reliability?', [source])
    assert len(llm.prompts) == 1


def test_sentence_splitting_preserves_abbreviations_and_decimals():
    # Dr. and title abbreviations
    s1 = "Dr. Jane Smith presented the clinical trial results. A second reviewer confirmed the data."
    assert statements(s1) == [
        "Dr. Jane Smith presented the clinical trial results.",
        "A second reviewer confirmed the data.",
    ]

    # U.S. and national acronyms
    s2 = "The U.S. Department of Energy announced new grants. International partners provided matching funds."
    assert statements(s2) == [
        "The U.S. Department of Energy announced new grants.",
        "International partners provided matching funds.",
    ]

    # e.g. parenthetical examples
    s3 = "Certain renewables, e.g. solar and wind, expanded rapidly. Hydroelectric power remained stable."
    assert statements(s3) == [
        "Certain renewables, e.g. solar and wind, expanded rapidly.",
        "Hydroelectric power remained stable.",
    ]

    # i.e. explanatory abbreviations
    s4 = "The primary metric, i.e. cell conversion efficiency, reached 28.5% in laboratory testing. Durability trials are ongoing."
    assert statements(s4) == [
        "The primary metric, i.e. cell conversion efficiency, reached 28.5% in laboratory testing.",
        "Durability trials are ongoing.",
    ]

    # Decimal numbers in measurements and percentages
    s5 = "Efficiency reached 12.5% in 2023. Costs dropped by 4.2% across regions."
    assert statements(s5) == [
        "Efficiency reached 12.5% in 2023.",
        "Costs dropped by 4.2% across regions.",
    ]

    # Combined complex research sentence with Dr., U.S., e.g., i.e., and decimals
    s6 = "Dr. Alan Turing evaluated 3.5 GHz processors in the U.S. lab, e.g. model A. Further trials (i.e. stress tests) achieved 99.8% stability."
    assert statements(s6) == [
        "Dr. Alan Turing evaluated 3.5 GHz processors in the U.S. lab, e.g. model A.",
        "Further trials (i.e. stress tests) achieved 99.8% stability.",
    ]


def test_grounded_answer_supports_abbreviations_and_decimals():
    quote = "Dr. Smith led the U.S. research trial, e.g. cohort A, achieving 98.5% efficacy (i.e. positive outcome)."
    source = Source("S1", "Clinical Trial", "https://example.org/trial", quote)
    llm = Reply(quote + " [S1]")
    agent = Agent(llm, DemoSearch())
    answer = agent.answer("What were the trial outcomes?", [source])
    assert quote in answer
    assert "[S1]" in answer
    assert len(llm.prompts) == 1


def test_chunk_boundary_preserves_supporting_sentences_and_provenance():
    # Build text where a critical supporting sentence begins around index 1360,
    # crossing the 1200-1400 character slice boundary that previously severed statements.
    intro = "Renewable energy systems expand across industrial and residential applications. " * 17
    critical_sentence = "The experimental tandem solar cell achieved 34.2% efficiency under concentrated illumination."
    conclusion = "Follow-up testing validated temperature coefficients and long-term durability. " * 16
    full_text = intro + critical_sentence + " " + conclusion
    source = Source("S1", "Tandem Breakthrough", "https://example.org/tandem", full_text)

    # 1. Verify retrieve() does not sever the sentence
    retrieved = retrieve("concentrated illumination tandem efficiency", [source], k=10)
    assert critical_sentence in retrieved
    assert "[S1]" in retrieved
    assert "Tandem Breakthrough" in retrieved
    assert "https://example.org/tandem" in retrieved

    # 2. Verify Agent.answer() validates and accepts the quotation across chunk boundaries
    llm = Reply(critical_sentence + " [S1]")
    agent = Agent(llm, DemoSearch())
    answer = agent.answer("What efficiency did the experimental tandem solar cell achieve?", [source])
    assert critical_sentence in answer
    assert "[S1]" in answer
    assert len(llm.prompts) == 1


def test_multiturn_retrieval_does_not_dilute_current_question():
    s1 = Source("S1", "Solar cell efficiency", "https://example.org/solar",
                "Tandem solar cells reach 33% conversion efficiency under standard laboratory testing.")
    s2 = Source("S2", "Battery degradation", "https://example.org/battery",
                "Battery storage degradation occurs over 5000 cycles with cobalt-free lithium iron phosphate chemistry and high temperature thermal management.")

    # Multi-turn history saturated with battery terminology
    history = [
        {"role": "user", "content": "Discuss battery degradation, cobalt usage, cycle degradation, and thermal runaway."},
        {"role": "assistant", "content": "Battery storage degradation occurs over 5000 cycles with cobalt-free lithium iron phosphate chemistry and high temperature thermal management. [S2]"},
    ]

    question = "What is the conversion efficiency of tandem solar cells?"
    topic = "Renewable energy"
    prior = "\n".join(m["content"] for m in history)

    # 1. Demonstrate that unweighted baseline query concatenation dilutes retrieval
    # causing battery keywords to outrank the current question's solar keywords
    diluted_query = topic + " " + prior + " " + question
    diluted_retrieved = retrieve(diluted_query, [s1, s2], k=1)
    assert "[S2]" in diluted_retrieved
    assert "[S1]" not in diluted_retrieved

    # 2. Verify Agent.answer() weights the active question, retrieves S1, and grounds the answer
    llm = Reply("Tandem solar cells reach 33% conversion efficiency under standard laboratory testing. [S1]")
    agent = Agent(llm, DemoSearch())
    answer = agent.answer(question, [s1, s2], history=history, topic=topic)
    assert "[S1]" in answer
    assert "Tandem solar cells reach 33%" in answer
    assert "[S1]" in agent.answer_evidence
    assert len(llm.prompts) == 1

    # 3. Verify that anaphoric questions referring to prior history still retrieve S2
    anaphoric_q = "What is its cycle life and degradation under high temperature?"
    llm_anaphora = Reply("Battery storage degradation occurs over 5000 cycles with cobalt-free lithium iron phosphate chemistry and high temperature thermal management. [S2]")
    agent_anaphora = Agent(llm_anaphora, DemoSearch())
    answer_anaphora = agent_anaphora.answer(anaphoric_q, [s1, s2], history=history, topic=topic)
    assert "[S2]" in answer_anaphora
    assert "[S2]" in agent_anaphora.answer_evidence
