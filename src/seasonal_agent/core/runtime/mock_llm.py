"""A stand-in for Claude while there is no key (MOCK_LLM=true). It knows a few
words, not language: enough to see the whole product work."""

from __future__ import annotations

import json
import re
from types import SimpleNamespace as NS
from typing import Any

_TOPIC = re.compile(
    r"ski|snow|board|amirsoy|chimgan|chimyon|beldersay|lift|trail|slope|avalanch|"
    r"chang.?i|snoubord|qor|trassa|ko.?tarma|"
    r"лыж|сноу|борд|амирс|чимган|бельдерс|трасс|лавин|снег|канатк|подъ[её]мник",
    re.I,
)
_CYRILLIC = re.compile("[а-яё]", re.I)
_UZBEK = re.compile(r"o['‘’`]|g['‘’`]|\b(va|uchun|bugun|yopiq|ochiq|kerak|qor)\b", re.I)
_CHAT = [
    (r"today|open|closed|bugun|ochiq|yopiq|сегодня|открыт|закрыт", "mountain_today", {}),
    (r"trail|slope|trassa|трасс", "trails", {}),
    (r"instructor|teach|lesson|murabbiy|instruktor|инструктор|урок", "find_instructors", {}),
    (r"price|cost|narx|qancha|necha|цен|сколько", "prices", {}),
    (r"rent|buy|shop|ijara|sotib|прокат|аренд|купить", "places", {}),
    (r"ride|car|mashina|yo.?lovchi|попут|машин", "find_meetups", {}),
    (r"gear|wear|take|kiyim|jihoz|что взять|одеть|экипир", "gear_checklist", {}),
]


def language(text: str) -> str:
    if _CYRILLIC.search(text):
        return "ru"
    return "uz" if _UZBEK.search(text) else "en"


def _say(text: str) -> Any:
    return NS(
        content=[NS(type="text", text=text)],
        stop_reason="end_turn",
        model="mock",
        usage=NS(input_tokens=0, output_tokens=0),
    )


class MockClaude:
    ready = True

    async def create(self, kind: str, **kw: Any) -> Any:
        return getattr(self, kind)(kw["messages"])

    def review(self, messages: list[dict]) -> Any:
        body = messages[0]["content"]
        text = body.split("<submission>\n", 1)[1].rsplit("\n</submission>", 1)[0]
        on_topic = bool(_TOPIC.search(text))
        first = re.split(r"(?<=[.!?])\s|\n", text.strip())[0]
        return _say(
            json.dumps(
                {
                    "on_topic": on_topic,
                    "reason": "ok" if on_topic else "This is not about skiing or snowboarding.",
                    "title": first[:90],
                    "summary": text[:200],
                    "category": "news",
                    "language": language(text),
                    "severity": "danger"
                    if re.search("clos|yopiq|закры", text, re.I)
                    else "warning",
                    "resort": "amirsoy" if re.search("amirs|амирс", text, re.I) else None,
                    "days_valid": 1,
                    "concerns": [],
                }
            )
        )

    def listing(self, messages: list[dict]) -> Any:
        words = messages[0]["content"].split("<words>\n", 1)[1].rsplit("\n</words>", 1)[0]
        price = re.search(r"(\d[\d ]*)\s*(mln|млн|million|ming|тыс)?", words, re.I)
        amount = None
        if price:
            unit = (price[2] or "").lower()
            scale = {"mln": 10**6, "млн": 10**6, "million": 10**6, "ming": 1000, "тыс": 1000}
            amount = int(price[1].replace(" ", "")) * scale.get(unit, 1)
        return _say(
            json.dumps(
                {
                    "mode": "rent" if re.search("rent|ijara|аренд|прокат", words, re.I) else "sale",
                    "category": "snowboard" if re.search("bo(a)?rd|борд", words, re.I) else None,
                    "title": words[:60],
                    "description": words,
                    "brand": None,
                    "size": None,
                    "condition": None,
                    "price_uzs": amount,
                    "missing": ["size", "condition"],
                }
            )
        )

    def chat(self, messages: list[dict]) -> Any:
        last = messages[-1]["content"]
        if not isinstance(last, str):  # tool results: show them
            body = "\n".join(str(b["content"])[:600] for b in last)
            return _say(f"[mock] {body}")
        for pattern, tool, args in _CHAT:
            if re.search(pattern, last, re.I):
                return NS(
                    content=[NS(type="tool_use", id="mock-1", name=tool, input=args)],
                    stop_reason="tool_use",
                    model="mock",
                    usage=NS(input_tokens=0, output_tokens=0),
                )
        return _say("[mock] Ask about today, trails, prices, rental, instructors or rides.")
