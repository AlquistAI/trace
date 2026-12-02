"""Alquist Trace: norm packs to OPA Rego policies whose rules cite the norm text they implement."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__: str = version('alquist-trace')
except PackageNotFoundError:  # running from a source checkout without installing
    __version__ = '0.0.0'
