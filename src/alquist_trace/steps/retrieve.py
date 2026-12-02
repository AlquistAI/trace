"""Stage retrieve: the clauses of the norm documents relevant to the task (see retrieval.py).

RUN_DIR/retrieval.json   the queries, the chunks each ranked, the chunks chosen for the prompt, the documents
                         included in full, and which embeddings were used (none in a dry run: BM25 alone)
"""

from __future__ import annotations

import os

from pydantic import BaseModel, Field

from ..files import write_json
from ..packs import read_task
from ..retrieval import DEFAULT_BUDGET_TOKENS, DEFAULT_EMBEDDINGS
from ..retrieval import retrieve as search


class Retrieved(BaseModel):
    embeddings: str = Field(description="The embeddings used; 'none' = BM25 alone.")
    note: str = Field(default='', description='Why the configured embeddings were not used, if they were not.')
    queries: int = Field(description='The number of queries searched.')
    chunks: int = Field(description='The number of chunks searched.')
    chosen: int = Field(description='The number of chunks chosen for the prompt.')
    always_include: list[str] = Field(description='The documents that go into the prompt in full.')


async def retrieve(inputs, deps) -> Retrieved:
    task = read_task(deps.run_dir / 'input')
    dry_run = inputs['request'].dry_run  # a dry run calls no model, an embedding model neither: BM25 alone
    result = search(
        task,
        embeddings='none' if dry_run else os.environ.get('TRACE_EMBEDDINGS') or DEFAULT_EMBEDDINGS,
        budget_tokens=int(os.environ.get('TRACE_RETRIEVAL_TOKENS') or DEFAULT_BUDGET_TOKENS),
    )
    if dry_run:
        result['note'] = 'dry run: no embedding model called, BM25 only'
    write_json(deps.run_dir / 'retrieval.json', result)
    return Retrieved(
        embeddings=result['embeddings'],
        note=result['note'],
        queries=len(result['queries']),
        chunks=len(result['chunks']),
        chosen=len(result['chosen']),
        always_include=result['always_include'],
    )
