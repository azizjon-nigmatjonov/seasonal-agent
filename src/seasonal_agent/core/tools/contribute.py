"""Writes. The loop never runs these: it stops and asks the person to confirm
(``runtime/write_tools.py``). Votes and complaints are left to people."""

from typing import Annotated, Literal

from pydantic import Field

from .base import Condition, GearCategory, Mode, Uzs, act, backend, mcp


@mcp.tool()
@act
async def submit_info(
    kind: Literal["article", "alert"],
    text: str,
    source_url: str | None = None,
    resort: str | None = None,
) -> dict:
    """Send the person's info to Seasonal. `alert`: urgent and true today (closure, storm, road).
    `article`: everything else; people vote on it for a day. `text` must be the person's own
    words, unchanged: don't rewrite, translate or add to it."""
    body = {"kind": kind, "text": text, "source_url": source_url, "resort": resort}
    r = await backend().post("/api/submissions", body)
    return {"tracking": r["tracking"]}


@mcp.tool()
@act
async def create_listing(
    mode: Mode,
    category: GearCategory,
    title: str,
    price_uzs: Uzs,
    condition: Condition = "good",
    description: str = "",
    brand: str | None = None,
    size: str | None = None,
    city: str = "Tashkent",
    phone: str | None = None,
    telegram: str | None = None,
) -> dict:
    """Put the person's own gear up for sale or rent (price per day). Needs an account and a
    phone or Telegram. Ask for what is missing; never invent it."""
    body = {k: v for k, v in locals().items() if v is not None}
    r = await backend().post("/api/listings", body)
    return {"id": r["id"]}


@mcp.tool()
@act
async def create_trip(
    starts_at: str,
    meeting_point: str,
    size: Annotated[int, Field(ge=2, le=30)] = 4,
    has_car: bool = False,
    free_seats: Annotated[int, Field(ge=0, le=8)] = 0,
    note: str = "",
) -> dict:
    """Open a trip to Amirsoy, so that others can ask to join. `starts_at` is ISO 8601 with the
    +05:00 offset. `size` counts everybody, also the person. `free_seats` is for other people in
    the person's own car. Needs an account."""
    body = {k: v for k, v in locals().items() if v is not None}
    r = await backend().post("/api/trips", body)
    return {"id": r["id"]}
