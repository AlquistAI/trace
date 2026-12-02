"""Alquist Trace: norm packs to OPA Rego policies whose rules cite the norm text they implement."""

from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]  # the source checkout: .tools/opa, packs/, web/dist

try:
    __version__: str = version('alquist-trace')
except PackageNotFoundError:  # running from a source checkout without installing
    __version__ = '0.0.0'
