"""The command line: the whole pipeline on a norm pack and task, or one stage on a run folder.

  trace run PACK TASK [--run-dir DIR] [--provider NAME] [--dry-run]   every stage -> a new run folder
  trace load PACK TASK RUN_DIR                                       only load: the inputs into RUN_DIR/input/
  trace retrieve RUN_DIR                                             only retrieve: the clauses for the task -> retrieval.json
  trace generate RUN_DIR [--provider NAME] [--dry-run]               only generate: prompt, up to 4 turns, policy.rego
  trace verify RUN_DIR                                               only verify: check policy.rego and its citations
  trace eval RUN... [--packs PATH]... [--json]                       score runs on the hidden tests of their pack

PACK is a norm pack folder (e.g. packs/demo_equipment_harbourlight), TASK a task id in it (e.g. t1_loan).
Without --run-dir a run goes to $TRACE_STORAGE (default ./runs)/<time>-<task>. --dry-run writes the prompt and
calls no model (no embedding model either: retrieval is BM25 alone). The model comes from the environment (.env is read): LLM_PROVIDER, LLM_BASE_URL, LLM_API_KEY,
LLM_MODEL; the embeddings for retrieval: TRACE_EMBEDDINGS (a model name, 'hash' or 'none'), EMBED_BASE_URL,
EMBED_API_KEY, and its budget TRACE_RETRIEVAL_TOKENS. Prints a JSON summary of the stages that ran.

eval reports the solve rate (runs whose policy passes every hidden test, run with OPA) and the share of cited rules
with a valid citation, per task and overall. RUN is a run folder or a folder of runs. The hidden tests come from the
run's norm pack, looked up by id in each --packs PATH (a pack folder or a folder of packs, e.g. a benchmark
checkout); default the bundled packs/.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from datetime import datetime
from pathlib import Path

from . import evaluate
from .env import load_env
from .opa import OpaMissing
from .packs import PackError
from .pipeline import RunDeps, RunRequest, load_config, run_pipeline, run_stage
from .providers import ProviderError

EXIT_ERROR = 2  # the pack, the task or the provider is wrong; nothing was generated


def default_run_dir(task: str) -> Path:
    root = Path(os.environ.get('TRACE_STORAGE') or 'runs')
    return root / f'{datetime.now():%Y%m%d-%H%M%S}-{task}'


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog='trace', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)

    def model_options(p):
        p.add_argument('--provider', help='LLM provider by name (default $LLM_PROVIDER, else openai)')
        p.add_argument('--dry-run', action='store_true', help='write the prompt, call no model')

    r = sub.add_parser('run', help='every stage on a norm pack and task -> a new run folder')
    r.add_argument('pack', type=Path)
    r.add_argument('task')
    r.add_argument('--run-dir', type=Path, help='the run folder (default $TRACE_STORAGE/<time>-<task>)')
    model_options(r)
    lo = sub.add_parser('load', help='only load: the documents and visible task files into RUN_DIR/input/')
    lo.add_argument('pack', type=Path)
    lo.add_argument('task')
    lo.add_argument('run_dir', type=Path)
    re_ = sub.add_parser('retrieve', help='only retrieve: the clauses relevant to the task -> RUN_DIR/retrieval.json')
    re_.add_argument('run_dir', type=Path)
    g = sub.add_parser('generate', help='only generate: prompt, up to 4 turns of answer and feedback, policy.rego in RUN_DIR')
    g.add_argument('run_dir', type=Path)
    model_options(g)
    v = sub.add_parser(
        'verify', help='only verify: check RUN_DIR/policy.rego (compile, package, public examples) and its citations -> check.json, citations.json'
    )
    v.add_argument('run_dir', type=Path)
    e = sub.add_parser('eval', help='score runs: solve rate on the hidden tests and citation validity')
    e.add_argument('runs', type=Path, nargs='+', help='run folders, or folders of runs')
    e.add_argument(
        '--packs', type=Path, action='append', help='a norm pack or a folder of packs with the hidden tests (repeatable; default the bundled packs)'
    )
    e.add_argument('--json', action='store_true', help='print the report as JSON')
    return ap


def evaluation(args) -> int:
    try:
        report = evaluate.evaluate_runs(args.runs, args.packs)
    except (PackError, OpaMissing) as error:
        print(f'trace: {error}', file=sys.stderr)
        return EXIT_ERROR
    print(json.dumps(report, ensure_ascii=False, indent=2) if args.json else evaluate.render(report))
    return 0


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    load_env()
    if args.cmd == 'eval':
        return evaluation(args)
    if args.cmd == 'run':
        args.run_dir = args.run_dir or default_run_dir(args.task)
    request = RunRequest(
        run_dir=args.run_dir,
        pack=getattr(args, 'pack', None),
        task=getattr(args, 'task', None),
        provider=getattr(args, 'provider', None),
        dry_run=getattr(args, 'dry_run', False),
    )
    config = load_config()
    try:
        if args.cmd == 'run':
            outputs = run_pipeline(request, config)
        else:
            request.run_dir.mkdir(parents=True, exist_ok=True)
            deps = RunDeps(config=config, run_dir=request.run_dir)
            outputs = {args.cmd: asyncio.run(run_stage(args.cmd, {'request': request}, deps))}
    except (PackError, ProviderError) as error:
        print(f'trace: {error}', file=sys.stderr)
        return EXIT_ERROR
    summary = {'run_dir': str(request.run_dir), 'stages': {k: v.model_dump(mode='json') for k, v in outputs.items() if k != 'request'}}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0
