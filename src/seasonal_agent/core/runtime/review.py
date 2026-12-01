"""Is a submission about skiing or snowboarding? One call, a typed answer."""

from __future__ import annotations

import json
import logging
from typing import Literal

from pydantic import BaseModel, Field

from ..backend_client import BackendClient, BackendError
from ..config import get_settings
from .claude import AgentUnavailable, Claude, Declined, text_of
from .prompt import REVIEW, cached

log = logging.getLogger("seasonal.agent")


class ReviewIn(BaseModel):
    kind: Literal["article", "alert"]
    text: str = Field(min_length=1, max_length=8000)
    source_url: str | None = None
    resort: str | None = None


class Verdict(BaseModel):
    on_topic: bool
    reason: str
    title: str
    summary: str
    category: Literal["news", "event", "resort", "gear", "technique", "safety", "history", "other"]
    language: Literal["uz", "ru", "en"]
    severity: Literal["info", "warning", "danger"]
    resort: str | None
    days_valid: int
    concerns: list[str]


SCHEMA = {
    **Verdict.model_json_schema(),
    "additionalProperties": False,
}


async def similar(backend: BackendClient, text: str) -> list[dict]:
    q = "query($t: String!) { similarContent(text: $t, limit: 3) { id title summary status } }"
    try:
        return (await backend.graphql(q, t=text[:400]))["similarContent"]
    except BackendError as exc:
        log.warning("similar content: %s", exc)
        return []


def as_data(text: str, tag: str) -> str:
    """The text can't close its own tag."""
    return f"<{tag}>\n{text.replace(f'</{tag}', f'< /{tag}')}\n</{tag}>"


async def review(claude: Claude, backend: BackendClient, data: ReviewIn) -> Verdict:
    s = get_settings()
    known = await similar(backend, data.text)
    content = (
        f"Kind: {data.kind}\nSource: {data.source_url or 'none'}\n"
        f"Resort chosen by the author: {data.resort or 'none'}\n"
        f"Similar texts on Seasonal: {json.dumps(known, ensure_ascii=False)}\n\n"
        + as_data(data.text, "submission")
    )
    try:
        r = await claude.create(
            "review",
            model=s.review_model,
            effort=s.review_effort,
            system=cached(REVIEW),
            messages=[{"role": "user", "content": content}],
            schema=SCHEMA,
        )
    except Declined:
        return Verdict(
            on_topic=False,
            reason="The agent could not process this text.",
            title="",
            summary="",
            category="other",
            language="en",
            severity="info",
            resort=None,
            days_valid=1,
            concerns=[],
        )
    if r.stop_reason == "max_tokens":
        raise AgentUnavailable("cut_off", "the answer was cut off")
    return Verdict.model_validate_json(text_of(r))
