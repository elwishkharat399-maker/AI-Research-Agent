"""Synthetic articles: these fixtures do not describe the live Frontiers paper."""
from dataclasses import asdict

import pytest

from research_agent.context import ContextBudget, byte_size
from research_agent.core import Agent, Source, quote_source_text, retrieval_header
from research_agent.followup import retrieve_passages
from research_agent.tools import DemoSearch


URL = 'https://journal.example/2026/learning_review'
TITLE = '2026 meta-analysis of generative AI and university students learning outcomes'
QUESTION = ("What limitations does the cited 2026 meta-analysis report about the effects of generative AI on "
            "university students' learning outcomes? Quote the complete supporting passage from the retrieved "
            "source, preserving the original qualifiers, and provide the source URL.")
LIMITATIONS = ('The included studies used small convenience samples and short observation periods. '
               'Differences in intervention design limited comparability. These constraints mean that the '
               'pooled estimates should be interpreted cautiously; they do not establish durable causal effects.')
METADATA = (TITLE + '. This article reports effects on learning outcomes, academic performance and critical '
            'thinking. Article source URL, supporting passage, original qualifiers, and citation metadata.')
ABSTENTION = 'The supplied evidence does not answer this question.'


def article(heading='## Limitations', separator='\n\n', limitations=LIMITATIONS):
    # Publisher front matter and repeated footer titles share more query words
    # than the authors' actual caveats. The full passage fits a small budget.
    methods = '\n\n'.join(
        f'Extraction record {i} followed a predefined protocol. Reviewers assigned categories '
        'and reconciled coding disagreements. This is synthetic background material.'
        for i in range(300))
    return ('# Synthetic article\n\n## Summary\n\n' + METADATA + '\n\n## Methods\n\n' + methods
            + '\n\n' + heading + separator + limitations + '\n\n## References\n\n'
            + '\n\n'.join(prefix + ': ' + METADATA for prefix in ['Citation', 'Short title', 'Article title']))


def stored(text):
    return Source('S1', TITLE, URL, text, provenance='extracted_page_text')


def retrieve(text, budget=900):
    return retrieve_passages(QUESTION, [stored(text)], budget, retrieval_header, quote_source_text,
                             complete_paragraphs=True)


@pytest.mark.parametrize('heading', [
    '## Limitations',
    '4.3 Limitations of this study',
    '### Strengths and limitations',
    'Research limitations',
    '4.3 Limitations and future directions',
    '4 Limitations',
])
@pytest.mark.parametrize('separator', ['\n\n', '\n'])
def test_limitations_passage_precedes_high_overlap_title_metadata(heading, separator):
    text = article(heading, separator)
    evidence, trace = retrieve(text)
    assert LIMITATIONS in evidence
    selected = trace['selected_chunks'][0]
    assert text[selected['start']:selected['end']] == LIMITATIONS
    assert 'limitation' in selected['section'].lower()
    assert byte_size(evidence) <= 900
    assert trace['evidence_budget_bytes'] == 900
    assert trace['selected_evidence_bytes'] == byte_size(evidence)


def test_nested_limitations_subsection_keeps_its_parent_scope():
    text = article('## Discussion\n\n### Limitations\n\n#### Study design')
    evidence, trace = retrieve(text)
    assert LIMITATIONS in evidence
    assert trace['selected_chunks'][0]['section_path'] == ['Synthetic article', 'Discussion', 'Limitations', 'Study design']
    assert trace['selected_chunks'][0]['intent_priority'] > 0


def test_indented_crlf_heading_is_not_exported_as_supporting_evidence():
    text = article('  ## Limitations  ', '\r\n').replace('\n\n', '\r\n\r\n')
    evidence, trace = retrieve(text)
    assert LIMITATIONS in evidence
    assert '## Limitations' not in evidence
    assert trace['heading_only_excluded_chunks'] > 0
    assert text[trace['selected_chunks'][0]['start']:trace['selected_chunks'][0]['end']] == LIMITATIONS


def test_other_questions_keep_question_ranking_without_limitations_priority():
    evidence, trace = retrieve_passages('What learning outcomes did the article report?', [stored(article())],
                                        900, retrieval_header, quote_source_text, complete_paragraphs=True)
    assert METADATA in evidence
    assert trace['ranking'] == 'question_and_section_tfidf'
    assert all(chunk['intent_priority'] == 0 for chunk in trace['selected_chunks'])


def test_heading_without_blank_line_is_framing_not_part_of_required_quote():
    agent = Agent(QuoteIfRetrieved(), DemoSearch())
    answer = agent.answer(QUESTION, [stored('## Limitations\n' + LIMITATIONS)])
    assert LIMITATIONS in answer
    assert '## Limitations' not in agent.answer_evidence
    assert len(agent.llm.requests) == 1


