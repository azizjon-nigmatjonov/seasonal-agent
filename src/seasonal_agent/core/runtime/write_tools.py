"""Tools that change something. The loop stops at one and returns it as a
``pending_action``; it runs only when the person sends it back confirmed."""

from __future__ import annotations

from typing import Any

WRITE_TOOLS = {"submit_info", "create_listing", "create_trip"}
NEEDS_ACCOUNT = {"create_listing", "create_trip"}


def uzs(amount: int | float) -> str:
    return f"{int(amount):,}".replace(",", " ") + " so'm"


def summarize(tool: str, a: dict[str, Any]) -> list[list[str]]:
    """Label and value pairs for the confirm card. Labels are keys the website
    translates; values are shown as they are."""
    rows: list[list[str]]
    if tool == "submit_info":
        rows = [["kind", a.get("kind", "")], ["text", a.get("text", "")]]
        rows += [["source", a["source_url"]]] if a.get("source_url") else []
    elif tool == "create_listing":
        unit = " / day" if a.get("mode") == "rent" else ""
        rows = [
            ["mode", a.get("mode", "")],
            ["title", a.get("title", "")],
            ["price", uzs(a.get("price_uzs", 0)) + unit],
            ["condition", a.get("condition", "good")],
            ["contact", a.get("phone") or a.get("telegram") or ""],
        ]
    else:
        rows = [
            ["starts_at", a.get("starts_at", "")],
            ["meeting_point", a.get("meeting_point", "")],
            ["people", str(a.get("size", 4))],
            ["free_seats", str(a.get("free_seats", 0)) if a.get("has_car") else ""],
            ["note", a.get("note", "")],
        ]
    return [r for r in rows if r[1]]
