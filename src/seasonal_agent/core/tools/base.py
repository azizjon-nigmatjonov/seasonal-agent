"""The MCP server and what every tool shares: the backend client, argument
types, compact answers, errors as text."""

import functools
import json
from collections.abc import Awaitable, Callable
from typing import Annotated, Any, Literal

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from ..backend_client import WHO, BackendClient, BackendError, Who


class _SeasonalMCP(FastMCP):
    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        """Run the tool as the person named in the request's meta."""
        meta = self.get_context().request_context.meta
        extra = (meta.model_extra or {}) if meta else {}
        fields = ("user_token", "username", "ip", "device_id")
        reset = WHO.set(Who(**{k: extra.get(k) for k in fields}))
        try:
            return await super().call_tool(name, arguments)
        finally:
            WHO.reset(reset)


mcp = _SeasonalMCP("seasonal")

# Constrained types reach Claude as `enum`, so it picks a valid value.
Discipline = Literal["ski", "snowboard"]
Language = Literal["uz", "ru", "en"]
Level = Literal["green", "blue", "red"]
PlaceKind = Literal["rent", "buy", "repair"]
Mode = Literal["sale", "rent"]
Category = Literal["news", "event", "resort", "gear", "technique", "safety", "history", "other"]
GearCategory = Literal[
    "ski",
    "snowboard",
    "boots",
    "bindings",
    "poles",
    "helmet",
    "goggles",
    "jacket",
    "pants",
    "gloves",
    "protection",
    "bag",
    "other",
]
Condition = Literal["new", "like_new", "good", "used"]
Uzs = Annotated[int, Field(ge=1000, description="whole so'm, e.g. 500000")]
Limit = Annotated[int, Field(ge=1, le=20)]

_client: BackendClient | None = None


def backend() -> BackendClient:
    global _client
    if _client is None:
        _client = BackendClient()
    return _client


def use_client(client: BackendClient | None) -> None:
    global _client
    _client = client


def compact(value: Any) -> Any:
    """Without nulls and empty values: fewer tokens, nothing lost."""
    if isinstance(value, dict):
        return {k: c for k, v in value.items() if (c := compact(v)) not in (None, "", [], {})}
    if isinstance(value, list):
        return [compact(v) for v in value]
    return value


def guard(fn: Callable[..., Awaitable[Any]]) -> Callable[..., Awaitable[str]]:
    """Tools never raise: a backend problem comes back as ``Error: ...``."""

    @functools.wraps(fn)
    async def run(*args: Any, **kwargs: Any) -> str:
        try:
            result = await fn(*args, **kwargs)
        except BackendError as exc:
            return f"Error: {exc}"
        if isinstance(result, str):
            return result
        return json.dumps(compact(result), ensure_ascii=False, separators=(",", ":"))

    run.__annotations__ = {**fn.__annotations__, "return": str}
    return run


def act(fn: Callable[..., Awaitable[Any]]) -> Callable[..., Awaitable[str]]:
    """``guard`` for writes. No model reads their answer: the website puts the
    result, or the error code, into the person's language."""

    @functools.wraps(fn)
    async def run(*args: Any, **kwargs: Any) -> Any:
        try:
            return await fn(*args, **kwargs)
        except BackendError as exc:
            return f"Error: {exc.code}"

    return guard(run)
