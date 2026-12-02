"""Hybrid retrieval over the norm documents: which lines of which document the prompt shows for a task.

  chunks      each document is cut into chunks of whole lines that keep their original (1-based) line numbers,
              so a citation of a retrieved clause points to the same lines as in the full document
  queries     the task statement, and each input and output field of the task (name + description)
  search      per query: BM25 over English word stems and cosine similarity of embeddings, fused by rank (RRF);
              without embeddings BM25 alone
  choice      the queries take turns handing over their next best chunk until the token budget is full
  excerpts    the chosen lines as numbered documents for the prompt; lines left out are marked

Always-included documents (the definitions) are not searched: they go into the prompt in full. A pack lists them
in pack.json as `always_include`; without that list, a document whose file name marks it as definitions or a
glossary is used.

Embeddings (TRACE_EMBEDDINGS): an embedding model name of an OpenAI-compatible endpoint (EMBED_BASE_URL,
EMBED_API_KEY; default LLM_BASE_URL, LLM_API_KEY), 'hash' (word stems hashed into a vector: offline, for tests
and trying things out) or 'none' (BM25 alone). When the model can't be reached, retrieval falls back to BM25 and
says so in retrieval.json.
"""

from __future__ import annotations

import math
import os
import re
import zlib
from collections import Counter
from collections.abc import Callable

import snowballstemmer

from .packs import Task

DEFAULT_EMBEDDINGS = 'text-embedding-3-small'
DEFAULT_BUDGET_TOKENS = 12000
CHUNK_CHARS = 1000  # a chunk ends at a heading or when the next line would take it over this size
HEADER_CHARS = 200  # a longer first table row is not column labels
CHARS_PER_TOKEN = 4.0  # English text, roughly; only turns a token budget into characters
PER_QUERY = 50  # chunks each query ranks
RRF_K = 60
K1, B = 1.2, 0.75  # BM25
DEFINITIONS = re.compile(r'defin|glossar', re.IGNORECASE)
STOP = {
    'the', 'and', 'for', 'are', 'not', 'any', 'all', 'with', 'that', 'this', 'from', 'shall', 'may', 'must', 'its', 'has',
    'have', 'was', 'were', 'which', 'who', 'whose', 'their', 'there', 'than', 'then', 'into', 'out', 'per', 'each', 'one',
    'true', 'false', 'iff', 'string', 'boolean', 'number', 'integer', 'set', 'object', 'array',
}  # fmt: skip

Embed = Callable[[list[str]], list[list[float]]]

_stemmer = snowballstemmer.stemmer('english')


# ---- what is searched


def always_included(task: Task) -> list[str]:
    """The documents that go into the prompt in full: pack.json `always_include`, else the definitions by name."""
    listed = task.pack.get('always_include')
    if listed is not None:
        return [d.name for d in task.documents if d.name in listed]
    return [d.name for d in task.documents if DEFINITIONS.search(d.name)]


def stems(text: str) -> list[str]:
    """English word stems (with repeats), stop words left out; numbers as they are."""
    words = re.findall(r'[a-z]{2,}|\d+(?:[.,]\d+)*', text.lower().replace('_', ' '))
    return [w if w[0].isdigit() else _stemmer.stemWord(w) for w in words if w not in STOP]


def _is_table(line: str) -> bool:
    return line.lstrip().startswith('|')


_SEPARATOR = re.compile(r'^\s*\|[\s:|-]+$')  # the line under a table's header row: | --- | --- |
_HEADING = re.compile(r'#{1,6}\s+\S')


