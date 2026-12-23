from research_agent.tools import LLM, WebSearch, DemoLLM, DemoSearch


def providers(mode, depth='deep', domains=None):
    if mode == 'demo':
        return DemoLLM(), DemoSearch()
    return LLM(), WebSearch(include_domains=domains, search_depth='advanced' if depth=='comprehensive' else 'basic')