def test_numbered_prose_is_preserved_as_a_complete_paragraph():
    paragraph = '4.3 percent of records had missing data. This limitation prevents firm conclusions.'
    evidence, trace = retrieve('## Limitations\n\n' + paragraph)
    assert paragraph in evidence
    assert trace['heading_only_excluded_chunks'] == 1
    assert trace['selected_chunks'][0]['passage_bytes'] == byte_size(paragraph)


@pytest.mark.parametrize('paragraph', [
    'Limitations were not assessed\nbecause the study lacked follow-up data.',
    '4.3 percent of records had missing data\nwhich limited generalization of the estimates.',
])
def test_wrapped_prose_cannot_be_mistaken_for_a_heading_and_lose_qualifiers(paragraph):
    evidence, trace = retrieve('## Discussion\n\n' + paragraph)
    assert paragraph in evidence
    assert trace['heading_only_excluded_chunks'] == 1
    assert trace['selected_chunks'][0]['section'] == 'Discussion'


class QuoteIfRetrieved:
    context_budget = ContextBudget(4096, 512)

    def __init__(self, passage=LIMITATIONS):
        self.passage = passage
        self.requests = []

    def complete(self, system, prompt):
        self.requests.append((system, prompt))
        evidence = prompt.split('SOURCE DATA:\n', 1)[1]
        return self.passage + ' [S1]' if self.passage in evidence else ABSTENTION


def test_refreshed_large_article_keeps_complete_quote_url_and_small_prompt_budget():
    text = article('4.3 Limitations of this study')
    assert byte_size(text) > 40000
    original = stored('Only a search summary is available.')
    original.provenance = 'search_excerpt'
    before = asdict(original)

    class Fetch:
        calls = 0

        def fetch_source(self, url, question):
            self.calls += 1
            assert url == URL and question == QUESTION
            return {'url': URL, 'raw_content': text}

    llm, search = QuoteIfRetrieved(), Fetch()
    agent = Agent(llm, search)
    report = 'A cited 2026 meta-analysis assessed educational effects [S1].'
    answer = agent.answer(QUESTION, [original], report=report)
    assert LIMITATIONS in answer and URL in answer and '[S1]' in answer
    assert asdict(original) == before
    assert search.calls == len(llm.requests) == 1
    assert agent.answer_diagnostics['fetches'][0]['status'] == 'refreshed'
    assert agent.answer_diagnostics['decision'] == 'grounded_quotation'
    assert all(byte_size(system + prompt) <= llm.context_budget.input_bytes for system, prompt in llm.requests)


def test_irrelevant_title_matches_do_not_replace_missing_authors_limitations():
    text = '# Synthetic article\n\n## Summary\n\n' + METADATA + '\n\n## Methods\n\nReviewers assigned coding labels.'
    agent = Agent(QuoteIfRetrieved(), DemoSearch())
    answer = agent.answer(QUESTION, [stored(text)])
    assert answer.startswith(ABSTENTION)
    assert LIMITATIONS not in answer
    assert agent.answer_diagnostics['decision'] == 'model_abstained'
    assert 'No limitations section heading was recognized' in answer
    assert 'does not establish' in answer


@pytest.mark.parametrize('reply', [
    LIMITATIONS.replace('should be interpreted cautiously', 'are conclusive'),
    LIMITATIONS.split('. ', 1)[0] + '.',
    'Whales swim through oceans.',
])
def test_section_selection_does_not_relax_exact_quote_grounding(reply):
    class Invalid(QuoteIfRetrieved):
        def complete(self, system, prompt):
            self.requests.append((system, prompt))
            return reply + ' [S1]'

    llm = Invalid()
    text = article() + '\n\nWhales swim through oceans.'
    with pytest.raises(ValueError, match='supported|complete|qualifier'):
        Agent(llm, DemoSearch()).answer(QUESTION, [stored(text)])
    assert len(llm.requests) == 2


def test_oversized_authors_paragraph_is_reported_even_when_short_metadata_fits():
    long_paragraph = ' '.join([LIMITATIONS] * 30)
    agent = Agent(QuoteIfRetrieved(long_paragraph), DemoSearch())
    answer = agent.answer(QUESTION, [stored(article(limitations=long_paragraph))])
    assert answer.startswith(ABSTENTION)
    assert 'limitations section' in answer.lower() and 'budget' in answer.lower()
    trace = agent.answer_diagnostics['retrieval']
    assert trace['intent_budget_excluded_chunks'] >= 1
    assert trace['intent_selected_chunks'] == 0
    assert trace['highest_ranked_excluded_chunks'][0]['reason'] == 'exceeds_total_budget'
    assert trace['highest_ranked_excluded_chunks'][0]['block_bytes'] > trace['evidence_budget_bytes']
    assert byte_size(agent.answer_evidence) <= trace['evidence_budget_bytes']
