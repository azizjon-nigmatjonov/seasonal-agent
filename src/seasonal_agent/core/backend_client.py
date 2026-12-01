"""The gateway, as the agent sees it: GraphQL to read, REST to write.

Writes are done as the person in the chat: their session token, address and
device go along, so the backend's own rules and limits apply to them.
"""

from __future__ import annotations

from contextvars import ContextVar
from dataclasses import asdict, dataclass
from typing import Any

import httpx

from .config import get_settings


@dataclass(frozen=True, slots=True)
class Who:
    """The person this turn is for."""

    user_token: str | None = None
    username: str | None = None
    ip: str | None = None
    device_id: str | None = None

    @property
    def signed_in(self) -> bool:
        return self.user_token is not None

    def meta(self) -> dict[str, str]:
        return {k: v for k, v in asdict(self).items() if v}


WHO: ContextVar[Who] = ContextVar("WHO", default=Who())  # noqa: B039 - frozen


class BackendError(RuntimeError):
    """In words for the model, and as the code the website translates."""

    def __init__(self, message: str, status: int = 0, code: str = "generic") -> None:
        super().__init__(message)
        self.status = status
        self.code = code


# The backend's error codes, in words the model can pass on.
_WORDS = {
    "not_authenticated": "the person must sign in first",
    "too_many_attempts": "too many requests, try again later",
    "contact_required": "a phone number or a Telegram username is needed",
    "starts_in_the_past": "the start time is in the past",
    "service_unavailable": "that part of Seasonal is not available right now",
}


class BackendClient:
    def __init__(self, http: httpx.AsyncClient | None = None) -> None:
        s = get_settings()
        self._http = http or httpx.AsyncClient(base_url=s.gateway_url, timeout=20)
        self._token = s.agent_token

    def _headers(self) -> dict[str, str]:
        who = WHO.get()
        out = {"X-Agent-Token": self._token}
        if who.user_token:
            out["Authorization"] = f"Bearer {who.user_token}"
        if who.ip:
            out["X-Client-IP"] = who.ip
        if who.device_id:
            out["X-Device-Id"] = who.device_id
        return out

    async def _send(self, method: str, path: str, **kw: Any) -> Any:
        try:
            r = await self._http.request(method, path, headers=self._headers(), **kw)
        except httpx.RequestError as exc:
            raise BackendError(
                "Seasonal's backend is not reachable", code="service_unavailable"
            ) from exc
        if r.status_code >= 400:
            words, code = self._explain(r)
            raise BackendError(words, r.status_code, code)
        return r.json() if r.content else None

    @staticmethod
    def _explain(r: httpx.Response) -> tuple[str, str]:
        try:
            detail = r.json()["detail"]
        except (ValueError, KeyError, TypeError):
            return f"the backend answered {r.status_code}", "generic"
        if isinstance(detail, list):  # validation errors
            words = "; ".join(f"{'.'.join(map(str, d['loc'][1:]))}: {d['msg']}" for d in detail)
            return words, f"invalid_{detail[0]['loc'][-1]}"
        return _WORDS.get(detail, str(detail)), str(detail)

    async def graphql(self, query: str, **variables: Any) -> dict[str, Any]:
        body = {"query": query, "variables": variables}
        data = await self._send("POST", "/api/agent/graphql", json=body)
        if data.get("errors"):
            raise BackendError(data["errors"][0].get("message", "query failed"))
        return data["data"]

    async def post(self, path: str, body: dict[str, Any]) -> Any:
        return await self._send("POST", path, json=body)

    async def aclose(self) -> None:
        await self._http.aclose()
