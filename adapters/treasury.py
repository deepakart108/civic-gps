"""Treasury Fiscal Data adapter: Debt to the Penny."""
from __future__ import annotations

import json
from datetime import date
from decimal import Decimal, InvalidOperation

from .base import AdapterError, check_simulated_failure, http_get, make_observation, utc_now

API = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v2/accounting/od/debt_to_penny"
FIELDS = "record_date,tot_pub_debt_out_amt,debt_held_public_amt,intragov_hold_amt"


def _num(v):
    """Exact decimal string -> number, or None. A legacy 0.00 breakout means 'not reported', never zero debt."""
    text = _text(v)
    if text is None:
        return None
    f = float(text)
    if f"{f:.2f}" != f"{Decimal(text):.2f}":
        raise AdapterError(f"Value {text} cannot be held exactly; refusing to round")
    return f


def _text(v):
    if v in (None, "", "null"):
        return None
    try:
        d = Decimal(str(v))
    except InvalidOperation:
        return None
    if d == 0:
        return None
    return f"{d:.2f}"


def parse_response(payload: dict) -> list[dict]:
    data = payload.get("data")
    if not isinstance(data, list) or not data:
        raise AdapterError("Debt to the Penny returned no rows")
    rows = []
    for r in data:
        if "record_date" not in r:
            raise AdapterError("Debt to the Penny row without record_date")
        rows.append({
            "date": r["record_date"],
            "total": _num(r.get("tot_pub_debt_out_amt")),
            "total_text": _text(r.get("tot_pub_debt_out_amt")),
            "public": _num(r.get("debt_held_public_amt")),
            "intragov": _num(r.get("intragov_hold_amt")),
        })
    rows.sort(key=lambda x: x["date"])
    return rows


def thin_history(rows: list[dict], today: date | None = None) -> list[dict]:
    """Keep every business day for the latest 400 days, and the last day of each month before that."""
    today = today or date.today()
    cutoff = date.fromordinal(today.toordinal() - 400).isoformat()
    keep, last_in_month = [], {}
    for r in rows:
        if r["date"] >= cutoff:
            keep.append(r)
        else:
            last_in_month[r["date"][:7]] = r
    return sorted(list(last_in_month.values()) + keep, key=lambda x: x["date"])


def fetch_debt(metric: dict, *, fetch=http_get) -> list[dict]:
    check_simulated_failure(metric["metric_id"])
    retrieved = utc_now()
    start = date(date.today().year - 10, 1, 1).isoformat()
    url = (f"{API}?fields={FIELDS}&filter=record_date:gte:{start}"
           f"&sort=-record_date&page%5Bsize%5D=10000")
    try:
        payload = json.loads(fetch(url).decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise AdapterError(f"Invalid JSON from Treasury: {exc}") from exc
    rows = thin_history(parse_response(payload))
    out = []
    for r in rows:
        out.append(make_observation(
            metric, value=r["total"], value_text=r["total_text"], period_start=r["date"], period_end=r["date"], retrieved_at=retrieved,
            source_url=f"{API}?filter=record_date:eq:{r['date']}",
            raw_vintage=f"Treasury debt_to_penny retrieved {retrieved}",
            components={"debt_held_by_public": r["public"], "intragovernmental_holdings": r["intragov"]},
            quality_flags=[] if r["total"] is not None else ["missing_in_source"]))
    return out
