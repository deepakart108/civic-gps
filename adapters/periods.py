"""Period helpers: turn a period start date and frequency into a period end."""
from __future__ import annotations

import calendar
from datetime import date


def month_end(y: int, m: int) -> str:
    return date(y, m, calendar.monthrange(y, m)[1]).isoformat()


def period_end(start: str, freq: str) -> str:
    y, m, d = (int(x) for x in start.split("-"))
    if freq == "M":
        return month_end(y, m)
    if freq == "Q":
        em = m + 2
        return month_end(y, em)
    if freq == "A":
        return f"{y}-12-31"
    return start  # daily


def infer_freq(dates: list[str]) -> str:
    """Infer frequency from the spacing of the last few observation dates."""
    if len(dates) < 2:
        return "D"
    tail = dates[-6:]
    gaps = []
    for a, b in zip(tail, tail[1:]):
        ya, ma, da = (int(x) for x in a.split("-"))
        yb, mb, db = (int(x) for x in b.split("-"))
        gaps.append((date(yb, mb, db) - date(ya, ma, da)).days)
    g = min(gaps)
    if g >= 360:
        return "A"
    if g >= 88:
        return "Q"
    if g >= 28:
        return "M"
    return "D"
