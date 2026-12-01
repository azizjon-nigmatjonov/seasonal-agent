"""Writes. The loop never runs these: it stops and asks the person to confirm
(``runtime/write_tools.py``). Votes and complaints are left to people."""

from typing import Literal

from .base import Condition, GearCategory, MeetupKind, Mode, Uzs, backend, guard, mcp


@mcp.tool()
@guard
async def submit_info(
    kind: Literal["article", "alert"],
    text: str,
    source_url: str | None = None,
    resort: str | None = None,
) -> str:
    """Send the person's info to Seasonal. `alert`: urgent and true today (closure, storm, road).
    `article`: everything else; people vote on it for a day. `text` must be the person's own
    words, unchanged: don't rewrite, translate or add to it."""
    body = {"kind": kind, "text": text, "source_url": source_url, "resort": resort}
    r = await backend().post("/api/submissions", body)
    return f"Sent. Tracking code {r['tracking']}. It is checked first, then shown to people."


@mcp.tool()
@guard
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
) -> str:
    """Put the person's own gear up for sale or rent (price per day). Needs an account and a
    phone or Telegram. Ask for what is missing; never invent it."""
    body = {k: v for k, v in locals().items() if v is not None}
    r = await backend().post("/api/listings", body)
    return f"Published: /sale/{r['id']}. Photos can be added on that page."


@mcp.tool()
@guard
async def create_meetup(
    kind: MeetupKind,
    title: str,
    starts_at: str,
    seats: int,
    text: str = "",
    resort: str = "amirsoy",
    meeting_point: str = "",
    share_uzs: int = 0,
    telegram: str | None = None,
) -> str:
    """Offer a seat in a car, look for company, share a lesson or announce an event.
    `starts_at` is ISO 8601 with the +05:00 offset. `share_uzs` is each person's share of the
    cost. Needs an account."""
    body = {k: v for k, v in locals().items() if v is not None}
    r = await backend().post("/api/meetups", body)
    return f"Published as ride {r['id']}. It is on the News page: /"
