// Civic GPS dashboard. Reads the static snapshot written by the refresh job.
// All text from data files is inserted with textContent, never as HTML.
import {
  canConnectTrend, dollarYearText, formatChange, formatDate, formatPeriod, formatShortPeriod, formatTimestamp, formatValue,
  formatExactMoney, stateLabel, tabKeyTarget,
} from "./format.js";
import { renderBenchmarks } from "./benchmarks.js";

const TABS = [
  { id: "local", label: "Schaumburg", note: "Village of Schaumburg. Most of the village is in Cook County; a portion is in DuPage County." },
  { id: "county", label: "Cook County", note: "Cook County, Illinois." },
  { id: "state", label: "Illinois", note: "State of Illinois." },
  { id: "federal", label: "United States", note: "National indicators." },
  { id: "world", label: "World benchmarks", note: "The United States next to the other G7 countries, from the World Bank. India and Brazil can be added for comparison." },
  { id: "status", label: "Data status", note: "Refresh history and source health." },
];
const SVGNS = "http://www.w3.org/2000/svg";

function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") el.className = v;
    else if (k === "text") el.textContent = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const c of children.flat()) if (c !== null && c !== undefined && c !== false) el.append(c);
  return el;
}
function s(tag, attrs = {}) {
  const el = document.createElementNS(SVGNS, tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  return el;
}
function safeLink(url, text) {
  // Only official https links from our own config or data are rendered.
  if (typeof url !== "string" || !url.startsWith("https://")) return document.createTextNode(text);
  return h("a", { href: url, rel: "noopener noreferrer", target: "_blank", text });
}

let DATA = null;
let STATUS = null;
let BENCH = null; // loaded on first visit to the World benchmarks tab
const BENCH_SHOW = new Set(); // optional countries the visitor added

async function load() {
  const notice = document.getElementById("notice");
  try {
    const [latest, status] = await Promise.all([
      fetch("data/latest.json", { cache: "no-store" }).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); }),
      fetch("data/status.json", { cache: "no-store" }).then((r) => (r.ok ? r.json() : null)).catch(() => null),
    ]);
    DATA = latest;
    STATUS = status;
    const c = latest.state_counts || {};
    const snaps = c.snapshot ? `, plus ${c.snapshot} dated official ${c.snapshot === 1 ? "figure" : "figures"} from published reports` : "";
    notice.textContent = `Snapshot built ${formatTimestamp(latest.generated_at)}. ${(c.live || 0) + (c.stale || 0)} of ${latest.metrics.length} indicators have refreshed official data${snaps}; the rest say why not.`;
    document.getElementById("generated").textContent = `Snapshot generated ${latest.generated_at} (UTC).`;
    buildTabs();
    const initial = TABS.find((t) => `#${t.id}` === location.hash)?.id || "local";
    select(initial, false);
  } catch (err) {
    notice.textContent = "The data snapshot could not be loaded. No values are shown rather than guessing.";
  }
}

function buildTabs() {
  const bar = document.getElementById("tabs");
  bar.replaceChildren();
  TABS.forEach((t) => {
    const b = h("button", { type: "button", role: "tab", id: `tab-${t.id}`, "aria-controls": "panel", "aria-selected": "false", tabindex: "-1", text: t.label });
    b.addEventListener("click", () => select(t.id, true));
    bar.append(b);
  });
  // One handler on the tablist (roving tabindex): Tab reaches the selected tab,
  // Left/Right move between tabs and wrap, Home/End jump to the first/last tab.
  if (!bar.dataset.keys) {
    bar.dataset.keys = "1";
    bar.addEventListener("keydown", (e) => {
      if (e.altKey || e.ctrlKey || e.metaKey) return;
      const i = TABS.findIndex((x) => `tab-${x.id}` === e.target.id);
      if (i < 0) return;
      const j = tabKeyTarget(e.key, i, TABS.length);
      if (j === null) return;
      e.preventDefault();
      select(TABS[j].id, true);
      const next = document.getElementById(`tab-${TABS[j].id}`);
      next.focus();
      next.scrollIntoView({ block: "nearest", inline: "nearest" });
    });
  }
}

