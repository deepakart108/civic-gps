import { test } from "node:test";
import assert from "node:assert/strict";
import { canConnectTrend, dollarYearText, needsCommonDollarYear, tabKeyTarget } from "../../site/format.js";

const income = { kind: "currency", unit: "USD", cadence: "annual (ACS 5-year)",
  price_basis: "inflation-adjusted dollars of the final year of each 5-year period" };
const population = { kind: "count", unit: "people", cadence: "annual (ACS 5-year)", price_basis: null };
const p2019 = { period_start: "2015-01-01", period_end: "2019-12-31", value: 80000, price_basis: "2019 inflation-adjusted dollars" };
const p2024 = { period_start: "2020-01-01", period_end: "2024-12-31", value: 97514, price_basis: "2024 inflation-adjusted dollars" };

test("income in 2019 and 2024 dollars gets no connected trend line", () => {
  assert.equal(needsCommonDollarYear(income), true);
  assert.equal(canConnectTrend(income, [p2019, p2024]), false);
  assert.equal(canConnectTrend(income, [{ ...p2019, price_basis: undefined }, p2024]), false);
  assert.equal(canConnectTrend(income, [{ ...p2019, price_basis: p2024.price_basis }, p2024]), true);
});

test("other metrics keep their trend lines", () => {
  assert.equal(canConnectTrend(population, [p2019, p2024]), true);
  assert.equal(canConnectTrend({ kind: "rate", unit: "percent", cadence: "monthly" }, [p2019, p2024]), true);
});

test("the latest income figure keeps a visible dollar-year label", () => {
  assert.equal(dollarYearText(income, p2024), "2024 inflation-adjusted dollars");
  // Older snapshots without a per-observation label fall back to the documented rule (final year of the period).
  assert.equal(dollarYearText(income, { ...p2024, price_basis: income.price_basis }), "2024 inflation-adjusted dollars");
  assert.equal(dollarYearText(population, p2024), null);
});

test("Left/Right wrap and Home/End jump across the five tabs", () => {
  assert.equal(tabKeyTarget("ArrowRight", 0, 5), 1);
  assert.equal(tabKeyTarget("ArrowRight", 4, 5), 0);
  assert.equal(tabKeyTarget("ArrowLeft", 0, 5), 4);
  assert.equal(tabKeyTarget("ArrowLeft", 3, 5), 2);
  assert.equal(tabKeyTarget("Home", 3, 5), 0);
  assert.equal(tabKeyTarget("End", 1, 5), 4);
  assert.equal(tabKeyTarget("Tab", 1, 5), null);
  assert.equal(tabKeyTarget("Enter", 1, 5), null);
});
