"""The agent's HTTP service. Only the gateway and the content service call it."""

from __future__ import annotations

import logging
import secrets
from contextlib import asynccontextmanager
from typing import Annotated, Any, Literal

import uvicorn
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, model_validator

from ..core.backend_client import BackendClient, Who
from ..core.config import get_settings
from ..core.runtime import budget
from ..core.runtime.claude import AgentUnavailable, Claude
from ..core.runtime.listing_draft import Draft, DraftIn, draft
from ..core.runtime.loop import run_action, run_chat
from ..core.runtime.mcp_bridge import open_bridge
from ..core.runtime.mock_llm import MockClaude
from ..core.runtime.review import ReviewIn, Verdict, review

logging.basicConfig(format="%(levelname)s %(name)s: %(message)s", level=logging.INFO)
for noisy in ("httpx", "httpx2", "mcp"):
    logging.getLogger(noisy).setLevel(logging.WARNING)
log = logging.getLogger("seasonal.agent")


@asynccontextmanager
async def lifespan(app: FastAPI):
    s = get_settings()
    s.check()
    app.state.claude = MockClaude() if s.mock_llm else Claude()
    if not app.state.claude.ready:
        log.warning("ANTHROPIC_API_KEY is empty: submissions wait until it is set")
    app.state.backend = BackendClient()
    async with open_bridge() as bridge:
        app.state.bridge = bridge
        yield
    await app.state.backend.aclose()


app = FastAPI(title="Seasonal agent", version="0.1.0", lifespan=lifespan, docs_url=None)


@app.exception_handler(AgentUnavailable)
async def unavailable(_: Request, exc: AgentUnavailable) -> JSONResponse:
    return JSONResponse({"detail": "agent_unavailable", "code": exc.code}, status_code=503)


def internal(x_internal_token: Annotated[str, Header()] = "") -> None:
    expected = get_settings().internal_token.encode()
    if not secrets.compare_digest(x_internal_token.encode(), expected):
        raise HTTPException(401, detail="internal_only")


def person(
    x_user_token: Annotated[str | None, Header()] = None,
    x_user_name: Annotated[str | None, Header()] = None,
    x_client_ip: Annotated[str | None, Header()] = None,
    x_device_id: Annotated[str | None, Header()] = None,
) -> Who:
    return Who(x_user_token, x_user_name, x_client_ip, x_device_id)


Person = Annotated[Who, Depends(person)]
Internal = Depends(internal)


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=8000)


class Action(BaseModel):
    tool: str
    args: dict[str, Any]


class ChatIn(BaseModel):
    messages: list[Message] = Field(default=[], max_length=60)
    approved_action: Action | None = None
    lang: Literal["uz", "ru", "en"] = "uz"

    @model_validator(mode="after")
    def _one(self) -> ChatIn:
        if self.approved_action is None and (not self.messages or self.messages[-1].role != "user"):
            raise ValueError("the last message must be the person's")
        return self


class ChatOut(BaseModel):
    reply: str
    pending_action: dict[str, Any] | None = None
    tools: list[str] = []
    done: bool | None = None


@app.get("/health")
@app.get("/agent/health")
def health(request: Request) -> dict[str, Any]:
    s = get_settings()
    return {
        "status": "ok",
        "service": "agent",
        "claude": "mock"
        if s.mock_llm
        else ("ready" if request.app.state.claude.ready else "no_key"),
        "tools": len(request.app.state.bridge.tools),
    }


@app.get("/agent/usage", dependencies=[Internal])
def usage() -> dict[str, float]:
    return {"spent_today_usd": budget.spent_today(), "limit_usd": get_settings().daily_budget_usd}


@app.post("/agent/chat", response_model=ChatOut, dependencies=[Internal])
async def chat(data: ChatIn, who: Person, request: Request) -> ChatOut:
    st = request.app.state
    if data.approved_action:
        ok, text = await run_action(st.bridge, data.approved_action.model_dump(), who)
        return ChatOut(reply=text, tools=[data.approved_action.tool], done=ok)
    messages = [m.model_dump() for m in data.messages]
    r = await run_chat(st.claude, st.bridge, messages, who, data.lang)
    return ChatOut(reply=r.text, pending_action=r.pending_action, tools=r.tools)


@app.post("/agent/review", response_model=Verdict, dependencies=[Internal])
async def check_submission(data: ReviewIn, request: Request) -> Verdict:
    return await review(request.app.state.claude, request.app.state.backend, data)


@app.post("/agent/listing-draft", response_model=Draft, dependencies=[Internal])
async def listing_draft(data: DraftIn, request: Request) -> Draft:
    return await draft(request.app.state.claude, data)


def main() -> None:
    s = get_settings()
    uvicorn.run(app, host=s.host, port=s.port)


if __name__ == "__main__":
    main()
