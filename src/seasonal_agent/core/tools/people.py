"""Gear between people, instructors, rides and meetups."""

from typing import Literal

from .base import Discipline, GearCategory, Language, Limit, MeetupKind, Mode, backend, guard, mcp


@mcp.tool()
@guard
async def find_gear(
    query: str | None = None,
    mode: Mode | None = None,
    category: GearCategory | None = None,
    max_price_uzs: int | None = None,
    sort: Literal["new", "cheap", "expensive"] = "new",
    limit: Limit = 8,
) -> dict:
    """Used gear people sell (`sale`) or rent out per day (`rent`). Contacts are shown on the
    listing's page only: link to /sale/<id>."""
    q = """query($q: String, $m: String, $c: String, $p: Int, $s: String!, $n: Int!) {
      listings(q: $q, mode: $m, category: $c, maxPrice: $p, sort: $s, limit: $n) {
        total items { id title mode category brand size condition priceUzs priceUnit city
        status description } } }"""
    return (
        await backend().graphql(q, q=query, m=mode, c=category, p=max_price_uzs, s=sort, n=limit)
    )["listings"]


@mcp.tool()
@guard
async def find_instructors(
    discipline: Discipline | None = None,
    language: Language | None = None,
    max_hourly_uzs: int | None = None,
    available_only: bool = True,
    sort: Literal["rating", "cheap", "experience"] = "rating",
    limit: Limit = 5,
) -> dict:
    """Instructors with their price per hour, years of experience, languages and stars. Phones
    are on the profile page only: link to /instructors/<id>."""
    q = """query($d: String, $l: String, $p: Int, $a: Boolean!, $s: String!, $n: Int!) {
      instructors(discipline: $d, language: $l, maxHourly: $p, available: $a, sort: $s, limit: $n) {
        total items { id name disciplines languages resorts experienceYears hourlyUzs prices
        availability verified rating reviewsCount bio } } }"""
    return (
        await backend().graphql(
            q, d=discipline, l=language, p=max_hourly_uzs, a=available_only, s=sort, n=limit
        )
    )["instructors"]


@mcp.tool()
@guard
async def find_meetups(kind: MeetupKind | None = None, resort: str | None = None) -> list:
    """Shared cars to the mountain (`ride`), people to ride with, group lessons, events. Joining
    is on the meetup's page: link to /meetups/<id>."""
    q = """query($k: String, $r: String) { meetups(kind: $k, resort: $r) {
      id host kind title text resort startsAt meetingPoint seats seatsLeft shareUzs } }"""
    return (await backend().graphql(q, k=kind, r=resort))["meetups"]
