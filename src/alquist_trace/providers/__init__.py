"""LLM providers: given the messages of a conversation, return the answer text and usage.

    provider = make()                       # LLM_PROVIDER, default openai
    reply = provider.complete([{'role': 'system', 'content': ...}, {'role': 'user', 'content': ...}])

Messages are OpenAI-style dicts (role system | user | assistant). Built-ins:

  openai      any OpenAI-compatible endpoint: LLM_BASE_URL, LLM_API_KEY, LLM_MODEL (hosted models, vLLM, routers)
  anthropic   the Anthropic API: ANTHROPIC_API_KEY, LLM_MODEL
  file        no model call: the answer is read from a file (LLM_ANSWER_FILE), to review a policy made elsewhere

A new provider is one class with `__init__(**options)` and `complete(messages) -> Reply`, plus one line in
PROVIDERS (or a `register(name, cls)` call from your own code). Its module is imported only when it is used.
A provider that streams also has `stream(messages, on_delta) -> Reply`, calling `on_delta(answer, reasoning)` with
the new text of each as it arrives; the run then shows the answer while it is written (openai does).
"""

from __future__ import annotations

import importlib
import os
from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class Reply:
    text: str
    model: str = ''  # the model that answered, as the provider reports it
    stop: str = ''  # finish reason as the provider reports it
    usage: dict = field(default_factory=dict)  # input_tokens, output_tokens, ... when the provider gives them


class Provider(Protocol):
    def complete(self, messages: list[dict]) -> Reply: ...


class ProviderError(RuntimeError):
    """A provider is unknown or not configured."""


# name -> class, or 'module:Class' imported on first use (so an SDK that is not installed only matters when used)
PROVIDERS: dict[str, str | type] = {
    'anthropic': 'alquist_trace.providers.anthropic:AnthropicProvider',
    'file': 'alquist_trace.providers.file:FileProvider',
    'openai': 'alquist_trace.providers.openai:OpenAIProvider',
}


def register(name: str, cls: type) -> None:
    PROVIDERS[name] = cls


def make(name: str | None = None, **options) -> Provider:
    """The provider `name` (default $LLM_PROVIDER, else openai), built with `options`."""
    name = name or os.environ.get('LLM_PROVIDER') or 'openai'
    if name not in PROVIDERS:
        raise ProviderError(f'unknown provider {name!r}; known: {", ".join(sorted(PROVIDERS))}')
    cls = PROVIDERS[name]
    if isinstance(cls, str):
        module, attr = cls.split(':')
        cls = getattr(importlib.import_module(module), attr)
    return cls(**options)


def setting(name: str, value: str | None = None, *, required: bool = True) -> str | None:
    """An option given in code, else the environment variable `name`; ProviderError when required and missing."""
    value = value or os.environ.get(name) or None
    if value is None and required:
        raise ProviderError(f'{name} is not set')
    return value
