"""Fill the sell form from a person's own sentence. Nothing is saved."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from ..config import get_settings
from .claude import AgentUnavailable, Claude, Declined, text_of
from .prompt import LISTING, cached
from .review import as_data


class DraftIn(BaseModel):
    words: str = Field(min_length=3, max_length=2000)


class Draft(BaseModel):
    mode: Literal["sale", "rent"] | None
    category: (
        Literal[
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
        | None
    )
    title: str | None
    description: str | None
    brand: str | None
    size: str | None
    condition: Literal["new", "like_new", "good", "used"] | None
    price_uzs: int | None
    missing: list[str]


SCHEMA = {**Draft.model_json_schema(), "additionalProperties": False}


async def draft(claude: Claude, data: DraftIn) -> Draft:
    s = get_settings()
    try:
        r = await claude.create(
            "listing",
            model=s.review_model,
            effort="low",
            system=cached(LISTING),
            messages=[{"role": "user", "content": as_data(data.words, "words")}],
            schema=SCHEMA,
        )
    except Declined as exc:
        raise AgentUnavailable("declined", "Claude declined this text") from exc
    if r.stop_reason == "max_tokens":
        raise AgentUnavailable("cut_off", "the answer was cut off")
    return Draft.model_validate_json(text_of(r))
