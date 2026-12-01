"""What today's calls cost, so a bad day has a ceiling."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from ..config import get_settings

# USD per million tokens: input, output. Cache writes cost 1.25x, reads 0.1x.
PRICES = {
    "claude-opus-5-5": (4.0, 20.0),
    "claude-sonnet-5-5": (3.0, 15.0),
    "claude-haiku-5-5": (1.0, 5.0),
}


class BudgetSpent(RuntimeError):
    pass


def _db() -> sqlite3.Connection:
    path = get_settings().data_dir
    path.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path / "agent.db", timeout=10)
    con.execute(
        "create table if not exists usage (day text, kind text, model text, calls int, "
        "input int, output int, cache_write int, cache_read int, usd real, "
        "primary key (day, kind, model))"
    )
    return con


def _today() -> str:
    return datetime.now(ZoneInfo(get_settings().timezone)).date().isoformat()


def cost(model: str, usage: Any) -> float:
    # An unknown model is counted at the dearest known price.
    price_in, price_out = PRICES.get(model, max(PRICES.values()))
    written = getattr(usage, "cache_creation_input_tokens", 0) or 0
    read = getattr(usage, "cache_read_input_tokens", 0) or 0
    tokens_in = usage.input_tokens + written * 1.25 + read * 0.1
    return (tokens_in * price_in + usage.output_tokens * price_out) / 1_000_000


def record(kind: str, model: str, usage: Any) -> float:
    usd = cost(model, usage)
    written = getattr(usage, "cache_creation_input_tokens", 0) or 0
    read = getattr(usage, "cache_read_input_tokens", 0) or 0
    with closing(_db()) as con, con:
        con.execute(
            "insert into usage values (?,?,?,1,?,?,?,?,?) on conflict do update set "
            "calls=calls+1, input=input+excluded.input, output=output+excluded.output, "
            "cache_write=cache_write+excluded.cache_write, "
            "cache_read=cache_read+excluded.cache_read, usd=usd+excluded.usd",
            (_today(), kind, model, usage.input_tokens, usage.output_tokens, written, read, usd),
        )
    return usd


def spent_today() -> float:
    with closing(_db()) as con:
        row = con.execute("select sum(usd) from usage where day=?", (_today(),)).fetchone()
    return row[0] or 0.0


def check() -> None:
    if spent_today() >= get_settings().daily_budget_usd:
        raise BudgetSpent("today's budget is spent")
