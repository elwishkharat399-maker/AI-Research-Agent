"""Conservative input accounting when a provider tokenizer is unavailable.

UTF-8 bytes upper-bound tokens for common byte/subword tokenizers. Reserve output
tokens and chat framing separately. This deliberately underuses context rather
than assuming every hosted model has Ollama's window; configure the actual model
limits in the environment. Provider rejection remains authoritative.
"""
from dataclasses import dataclass
import os

MIN_INPUT_BYTES = 2048


class ContextLimitError(ValueError):
    """Input cannot fit the configured or provider-observed context window."""


class ProviderError(ValueError):
    """Safe provider error; never contains raw HTTP bodies or credential values."""


class BatchBudgetError(ContextLimitError):
    """A batch must be split to preserve minimum per-source evidence."""


def byte_size(text):
    return len(text.encode('utf-8'))


def clip(text, limit):
    return text.encode('utf-8')[:max(0, limit)].decode('utf-8', errors='ignore')


def env_integer(name, default, minimum, maximum):
    try:
        value = int(os.getenv(name, str(default)))
    except ValueError:
        raise ValueError(f'{name} must be an integer.') from None
    if not minimum <= value <= maximum:
        raise ValueError(f'{name} must be between {minimum} and {maximum}.')
    return value


@dataclass(frozen=True)
class ContextBudget:
    context_tokens: int = 16384
    output_tokens: int = 2048
    safety_tokens: int = 512

    def __post_init__(self):
        if self.context_tokens < 4096 or self.output_tokens < 256 or self.input_bytes < MIN_INPUT_BYTES:
            raise ValueError('Context budget must leave at least 2048 input bytes and 256 output tokens.')

    @property
    def input_bytes(self):
        return self.context_tokens - self.output_tokens - self.safety_tokens

    @classmethod
    def from_env(cls, provider=None):
        provider = provider or os.getenv('LLM_PROVIDER', 'ollama').strip().lower()
        window = env_integer('LLM_CONTEXT_TOKENS', 8192 if provider == 'openai_compatible' else 16384, 4096, 1048576)
        output = env_integer('LLM_OUTPUT_TOKENS', 2048, 256, window - MIN_INPUT_BYTES - 512)
        return cls(window, output)


def is_context_error(error):
    # Typed adapters are preferred; retain compatibility with older/custom adapters.
    return isinstance(error, ContextLimitError) or (
        not isinstance(error, ProviderError) and any(
            phrase in str(error).lower() for phrase in (
                'input is too large', 'context_length_exceeded', 'maximum context length',
            )
        )
    )


def compact_cited_text(text, limit, citation_ids):
    """Shorten validated notes while retaining their original citation provenance."""
    if byte_size(text) <= limit:
        return text
    footer = '\n[analysis excerpt shortened] ' + ' '.join(f'[{sid}]' for sid in sorted(citation_ids))
    if byte_size(footer) >= limit:
        raise ContextLimitError('The input budget cannot preserve citation provenance. Increase LLM_CONTEXT_TOKENS.')
    excerpt = clip(text, limit - byte_size(footer)).rstrip()
    # Avoid leaving a half-written citation after clipping.
    if excerpt.rfind('[') > excerpt.rfind(']'):
        excerpt = excerpt[:excerpt.rfind('[')].rstrip()
    return excerpt + footer
