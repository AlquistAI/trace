"""LLM providers: built-ins by name, a custom one with one class and one registration line."""

import json

import httpx
import openai
import pytest

from alquist_trace import providers
from alquist_trace.providers import Reply

MESSAGES = [{'role': 'system', 'content': 'You write Rego.'}, {'role': 'user', 'content': 'Write the policy.'}]


def test_a_custom_provider_needs_one_class_and_one_registration_line(monkeypatch):
    monkeypatch.setattr(providers, 'PROVIDERS', dict(providers.PROVIDERS))

    class Echo:
        def __init__(self, **options):
            self.options = options

        def complete(self, messages):
            return Reply(text=messages[-1]['content'], model='echo')

    providers.register('echo', Echo)

    reply = providers.make('echo').complete(MESSAGES)
    assert reply.text == 'Write the policy.' and reply.model == 'echo'


def test_the_file_provider_answers_with_a_pre_generated_file(tmp_path):
    answer = tmp_path / 'answer.md'
    answer.write_text('package demo\n\nallow := true\n', encoding='utf-8')

    reply = providers.make('file', path=answer).complete(MESSAGES)

    assert reply.text == 'package demo\n\nallow := true\n'
    assert reply.usage == {}


def test_the_file_provider_takes_its_path_from_the_environment(tmp_path, monkeypatch):
    answer = tmp_path / 'answer.md'
    answer.write_text('from env', encoding='utf-8')
    monkeypatch.setenv('LLM_ANSWER_FILE', str(answer))

    assert providers.make('file').complete(MESSAGES).text == 'from env'


def test_the_openai_compatible_provider_is_configured_by_environment(monkeypatch):
    monkeypatch.delenv('LLM_MODEL', raising=False)
    with pytest.raises(providers.ProviderError, match='LLM_MODEL'):
        providers.make('openai')


def test_an_unknown_provider_names_the_known_ones():
    with pytest.raises(providers.ProviderError, match='anthropic, file, openai'):
        providers.make('nope')


def test_the_default_provider_comes_from_the_environment(tmp_path, monkeypatch):
    answer = tmp_path / 'answer.md'
    answer.write_text('ok', encoding='utf-8')
    monkeypatch.setenv('LLM_PROVIDER', 'file')
    monkeypatch.setenv('LLM_ANSWER_FILE', str(answer))

    assert providers.make().complete(MESSAGES).text == 'ok'


def test_the_hosted_openai_endpoint_needs_a_key(monkeypatch):
    for name in ('LLM_BASE_URL', 'LLM_API_KEY', 'OPENAI_API_KEY'):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv('LLM_MODEL', 'some-model')
    with pytest.raises(providers.ProviderError, match='LLM_API_KEY'):
        providers.make('openai')

    monkeypatch.setenv('LLM_BASE_URL', 'http://localhost:8000/v1')  # a local server may go without one
    assert providers.make('openai').model == 'some-model'


def sse(*chunks: dict) -> bytes:
    return b''.join(f'data: {json.dumps(c)}\n\n'.encode() for c in chunks) + b'data: [DONE]\n\n'


def chunk(delta: dict | None = None, finish: str | None = None, usage: dict | None = None) -> dict:
    choices = [] if delta is None else [{'index': 0, 'delta': delta, 'finish_reason': finish}]
    return {'id': 'c', 'object': 'chat.completion.chunk', 'created': 0, 'model': 'served-model', 'choices': choices, 'usage': usage}


def test_the_openai_compatible_provider_streams_the_answer_and_the_reasoning_a_server_sends_apart(monkeypatch):
    monkeypatch.setenv('LLM_MODEL', 'some-model')
    monkeypatch.setenv('LLM_BASE_URL', 'http://localhost:8000/v1')
    sent = []

    def server(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        body = sse(
            chunk({'role': 'assistant', 'reasoning_content': 'Think'}),
            chunk({'reasoning_content': 'ing.'}),
            chunk({'content': 'package '}),
            chunk({'content': 'demo'}, finish='stop'),
            chunk(usage={'prompt_tokens': 12, 'completion_tokens': 5, 'total_tokens': 17}),
        )
        return httpx.Response(200, content=body, headers={'content-type': 'text/event-stream'})

    provider = providers.make('openai')
    provider.client = openai.OpenAI(
        base_url='http://localhost:8000/v1', api_key='none', http_client=httpx.Client(transport=httpx.MockTransport(server))
    )
    deltas = []

    reply = provider.stream(MESSAGES, lambda answer, reasoning: deltas.append((answer, reasoning)))

    assert deltas == [('', 'Think'), ('', 'ing.'), ('package ', ''), ('demo', '')]
    assert (reply.text, reply.model, reply.stop) == ('package demo', 'served-model', 'stop')
    assert reply.usage == {'input_tokens': 12, 'output_tokens': 5}
    assert sent[0]['stream'] is True and sent[0]['stream_options'] == {'include_usage': True}
    assert provider.complete(MESSAGES).text == 'package demo'  # the same call without anyone watching