function select(id, push) {
  TABS.forEach((t) => {
    const b = document.getElementById(`tab-${t.id}`);
    const on = t.id === id;
    b.setAttribute("aria-selected", String(on));
    b.tabIndex = on ? 0 : -1;
  });
  const panel = document.getElementById("panel");
  panel.setAttribute("aria-labelledby", `tab-${id}`);
  panel.replaceChildren();
  const tab = TABS.find((t) => t.id === id);
  panel.append(h("p", { class: "geo-note", text: tab.note }));
  if (id === "status") panel.append(renderStatus());
  else if (id === "world") renderWorld(panel);
  else {
    const grid = h("div", { class: "grid" });
    DATA.metrics.filter((m) => m.level === id).forEach((m) => grid.append(renderCard(m)));
    panel.append(grid);
  }
  if (push) history.replaceState(null, "", `#${id}`);
}

async function renderWorld(panel) {
  const msg = h("p", { class: "notice", role: "status", text: "Loading World Bank data\u2026" });
  panel.append(msg);
  try {
    if (!BENCH) {
      const r = await fetch("data/benchmarks.json", { cache: "no-store" });
      if (!r.ok) throw new Error(r.status);
      BENCH = await r.json();
    }
    if (!msg.isConnected) return; // the visitor moved to another tab meanwhile
    msg.remove();
    renderBenchmarks(panel, BENCH, BENCH_SHOW, formatTimestamp);
  } catch (err) {
    msg.textContent = "The World Bank data has not been published yet or could not be loaded. No values are shown rather than guessing.";
  }
}

function badge(state) {
  const l = stateLabel(state);
  return h("span", { class: `badge tone-${l.tone}` }, h("span", { class: "ic", "aria-hidden": "true", text: l.icon }), l.text);
}

function renderCard(m) {
  const card = h("article", { class: "card", "aria-labelledby": `h-${m.metric_id}` });
  card.append(h("h3", { id: `h-${m.metric_id}` }, m.name, h("span", { class: "id", text: m.metric_id })));
  card.append(badge(m.state));
  const latest = m.latest;
  if (latest && m.state === "snapshot" && m.snapshot) {
    const sn = m.snapshot;
    card.append(h("p", { class: "value", text: formatValue(m, latest.value) }));
    card.append(h("p", { class: "period", text: sn.period_label }));
    card.append(h("p", { class: "blocker", text: `Not live. This figure is copied from an official report published ${/^\d{4}-\d{2}-\d{2}$/.test(latest.source_release_at || "") ? formatDate(latest.source_release_at) : latest.source_release_at}, and changes only when a new report comes out.` }));
    card.append(h("p", { class: "target", text: `As published: ${sn.as_published}` }));
    if (sn.scope_note) card.append(h("p", { class: "target", text: sn.scope_note }));
    if (sn.report) card.append(h("p", { class: "target", text: `Report: ${sn.report}` }));
  } else if (latest) {
    card.append(h("p", { class: "value", text: formatValue(m, latest.value, latest.value_lower ?? null) }));
    const exact = formatExactMoney(latest.value_text);
    if (exact) card.append(h("p", { class: "exact", text: `Exact: ${exact}` }));
    const flags = latest.quality_flags || [];
    let period = formatPeriod(m, latest);
    if (flags.includes("preliminary")) period += " · preliminary";
    card.append(h("p", { class: "period", text: period }));
    const dollars = dollarYearText(m, latest);
    if (dollars) card.append(h("p", { class: "target", text: `In ${dollars}` }));
    if (m.comparisons?.length) {
      card.append(h("ul", { class: "changes" }, m.comparisons.map((c) => h("li", { text: formatChange(m, c) }))));
    }
    if (latest.margin_of_error !== null && latest.margin_of_error !== undefined) {
      card.append(h("p", { class: "target", text: `Margin of error (90%): ±${formatValue(m, latest.margin_of_error)}` }));
    } else if ((latest.quality_flags || []).includes("moe_controlled")) {
      card.append(h("p", { class: "target", text: "Margin of error: not published (Census controls this estimate)" }));
    }
    card.append(m.target
      ? h("p", { class: "target" }, `Official target: ${formatValue({ ...m, kind: "rate" }, m.target.value)} (`, safeLink(m.target.source_url, m.target.owner), ")")
      : h("p", { class: "target", text: "Official target: Not published" }));
    if (m.state === "stale") {
      card.append(h("p", { class: "blocker", text: `Last refresh failed ${formatTimestamp(m.last_attempt_at)}. Showing the last verified value from ${formatTimestamp(m.last_success_at)}. Reason: ${m.failure_reason}` }));
    }
    const pts = (m.history || []).filter((p) => p.value !== null);
    if (pts.length > 1 && canConnectTrend(m, pts)) card.append(renderChart(m));
    else if (pts.length > 1) {
      card.append(h("p", { class: "target", text: "No trend line or change shown: each 5-year estimate is in its own year's dollars, so the figures are not directly comparable." }));
    }
  } else {
    card.append(h("p", { class: "value na", text: "Not available" }));
    if (m.blocker) card.append(h("p", { class: "blocker", text: m.blocker }));
    else if (m.failure_reason) card.append(h("p", { class: "blocker", text: `Refresh failed: ${m.failure_reason}` }));
  }
  card.append(h("p", { class: "src" }, "Source: ", safeLink(m.source_url, m.source_owner || "official source")));
  if (latest && m.history?.length && m.state !== "snapshot") card.append(renderTable(m));
  card.append(renderMethod(m));
  return card;
}

