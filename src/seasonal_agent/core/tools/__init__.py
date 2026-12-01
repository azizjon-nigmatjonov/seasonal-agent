"""Importing this registers every tool on ``mcp``."""

from . import contribute, mountain, people, reading
from .base import mcp

__all__ = ["contribute", "mcp", "mountain", "people", "reading"]
