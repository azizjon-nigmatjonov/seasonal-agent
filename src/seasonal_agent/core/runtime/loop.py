"""One chat turn: Claude picks tools until it can answer."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any

from ..backend_client import WHO, Who
from ..config import get_settings
from .claude import AgentUnavailable, Claude, Declined, text_of
from .mcp_bridge import Bridge
from .prompt import chat_system
from .write_tools import NEEDS_ACCOUNT, WRITE_TOOLS, summarize

log = logging.getLogger("seasonal.agent")

DECLINED = {
    "uz": "Bu so‘rovga javob bera olmayman.",
    "ru": "На этот запрос я не могу ответить.",
    "en": "I can't answer this request.",
}
TOO_LONG = {
    "uz": "Javob topa olmadim. Savolni qisqaroq va aniqroq yozib ko‘ring.",
    "ru": "Не получилось найти ответ. Попробуйте спросить короче и точнее.",
    "en": "I couldn't work this out. Try a shorter, more specific question.",
}


@dataclass
class Reply:
    text: str
    pending_action: dict[str, Any] | None = None
    tools: list[str] = field(default_factory=list)


def recent(messages: list[dict]) -> list[dict]:
    """The end of the conversation, starting with the person."""
    tail = messages[-get_settings().history_messages :]
    while len(tail) > 1 and tail[0]["role"] != "user":
        tail = tail[1:]
    return tail


async def run_chat(
    claude: Claude, bridge: Bridge, messages: list[dict], who: Who, lang: str = "uz"
) -> Reply:
    s = get_settings()
    reset = WHO.set(who)
    used: list[str] = []
    convo: list[dict] = recent(messages)
    system = chat_system(who, lang)
    seen: set[str] = set()
    failures = 0
    try:
        for _ in range(s.max_rounds):
            r = await claude.create(
                "chat",
                model=s.agent_model,
                effort=s.chat_effort,
                system=system,
                messages=convo,
                tools=bridge.tools,
            )
            calls = [b for b in r.content if b.type == "tool_use"]
            if r.stop_reason == "max_tokens" or not calls:
                return Reply(text_of(r) or TOO_LONG.get(lang, TOO_LONG["en"]), tools=used)

            results: dict[str, str] = {}
            for call in calls:
                if call.name not in WRITE_TOOLS:
                    continue
                problem = bridge.check(call.name, call.input)
                if problem is None and call.name in NEEDS_ACCOUNT and not who.signed_in:
                    problem = "Error: the person must sign in first. Tell them, with /login."
                if problem is None:
                    # Stop here: the person decides. One action per card.
                    action = {
                        "tool": call.name,
                        "args": call.input,
                        "summary": summarize(call.name, call.input),
                    }
                    return Reply(text_of(r), action, [*used, call.name])
                results[call.id] = problem

            reads = [c for c in calls if c.id not in results]
            answers = await asyncio.gather(*(bridge.call_tool(c.name, c.input) for c in reads))
            results |= {c.id: a for c, a in zip(reads, answers, strict=True)}
            used += [c.name for c in reads]

            signature = repr([(c.name, c.input) for c in calls])
            failed = all(a.startswith("Error:") for a in results.values())
            failures = failures + 1 if failed or signature in seen else 0
            seen.add(signature)
            if failures >= 3:
                log.warning("giving up: %s", signature[:200])
                return Reply(TOO_LONG.get(lang, TOO_LONG["en"]), tools=used)

            # Append only: Claude's own blocks go back exactly as they came.
            convo = [
                *convo,
                {"role": "assistant", "content": r.content},
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": c.id,
                            "content": results[c.id],
                            "is_error": results[c.id].startswith("Error:"),
                        }
                        for c in calls
                    ],
                },
            ]
        return Reply(TOO_LONG.get(lang, TOO_LONG["en"]), tools=used)
    except Declined:
        return Reply(DECLINED.get(lang, DECLINED["en"]), tools=used)
    finally:
        WHO.reset(reset)


async def run_action(bridge: Bridge, action: dict[str, Any], who: Who) -> tuple[bool, str]:
    """A write the person confirmed. No model is involved."""
    if action.get("tool") not in WRITE_TOOLS:
        return False, "Error: not an action"
    reset = WHO.set(who)
    try:
        text = await bridge.call_tool(action["tool"], action.get("args") or {})
    finally:
        WHO.reset(reset)
    return not text.startswith("Error:"), text.removeprefix("Error: ")


__all__ = ["AgentUnavailable", "Reply", "run_action", "run_chat"]
