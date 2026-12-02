"""Shared fixtures: the bundled packs and a real OPA binary (scripts/fetch_opa.sh puts one in .tools/)."""

from pathlib import Path

import pytest

from alquist_trace import opa

REPO = Path(__file__).resolve().parents[1]
PACKS = REPO / 'packs'
DEMO = PACKS / 'demo_equipment_harbourlight'


@pytest.fixture(scope='session')
def opa_binary() -> Path:
    try:
        return opa.binary()
    except opa.OpaMissing as error:
        pytest.skip(str(error))


@pytest.fixture(autouse=True)
def offline_embeddings(monkeypatch):
    """Retrieval embeds with the offline 'hash' embedder: no test calls an embedding model."""
    monkeypatch.setenv('TRACE_EMBEDDINGS', 'hash')