def chunk_document(file: str, lines: list[str], size: int = CHUNK_CHARS) -> list[dict]:
    """Chunks of one document: {file, start, end (1-based, inclusive), heading, chars, text}, and for a piece of a
    table below its header row `header` [first, last line] and `context` (caption + header, searched with it).

    A chunk ends at a heading or when the next line would take it over `size`; a line is never split, so a table
    is cut between rows. Every line is in at most one chunk."""
    chunks: list[dict] = []
    start, chars, heading, current_heading = None, 0, '', ''
    table = None  # the table the current line is in
    opened_in = None  # the table the chunk started in, when it started below the header

    def close(end: int) -> None:
        nonlocal start, chars
        if start is None:
            return
        body = lines[start - 1 : end]
        if any(x.strip() for x in body):
            chunk = {'file': file, 'start': start, 'end': end, 'heading': heading, 'chars': sum(len(x) + 1 for x in body), 'text': '\n'.join(body)}
            if opened_in:
                first, last = opened_in['header']
                chunk['header'], chunk['context'] = [first, last], opened_in['context']
                chunk['chars'] += sum(len(x) + 1 for x in lines[first - 1 : last])
            chunks.append(chunk)
        start, chars = None, 0

    for n, line in enumerate(lines, 1):
        is_heading = bool(_HEADING.match(line))
        if not _is_table(line):
            table = None
        elif table is None:  # the first row of a table: its header, and the last text line above as its caption
            last = n + 1 if n < len(lines) and _SEPARATOR.match(lines[n]) else n
            above = next((x.strip() for x in reversed(lines[max(0, n - 4) : n - 1]) if x.strip() and not _is_table(x)), '')
            table = {'header': (n, last), 'context': '\n'.join(x for x in (above, line) if x), 'labels': len(line) <= HEADER_CHARS}
        if start is not None and (is_heading or chars + len(line) > size):
            close(n - 1)
        if is_heading:
            current_heading = line.lstrip('#').strip()
        if start is None:
            start, heading = n, current_heading
            opened_in = table if table and n > table['header'][1] and table['labels'] else None
        chars += len(line) + 1
    close(len(lines))
    return chunks


def queries(task: Task) -> list[dict]:
    """What the task asks about, as texts to search with: {source, text}."""
    out = [{'source': 'statement', 'text': task.statement.strip()}]
    for name, spec in (task.schema.get('properties') or {}).items():
        values = f' ({", ".join(map(str, spec["enum"]))})' if spec.get('enum') else ''
        out.append({'source': f'input:{name}', 'text': f'{name}{values}: {spec.get("description", "")}'.strip()})
    for output in task.meta.get('outputs', []):
        out.append({'source': f'output:{output["name"]}', 'text': f'{output["name"]}: {output.get("description", "")}'.strip()})
    return out


# ---- embeddings


def _hashed(texts: list[str]) -> list[list[float]]:
    out = []
    for text in texts:
        v = [0.0] * 256
        for w in stems(text):
            v[zlib.crc32(w.encode()) % 256] += 1.0
        norm = math.sqrt(sum(x * x for x in v)) or 1.0
        out.append([x / norm for x in v])
    return out


def _openai(model: str) -> Embed:
    import openai

    key = os.environ.get('EMBED_API_KEY') or os.environ.get('LLM_API_KEY') or os.environ.get('OPENAI_API_KEY')
    if not key:
        raise RuntimeError('no API key for embeddings (EMBED_API_KEY or LLM_API_KEY)')
    client = openai.OpenAI(api_key=key, base_url=os.environ.get('EMBED_BASE_URL') or os.environ.get('LLM_BASE_URL') or None)

    def embed(texts: list[str]) -> list[list[float]]:
        out = []
        for i in range(0, len(texts), 64):
            out += [d.embedding for d in client.embeddings.create(model=model, input=[t or ' ' for t in texts[i : i + 64]]).data]
        return out

    return embed


EMBEDDERS: dict[str, Callable[[], Embed | None]] = {'none': lambda: None, 'hash': lambda: _hashed}


def register_embedder(name: str, factory: Callable[[], Embed | None]) -> None:
    """Make an embedder available as TRACE_EMBEDDINGS=<name>."""
    EMBEDDERS[name] = factory


def embedder(name: str) -> Embed | None:
    """texts -> vectors for TRACE_EMBEDDINGS=<name>; None = BM25 alone."""
    factory = EMBEDDERS.get(name)
    return factory() if factory else _openai(name)


# ---- search


def _bm25(query: list[str], documents: list[list[str]]) -> list[float]:
    n = len(documents)
    average = sum(map(len, documents)) / (n or 1) or 1.0
    df = Counter(w for d in documents for w in set(d))
    tfs = [Counter(d) for d in documents]
    scores = []
    for d, tf in zip(documents, tfs, strict=True):
        norm = K1 * (1 - B + B * len(d) / average)
        scores.append(sum(math.log(1 + (n - df[w] + 0.5) / (df[w] + 0.5)) * tf[w] * (K1 + 1) / (tf[w] + norm) for w in set(query) if w in tf))
    return scores


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    return dot / ((math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))) or 1.0)


def _ranking(scores: list[float]) -> list[int]:
    return [i for i in sorted(range(len(scores)), key=lambda i: -scores[i]) if scores[i] > 0][:PER_QUERY]


