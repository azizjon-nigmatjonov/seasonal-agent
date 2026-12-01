"""Claude, and nothing else. Every call in the agent goes through ``Claude.create``."""

from __future__ import annotations

import logging
from typing import Any

import anthropic

from ..config import get_settings
from . import budget

log = logging.getLogger("seasonal.agent")


class AgentUnavailable(RuntimeError):
    """The agent can't answer now. ``code`` is for the website."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(detail or code)
        self.code = code


class Declined(RuntimeError):
    """Claude (and the fallback) declined the request."""


class Claude:
    def __init__(self, client: anthropic.AsyncAnthropic | None = None) -> None:
        s = get_settings()
        self._client = client
        if client is None and s.anthropic_api_key:
            self._client = anthropic.AsyncAnthropic(
                api_key=s.anthropic_api_key, base_url=s.anthropic_base_url or None, timeout=90
            )

    @property
    def ready(self) -> bool:
        return self._client is not None

    async def create(
        self,
        kind: str,
        *,
        model: str,
        effort: str,
        system: list[dict],
        messages: list[dict],
        tools: list[dict] | None = None,
        schema: dict | None = None,
    ) -> Any:
        if self._client is None:
            raise AgentUnavailable("no_key", "ANTHROPIC_API_KEY is not set")
        try:
            budget.check()
        except budget.BudgetSpent as exc:
            raise AgentUnavailable("budget_spent", str(exc)) from exc

        s = get_settings()
        output: dict[str, Any] = {"effort": effort}
        if schema:
            output["format"] = {"type": "json_schema", "schema": schema}
        extra: dict[str, Any] = {}
        if tools:
            extra["tools"] = tools
        if s.claude_fallbacks:
            extra |= {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}
        try:
            r = await self._client.beta.messages.create(
                model=model,
                max_tokens=s.max_tokens,
                system=system,
                messages=messages,
                output_config=output,
                **extra,
            )
        except anthropic.AuthenticationError as exc:
            raise AgentUnavailable("bad_key", "Claude did not accept the API key") from exc
        except anthropic.RateLimitError as exc:
            raise AgentUnavailable("busy", "Claude's rate limit was reached") from exc
        except anthropic.APIStatusError as exc:
            text = str(exc)
            code = "credit_exhausted" if "credit balance" in text else "claude_error"
            log.error("claude %s: %s", exc.status_code, text[:300])
            raise AgentUnavailable(code, f"Claude answered {exc.status_code}") from exc
        except anthropic.APIConnectionError as exc:
            raise AgentUnavailable("no_connection", "Claude is not reachable") from exc

        usd = budget.record(kind, r.model, r.usage)
        log.info(
            "claude %s model=%s in=%d out=%d stop=%s usd=%.4f",
            kind,
            r.model,
            r.usage.input_tokens,
            r.usage.output_tokens,
            r.stop_reason,
            usd,
        )
        if r.stop_reason == "refusal":
            raise Declined("Claude declined this request")
        return r


def text_of(response: Any) -> str:
    return "\n".join(b.text for b in response.content if b.type == "text").strip()