function renderMethod(m) {
  const l = m.latest;
  const rows = [
    ["Definition", m.methodology],
    ["Adjustment", m.adjustment],
    ["Price basis", m.price_basis],
    ["Dataset", m.dataset_id],
    ["Cadence", m.cadence],
    ["Observation period", l ? `${formatDate(l.period_start)} to ${formatDate(l.period_end)}` : null],
    [m.state === "snapshot" ? "Checked against the report" : "Retrieved", l ? formatTimestamp(l.retrieved_at) : null],
    ["Source release time", l ? (l.source_release_at || "Not published by the source") : null],
    ["Revision ID", l?.revision_id],
    ["Last refresh attempt", m.last_attempt_at ? formatTimestamp(m.last_attempt_at) : null],
  ].filter(([, v]) => v);
  const dl = h("dl");
  rows.forEach(([k, v]) => dl.append(h("dt", { text: k }), h("dd", { text: v })));
  if (l?.components) {
    Object.entries(l.components).forEach(([k, v]) => dl.append(h("dt", { text: k.replaceAll("_", " ") }), h("dd", { text: formatValue(m, v) })));
  }
  return h("details", {}, h("summary", { text: "Methodology and freshness" }), dl);
}

function renderTable(m) {
  const rows = m.history.slice(-36).reverse();
  const body = h("tbody", {}, rows.map((p) => h("tr", {},
    h("td", { text: formatShortPeriod(m, p) + (p.preliminary ? " (P)" : "") +
      (dollarYearText(m, p) ? ` (${dollarYearText(m, p).replace(" inflation-adjusted", "")})` : "") }),
    h("td", { class: "num", text: formatValue(m, p.value, p.value_lower ?? null) }))));
  const table = h("table", {},
    h("caption", { class: "skip", text: `${m.name}, ${m.geography_name}: most recent ${rows.length} observations` }),
    h("thead", {}, h("tr", {}, h("th", { scope: "col", text: "Period" }), h("th", { scope: "col", class: "num", text: "Value" }))),
    body);
  return h("details", {}, h("summary", { text: `Data table (latest ${rows.length})` }), h("div", { class: "tbl-wrap" }, table));
}