def _fuse(rankings: list[list[int]]) -> list[int]:
    """Reciprocal rank fusion of several rankings of the same chunks."""
    score: dict[int, float] = {}
    for ranking in rankings:
        for rank, i in enumerate(ranking):
            score[i] = score.get(i, 0.0) + 1.0 / (RRF_K + rank + 1)
    return sorted(score, key=lambda i: -score[i])[:PER_QUERY]


def _take_turns(rankings: list[list[int]]) -> list[int]:
    """One order from the rankings of several queries: the best of each, then the second of each, ... (no repeats)."""
    out, seen = [], set()
    for rank in range(max((len(r) for r in rankings), default=0)):
        for r in rankings:
            if rank < len(r) and r[rank] not in seen:
                seen.add(r[rank])
                out.append(r[rank])
    return out


def retrieve(task: Task, embeddings: str = DEFAULT_EMBEDDINGS, budget_tokens: int = DEFAULT_BUDGET_TOKENS) -> dict:
    """The retrieval for one task, as saved in RUN_DIR/retrieval.json."""
    always = always_included(task)
    chunks = [c for d in task.documents if d.name not in always for c in chunk_document(d.name, d.lines)]
    for i, c in enumerate(chunks):
        c['id'] = i
    asked = queries(task)
    searchable = ['\n'.join(x for x in (c['heading'], c.get('context'), c['text']) if x) for c in chunks]
    note = ''
    try:
        embed = embedder(embeddings)
        vectors = embed(searchable + [q['text'] for q in asked]) if embed and chunks else None
    except Exception as error:  # an unreachable or unconfigured model: BM25 alone, and the run says so
        vectors, note = None, f'embeddings {embeddings!r} unavailable, BM25 only: {error}'
    documents = [stems(t) for t in searchable]
    for k, q in enumerate(asked):
        rankings = [_ranking(_bm25(stems(q['text']), documents))]
        if vectors:
            query_vector = vectors[len(chunks) + k]
            rankings.append(_ranking([_cosine(query_vector, v) for v in vectors[: len(chunks)]]))
        q['chunks'] = _fuse(rankings)
    chosen, used, budget = [], 0, budget_tokens * CHARS_PER_TOKEN
    for i in _take_turns([q['chunks'] for q in asked]):
        if used + chunks[i]['chars'] <= budget:
            chosen.append(i)
            used += chunks[i]['chars']
    return {
        'embeddings': embeddings if vectors else 'none',
        'note': note,
        'budget_tokens': budget_tokens,
        'always_include': always,
        'queries': asked,
        'chosen': sorted(chosen),
        'chunks': [{k: v for k, v in c.items() if k != 'text'} for c in chunks],
    }


# ---- the prompt text


def excerpts(task: Task, retrieval: dict) -> str:
    """The norm documents as the prompt shows them after retrieval, in reading order with the ids and original line
    numbers of the full documents: always-included documents whole, the others only with their chosen lines (lines
    left out are marked); a document with nothing chosen is left out."""
    chunks = retrieval['chunks']
    ranges: dict[str, list[tuple[int, int]]] = {}
    for file, start, end in sorted(
        (c['file'], *r)
        for c in (chunks[i] for i in retrieval['chosen'])
        for r in ([tuple(c['header'])] if c.get('header') else []) + [(c['start'], c['end'])]
    ):
        merged = ranges.setdefault(file, [])
        if merged and merged[-1][1] + 1 >= start:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    parts = []
    for n, doc in enumerate(task.documents, 1):
        doc_id = f'{n:02d}'
        if doc.name in retrieval['always_include']:
            ranges[doc.name] = [(1, len(doc.lines))]
        elif doc.name not in ranges:
            continue
        body, last = [], 0
        for start, end in ranges[doc.name]:
            if start > last + 1:
                body.append(f'[lines {last + 1}-{start - 1} not shown]')
            body += [f'{i}│ {doc.lines[i - 1]}' for i in range(start, end + 1)]
            last = end
        if last < len(doc.lines):
            body.append(f'[lines {last + 1}-{len(doc.lines)} not shown]')
        shown = 'all' if doc.name in retrieval['always_include'] else ', '.join(f'{a}-{b}' for a, b in ranges[doc.name])
        parts.append(f'<document id="{doc_id}" file="{doc.name}" lines="{len(doc.lines)}" shown="{shown}">\n' + '\n'.join(body) + '\n</document>')
    return '\n\n'.join(parts)
