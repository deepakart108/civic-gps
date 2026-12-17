// World Benchmarks tab helpers. All numbers here are made up for testing.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { chartModel, focusSummary, formatBenchmark, notAvailableText } from "../../site/benchmarks.js";
import { tabKeyTarget } from "../../site/format.js";

const PEERS = ["CAN", "FRA", "DEU", "ITA", "JPN", "GBR"];
function indicator(over = {}) {
  const countries = [
    ["USA", "United States", "default", 10.0],
    ["CAN", "Canada", "default", 12.0],
    ["FRA", "France", "default", 13.0],
    ["DEU", "Germany", "default", 11.0],
    ["ITA", "Italy", "default", 14.0],
    ["JPN", "Japan", "default", 15.0],
    ["GBR", "United Kingdom", "default", 11.5],
    ["IND", "India", "optional", 7.0],
    ["BRA", "Brazil", "optional", null],
  ].map(([iso3, name, group, value]) => ({ iso3, name, group, focus: iso3 === "USA", value }));
  return {
    benchmark_id: "W01", title: "Life expectancy at birth", unit: "years", decimals: 1, year: 2030,
    reference: { label: "Peer median", value: 12.5, countries: PEERS }, countries, ...over,
  };
}

test("year and peer median come from the data and do not change when India or Brazil is added", () => {
  const base = chartModel(indicator());
  const withBoth = chartModel(indicator(), new Set(["IND", "BRA"]));
  assert.equal(base.year, 2030);
  assert.equal(withBoth.year, 2030);
  assert.equal(base.reference.value, 12.5);
  assert.equal(withBoth.reference.value, 12.5);
  assert.equal(base.reference.position, withBoth.reference.position);
  assert.deepEqual(base.reference.countries, PEERS);
});

test("default view shows the seven G7 countries only", () => {
  const m = chartModel(indicator());
  assert.deepEqual(m.rows.map((r) => r.iso3).sort(), ["CAN", "DEU", "FRA", "GBR", "ITA", "JPN", "USA"]);
  assert.equal(m.rows.filter((r) => r.focus).length, 1);
  assert.equal(m.rows.find((r) => r.focus).iso3, "USA");
});

test("an optional country without a value says Not available for the year, with no bar and no zero", () => {
  const m = chartModel(indicator(), new Set(["BRA"]));
  const bra = m.rows.find((r) => r.iso3 === "BRA");
  assert.equal(bra.value, null);
  assert.equal(bra.text, "Not available for 2030");
  assert.equal(bra.width, 0);
  assert.equal(m.rows[m.rows.length - 1].iso3, "BRA"); // missing values go last
  assert.equal(notAvailableText(2024), "Not available for 2024");
  assert.doesNotMatch(bra.text, /\b0\b/);
});

test("bar scale starts at zero and stays the same when optional countries are toggled", () => {
  const a = chartModel(indicator());
  const b = chartModel(indicator(), new Set(["IND"]));
  assert.equal(a.max, b.max);
  const usA = a.rows.find((r) => r.iso3 === "USA");
  const usB = b.rows.find((r) => r.iso3 === "USA");
  assert.equal(usA.width, usB.width);
  assert.ok(Math.abs(usA.width - (10 / 15) * 100) < 1e-9); // value / max, from zero
});

test("rows are sorted high to low", () => {
  const vals = chartModel(indicator(), new Set(["IND"])).rows.map((r) => r.value);
  assert.deepEqual(vals, [...vals].sort((x, y) => y - x));
});

test("values are formatted with their unit", () => {
  assert.equal(formatBenchmark({ unit: "years", decimals: 1 }, 78.8902), "78.9 years");
  assert.equal(formatBenchmark({ unit: "constant 2021 international dollars", decimals: 0 }, 74578.4), "Int$74,578");
  assert.equal(formatBenchmark({ unit: "years", decimals: 1 }, null), null);
});

test("U.S. summary compares with the peer median in plain words", () => {
  const ind = indicator();
  assert.equal(focusSummary(ind, chartModel(ind)), "In 2030, the United States is 2.5 years below the peer median.");
  const up = indicator({ reference: { label: "Peer median", value: 9.0, countries: PEERS } });
  assert.equal(focusSummary(up, chartModel(up)), "In 2030, the United States is 1.0 years above the peer median.");
});

test("keyboard: Left/Right wrap and Home/End jump across the six tabs", () => {
  assert.equal(tabKeyTarget("ArrowRight", 4, 6), 5);
  assert.equal(tabKeyTarget("ArrowRight", 5, 6), 0);
  assert.equal(tabKeyTarget("ArrowLeft", 0, 6), 5);
  assert.equal(tabKeyTarget("Home", 4, 6), 0);
  assert.equal(tabKeyTarget("End", 0, 6), 5);
});

test("the World benchmarks tab sits before Data status and the existing tabs are unchanged", () => {
  const app = readFileSync(new URL("../../site/app.js", import.meta.url), "utf8");
  const ids = [...app.matchAll(/\{ id: "([a-z]+)", label:/g)].map((m) => m[1]);
  assert.deepEqual(ids, ["local", "county", "state", "federal", "world", "status"]);
});