function renderChart(m) {
  const pts = m.history.filter((p) => p.value !== null);
  const W = 320, H = 96, PAD = { l: 2, r: 2, t: 8, b: 8 };
  const vals = pts.flatMap((p) => (p.value_lower !== undefined && p.value_lower !== null ? [p.value, p.value_lower] : [p.value]));
  let lo = Math.min(...vals), hi = Math.max(...vals);
  if (m.kind === "rate" || m.kind === "range") lo = Math.min(lo, 0);
  if (hi === lo) { hi += 1; lo -= 1; }
  const t0 = Date.parse(pts[0].period_start), t1 = Date.parse(pts[pts.length - 1].period_start) || t0 + 1;
  const x = (p) => PAD.l + ((Date.parse(p.period_start) - t0) / Math.max(1, t1 - t0)) * (W - PAD.l - PAD.r);
  const y = (v) => PAD.t + (1 - (v - lo) / (hi - lo)) * (H - PAD.t - PAD.b);
  const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, preserveAspectRatio: "none", role: "img",
    "aria-label": `Trend of ${m.name}, ${m.geography_name}, ${formatShortPeriod(m, pts[0])} to ${formatShortPeriod(m, pts[pts.length - 1])}. The data table below lists the values.` });
  if (lo < 0 && hi > 0) svg.append(s("line", { class: "axis", x1: 0, x2: W, y1: y(0), y2: y(0) }));
  const step = m.kind === "range";
  const path = (key) => pts.map((p, i) => {
    const X = x(p).toFixed(1), Y = y(p[key]).toFixed(1);
    if (i === 0) return `M${X},${Y}`;
    return step ? `H${X}V${Y}` : `L${X},${Y}`;
  }).join("") + (step ? `H${W - PAD.r}` : "");
  if (step) {
    svg.append(s("path", { class: "line", d: path("value_lower"), "vector-effect": "non-scaling-stroke" }));
  }
  svg.append(s("path", { class: "line", d: path("value"), "vector-effect": "non-scaling-stroke" }));
  const cross = s("line", { class: "cross", y1: 0, y2: H, visibility: "hidden", "vector-effect": "non-scaling-stroke" });
  const dot = s("circle", { class: "dot", r: 4, visibility: "hidden" });
  svg.append(cross, dot);
  const tip = document.getElementById("tip");
  const move = (ev) => {
    const r = svg.getBoundingClientRect();
    const px = ((ev.clientX - r.left) / r.width) * W;
    let best = pts[0];
    for (const p of pts) if (Math.abs(x(p) - px) < Math.abs(x(best) - px)) best = p;
    cross.setAttribute("x1", x(best)); cross.setAttribute("x2", x(best)); cross.setAttribute("visibility", "visible");
    dot.setAttribute("cx", x(best)); dot.setAttribute("cy", y(best.value)); dot.setAttribute("visibility", "visible");
    tip.textContent = `${formatShortPeriod(m, best)}: ${formatValue(m, best.value, best.value_lower ?? null)}${best.preliminary ? " (preliminary)" : ""}`;
    tip.hidden = false;
    const tx = Math.min(window.innerWidth - tip.offsetWidth - 8, ev.clientX + 12);
    tip.style.left = `${Math.max(8, tx)}px`;
    tip.style.top = `${ev.clientY - 40}px`;
  };
  const leave = () => { tip.hidden = true; cross.setAttribute("visibility", "hidden"); dot.setAttribute("visibility", "hidden"); };
  svg.addEventListener("pointermove", move);
  svg.addEventListener("pointerdown", move);
  svg.addEventListener("pointerleave", leave);
  const cap = h("div", { class: "chart-cap" },
    h("span", { text: formatShortPeriod(m, pts[0]) }), h("span", { text: formatShortPeriod(m, pts[pts.length - 1]) }));
  return h("div", { class: "chart" }, svg, cap);
}

function renderStatus() {
  const wrap = h("div");
  const c = DATA.state_counts || {};
  wrap.append(h("div", { class: "summary-row" }, Object.entries(c).map(([k, n]) => {
    const b = badge(k); b.append(` · ${n}`); return b;
  })));
  const runs = STATUS?.runs || [];
  const last = runs[runs.length - 1];
  wrap.append(h("p", { text: last
    ? `Last refresh ran ${formatTimestamp(last.started_at)}. ${runs.length} refresh runs are on record.`
    : "No refresh runs are on record yet." }));
  const tbody = h("tbody");
  DATA.metrics.forEach((m) => {
    const r = last?.results?.[m.metric_id];
    let outcome = "Not attempted";
    if (r?.outcome === "success") outcome = r.new_data_since_last_run ? "Success, new or revised data" : "Success, no new release";
    else if (r?.outcome === "failure") outcome = r.kept_last_known_good ? "Failed, kept last verified value" : "Failed";
    tbody.append(h("tr", {},
      h("td", { text: `${m.metric_id} ${m.name}` }),
      h("td", { text: m.geography_name }),
      h("td", {}, badge(m.state)),
      h("td", { text: outcome }),
      h("td", { text: m.last_success_at ? formatTimestamp(m.last_success_at) : "never" }),
      h("td", { text: m.latest ? (m.state === "snapshot" && m.snapshot ? m.snapshot.period_label : formatPeriod(m, m.latest)) : "–" })));
  });
  wrap.append(h("div", { class: "tbl-wrap", style: "max-height:none" }, h("table", { class: "status-table" },
    h("thead", {}, h("tr", {}, ["Indicator", "Geography", "State", "Last run", "Last success", "Latest period"].map((t) => h("th", { scope: "col", text: t })))),
    tbody)));
  const failures = DATA.metrics.filter((m) => m.failure_reason);
  if (failures.length) {
    wrap.append(h("h3", { text: "Failure reasons" }));
    wrap.append(h("ul", {}, failures.map((m) => h("li", { text: `${m.metric_id}: ${m.failure_reason}` }))));
  }
  return wrap;
}

load();
