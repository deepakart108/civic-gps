import { test } from "node:test";
import assert from "node:assert/strict";
import { formatChange, formatPeriod, formatValue, stateLabel } from "../../site/format.js";

const rate = { kind: "rate", unit: "percent", cadence: "monthly" };
const debt = { kind: "currency", unit: "USD", cadence: "daily (business days)" };
const range = { kind: "range", unit: "percent", cadence: "event-driven" };
const acs = { kind: "count", unit: "people", cadence: "annual (ACS 5-year)" };
const gdp = { kind: "currency_millions", unit: "millions", cadence: "quarterly" };

test("null is never shown as zero", () => {
  for (const m of [rate, debt, range, acs, gdp]) assert.equal(formatValue(m, null), "Not available");
});

test("values", () => {
  assert.equal(formatValue(rate, 4.36), "4.4%");
  assert.equal(formatValue(debt, 40813138718473.76), "$40.81 trillion");
  assert.equal(formatValue(range, 3.75, 3.5), "3.50%–3.75%");
  assert.equal(formatValue(acs, 77571), "77,571");
  assert.equal(formatValue(gdp, 1100000), "$1.10 trillion");
});

test("periods", () => {
  assert.equal(formatPeriod(rate, { period_start: "2026-10-01", period_end: "2026-10-31" }), "October 2026");
  assert.equal(formatPeriod(gdp, { period_start: "2026-07-01", period_end: "2026-09-30" }), "Q3 2026");
  assert.equal(formatPeriod(acs, { period_start: "2019-01-01", period_end: "2023-12-31" }), "2019–2023 (5-year estimate)");
  assert.equal(formatPeriod(debt, { period_start: "2026-12-14", period_end: "2026-12-14" }), "Dec 14, 2026");
});

test("rate changes are percentage points", () => {
  const t = formatChange(rate, { change: 0.2, change_unit: "percentage points", label: "previous month",
    from_period_start: "2026-09-01", from_period_end: "2026-09-30" });
  assert.equal(t, "+0.2 percentage points vs previous month (Sep 2026)");
});

test("level changes include relative change", () => {
  const t = formatChange(debt, { change: -5e9, relative_change_pct: -0.0123, change_unit: "USD", label: "about one year earlier",
    from_period_start: "2025-12-12", from_period_end: "2025-12-12" });
  assert.equal(t, "−$5.00 billion (−0.01%) vs about one year earlier (Dec 12, 2025)");
});

test("every state has a text label, not color alone", () => {
  for (const st of ["live", "stale", "failed", "blocked", "pending_source"]) {
    const l = stateLabel(st);
    assert.ok(l.text.length > 3 && l.icon);
  }
});

import { formatExactMoney } from "../../site/format.js";
test("exact money keeps every cent", () => {
  assert.equal(formatExactMoney("40813138718473.76"), "$40,813,138,718,473.76");
  assert.equal(formatExactMoney("abc"), null);
});

test("dated snapshots are labeled as not live", () => {
  assert.match(stateLabel("snapshot").text, /not live/);
  assert.equal(formatValue({ kind: "currency" }, 131555000000), "$131.56 billion");
});

test("response times read as minutes and seconds, as the village publishes them", () => {
  assert.equal(formatValue({ kind: "duration" }, 281 / 60), "4 min 41 sec");
  assert.equal(formatValue({ kind: "duration" }, 439 / 60), "7 min 19 sec");
  assert.equal(formatValue({ kind: "duration" }, 7), "7 min 00 sec");
});
