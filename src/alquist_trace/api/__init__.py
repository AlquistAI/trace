"""HTTP API of the review web: `uvicorn alquist_trace.api:app`."""

from .main import create_app

app = create_app()

__all__ = ['app', 'create_app']
