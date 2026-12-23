"""Reuse the existing agent; no duplicated orchestration."""
from research_agent.core import Agent
from backend.tools.providers import providers

BUDGETS = {
    'quick': {'max_queries': 1, 'max_sources': 3},
    'deep': {'max_queries': 3, 'max_sources': 6},
    'comprehensive': {'max_queries': 5, 'max_sources': 8},
}


def make_agent(mode, depth='deep', domains=None, emit=None):
    llm, search = providers(mode, depth, domains)
    return Agent(llm, search, emit)
