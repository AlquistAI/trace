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


def picky_server(sent: list, rejects: str):
    """A fake OpenAI-compatible server that rejects `stream_options`, and with rejects='stream' streaming too."""

    def server(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        sent.append(body)
        if 'stream_options' in body:
            return httpx.Response(400, json={'error': {'message': 'Unrecognized request argument: stream_options', 'type': 'invalid_request_error'}})
        if body.get('stream') and rejects == 'stream':
            return httpx.Response(400, json={'error': {'message': 'Streaming is not supported', 'type': 'invalid_request_error'}})
        if body.get('stream'):
            stream = sse(chunk({'role': 'assistant', 'content': 'package '}), chunk({'content': 'demo'}, finish='stop'))
            return httpx.Response(200, content=stream, headers={'content-type': 'text/event-stream'})
        message = {'role': 'assistant', 'content': 'package demo'}
        return httpx.Response(
            200,
            json={
                'id': 'c',
                'object': 'chat.completion',
                'created': 0,
                'model': 'served-model',
                'choices': [{'index': 0, 'message': message, 'finish_reason': 'stop'}],
                'usage': {'prompt_tokens': 12, 'completion_tokens': 5, 'total_tokens': 17},
            },
        )

    return server


def picky_provider(monkeypatch, sent: list, rejects: str):
    monkeypatch.setenv('LLM_MODEL', 'some-model')
    monkeypatch.setenv('LLM_BASE_URL', 'http://localhost:8000/v1')
    provider = providers.make('openai')
    http = httpx.Client(transport=httpx.MockTransport(picky_server(sent, rejects)))
    provider.client = openai.OpenAI(base_url='http://localhost:8000/v1', api_key='none', max_retries=0, http_client=http)
    return provider


def variants(sent: list) -> list[tuple[bool, bool]]:
    """(streams, asks for usage) of each request the server got."""
    return [(bool(s.get('stream')), 'stream_options' in s) for s in sent]


def test_a_server_that_rejects_stream_options_still_streams_the_answer_without_usage(monkeypatch):
    sent = []
    provider = picky_provider(monkeypatch, sent, rejects='stream_options')
    deltas = []

    reply = provider.stream(MESSAGES, lambda answer, reasoning: deltas.append(answer))

    assert deltas == ['package ', 'demo']
    assert (reply.text, reply.model, reply.stop, reply.usage) == ('package demo', 'served-model', 'stop', {})
    assert variants(sent) == [(True, True), (True, False)]
    provider.stream(MESSAGES, lambda answer, reasoning: None)  # a later turn goes straight to what works
    assert variants(sent[2:]) == [(True, False)]


def test_a_server_that_rejects_streaming_gets_a_plain_completion_with_the_answer_at_the_end(monkeypatch):
    sent = []
    provider = picky_provider(monkeypatch, sent, rejects='stream')
    deltas = []

    reply = provider.stream(MESSAGES, lambda answer, reasoning: deltas.append(answer))

    assert deltas == []
    assert (reply.text, reply.model, reply.stop) == ('package demo', 'served-model', 'stop')
    assert reply.usage == {'input_tokens': 12, 'output_tokens': 5}
    assert variants(sent) == [(True, True), (True, False), (False, False)]
    provider.stream(MESSAGES, lambda answer, reasoning: None)
    assert variants(sent[3:]) == [(False, False)]


def test_a_bad_request_after_streaming_has_worked_is_an_error_not_a_reason_to_stop_streaming(monkeypatch):
    sent = []
    provider = picky_provider(monkeypatch, sent, rejects='stream_options')
    provider.stream(MESSAGES, lambda answer, reasoning: None)
    too_long = httpx.Response(400, json={'error': {'message': 'The prompt is too long for the context window'}})
    http = httpx.Client(transport=httpx.MockTransport(lambda request: sent.append(json.loads(request.content)) or too_long))
    provider.client = openai.OpenAI(base_url='http://localhost:8000/v1', api_key='none', max_retries=0, http_client=http)

    with pytest.raises(openai.BadRequestError):
        provider.stream(MESSAGES, lambda answer, reasoning: None)

    assert variants(sent[2:]) == [(True, False)]
