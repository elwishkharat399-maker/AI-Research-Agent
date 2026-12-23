from typing import Literal
import re
from pydantic import BaseModel, Field, field_validator

Mode = Literal['demo', 'live']
Depth = Literal['quick', 'deep', 'comprehensive']

class SessionRequest(BaseModel):
    mode: Mode = 'demo'

class ResearchRequest(BaseModel):
    session_id: str
    topic: str = Field(min_length=1, max_length=500)
    depth: Depth = 'deep'
    domains: list[str] = Field(default_factory=list, max_length=5)

    @field_validator('topic')
    @classmethod
    def clean_topic(cls, value):
        if not value.strip():
            raise ValueError('Enter a research topic.')
        return value.strip()

    @field_validator('domains')
    @classmethod
    def clean_domains(cls, domains):
        clean = []
        for domain in domains:
            domain = domain.strip().lower()
            if not re.fullmatch(r'(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}', domain):
                raise ValueError('Use domains such as nature.com, without paths or https://.')
            if domain not in clean:
                clean.append(domain)
        return clean

class ChatRequest(BaseModel):
    session_id: str
    question: str = Field(min_length=1, max_length=2000)

    @field_validator('question')
    @classmethod
    def clean_question(cls, value):
        if not value.strip():
            raise ValueError('Enter a question.')
        return value.strip()

class SaveRequest(BaseModel):
    saved: bool
