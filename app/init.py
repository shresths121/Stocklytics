"""Backward-compatible shim for legacy `app.init` imports."""

from . import create_app

__all__ = ["create_app"]
