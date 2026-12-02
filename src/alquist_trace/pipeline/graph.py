"""The stages of the configuration chained into a graph, in their configured order. The only module that imports
pydantic_graph; a node does nothing but call the runner, and data moves only through return values (the
named outputs of the stages so far, plus 'request')."""

from __future__ import annotations

import asyncio

from pydantic import BaseModel
from pydantic_graph import GraphBuilder, StepContext

from .config import Config, load_config
from .runner import RunDeps, run_stage
from .schemas import RunRequest

Outputs = dict[str, BaseModel]  # stage name -> its output; 'request' -> the RunRequest


def _node(name: str):
    async def step(ctx: StepContext[None, RunDeps, Outputs]) -> Outputs:
        return ctx.inputs | {name: await run_stage(name, ctx.inputs, ctx.deps)}

    step.__name__ = name
    return step


def build_graph(config: Config):
    g = GraphBuilder(name='trace', deps_type=RunDeps, input_type=RunRequest, output_type=Outputs)

    @g.step(node_id='start')
    async def start(ctx: StepContext[None, RunDeps, RunRequest]) -> Outputs:
        return {'request': ctx.inputs}

    previous = start
    g.add(g.edge_from(g.start_node).to(start))
    for name in config.stages:
        node = g.step(_node(name), node_id=name)
        g.add(g.edge_from(previous).to(node))
        previous = node
    g.add(g.edge_from(previous).to(g.end_node))
    return g.build()


def run_pipeline(request: RunRequest, config: Config | None = None) -> Outputs:
    """Run every configured stage on the run folder of `request`; returns the outputs by stage name."""
    config = config or load_config()
    request.run_dir.mkdir(parents=True, exist_ok=True)
    deps = RunDeps(config=config, run_dir=request.run_dir)
    return asyncio.run(build_graph(config).run(deps=deps, inputs=request))
