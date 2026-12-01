"""Start the MCP server over stdio, show its tools to Claude and call them.

One session per process, for the service's whole life. ``call_tool`` never raises.
"""

from __future__ import annotations

import contextlib
import sys
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import get_default_environment, stdio_client

from ..backend_client import WHO
from ..config import get_settings


@dataclass
class Bridge:
    session: ClientSession
    tools: list[dict] = field(default_factory=list)

    async def refresh(self) -> None:
        listed = await self.session.list_tools()
        self.tools = [
            {
                "name": t.name,
                "description": " ".join((t.description or "").split()),
                "input_schema": t.inputSchema or {"type": "object", "properties": {}},
            }
            for t in listed.tools
        ]

    def check(self, name: str, args: dict[str, Any]) -> str | None:
        """What is wrong with a call, or None."""
        tool = next((t for t in self.tools if t["name"] == name), None)
        if tool is None:
            return f"Error: no tool named {name!r}."
        schema = tool["input_schema"]
        props = set(schema.get("properties") or {})
        if missing := set(schema.get("required", [])) - set(args):
            return f"Error: {name} needs {sorted(missing)}."
        if unknown := set(args) - props:
            return f"Error: {name} has no {sorted(unknown)}; it takes {sorted(props)}."
        return None

    async def call_tool(self, name: str, args: dict[str, Any]) -> str:
        if problem := self.check(name, args):
            return problem
        try:
            # The server process is shared, so who is asking goes with each call.
            result = await self.session.call_tool(name, args, meta=WHO.get().meta() or None)
        except Exception as exc:  # transport or protocol
            return f"Error: {name} failed: {exc}"
        texts = [b.text for b in result.content if getattr(b, "type", None) == "text"]
        text = "\n".join(texts).strip() or "(nothing)"
        if result.isError and not text.startswith("Error:"):
            text = f"Error: {text}"
        limit = get_settings().max_tool_result_chars
        return text[:limit] + "\n[cut]" if len(text) > limit else text


@contextlib.asynccontextmanager
async def open_bridge() -> AsyncIterator[Bridge]:
    s = get_settings()
    # Only what the tools need: the Claude key stays out of the tool process.
    env = {
        **get_default_environment(),
        "GATEWAY_URL": s.gateway_url,
        "AGENT_TOKEN": s.agent_token,
        "INTERNAL_TOKEN": s.internal_token,
        "ENV": s.env,
        "ANTHROPIC_API_KEY": "",
    }
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "seasonal_agent.mcp_server"], env=env
    )
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        bridge = Bridge(session)
        await bridge.refresh()
        yield bridge
