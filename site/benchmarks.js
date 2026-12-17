// World Benchmarks tab: how does the U.S. compare with its peers?
// Reads data/benchmarks.json (written by pipeline/benchmarks.py). Pure helpers are exported
// for tests; rendering touches the DOM only inside renderBenchmarks().
// All text from the data file is inserted with textContent, never as HTML.

export const OPTIONAL_LABEL = "Add for comparison (not part of the peer median)";

/** "Not available for 2024": an optional country with no value for the shared year. */
export function notAvailableText(year) {
  return `Not available for ${year}`;
}

/** Value with its unit, e.g. "78.9 years" or "Int$74,578". */
export function formatBenchmark(indicator, value) {
  if (value === null || value === undefined || !Number.isFinite(value)) return null;
  const d = Number.isInteger(indicator.decimals) ? indicator.decimals : 1;
  const n = value.toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });
  if (indicator.unit === "years") return `${n} years`;
  if (/international dollars/.test(indicator.unit || "")) return `Int$${n}`;
  return n;
}

/** The U.S. compared with the peer median, in words, or null when either is missing. */
export function focusSummary(indicator, model) {
  const us = model.rows.find((r) => r.focus);
  const ref = model.reference.value;
  if (!us || us.value === null || ref === null) return null;
  const gap = us.value - ref;
  const d = Number.isInteger(indicator.decimals) ? indicator.decimals : 1;
  const rounded = Math.abs(gap).toFixed(d);
  const same = Number(rounded) === 0;
  const gapText = formatBenchmark(indicator, Math.abs(gap));
  const where = same ? "about the same as" : gap > 0 ? `${gapText} above` : `${gapText} below`;
  return `In ${model.year}, the United States is ${where} the peer median.`;
}

/**
 * Everything one chart needs. `show` is a Set of optional ISO3 codes the visitor added.
 * - year and the peer median come from the data file and never depend on `show`;
 * - the bar scale uses every country in the file (shown or not), so bars don't jump when
 *   India or Brazil is added;
 * - bars are sorted high to low; countries without a value for the year come last.
 */
export function chartModel(indicator, show = new Set()) {
  const all = indicator.countries || [];
  const values = all.map((c) => c.value).filter((v) => Number.isFinite(v));
  const ref = indicator.reference?.value;
  if (Number.isFinite(ref)) values.push(ref);
  const max = values.length ? Math.max(...values) : 0;
  const pct = (v) => (max > 0 && Number.isFinite(v) ? Math.max(0, Math.min(100, (v / max) * 100)) : 0);
  const visible = all.filter((c) => c.group === "default" || show.has(c.iso3));
  const rows = visible.map((c) => {
    const ok = Number.isFinite(c.value);
    return {
      iso3: c.iso3, name: c.name, group: c.group, focus: !!c.focus,
      value: ok ? c.value : null,
      text: ok ? formatBenchmark(indicator, c.value) : notAvailableText(indicator.year),
      width: ok ? pct(c.value) : 0,
    };
  });
  rows.sort((a, b) => (b.value ?? -Infinity) - (a.value ?? -Infinity) || a.name.localeCompare(b.name));
  return {
    year: indicator.year,
    max,
    rows,
    reference: {
      label: indicator.reference?.label || "Peer median",
      value: Number.isFinite(ref) ? ref : null,
      text: Number.isFinite(ref) ? formatBenchmark(indicator, ref) : null,
      position: Number.isFinite(ref) ? pct(ref) : null,
      countries: indicator.reference?.countries || [],
    },
  };
}

// ---------------------------------------------------------------- DOM

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") node.className = v;
    else if (k === "text") node.textContent = v;
    else node.setAttribute(k, v === true ? "" : v);
  }
  for (const c of children.flat()) if (c !== null && c !== undefined && c !== false) node.append(c);
  return node;
}

function link(url, text) {
  if (typeof url !== "string" || !url.startsWith("https://")) return document.createTextNode(text);
  return el("a", { href: url, rel: "noopener noreferrer", target: "_blank", text });
}

function chartLabel(ind, model) {
  const parts = model.rows.map((r) => `${r.name} ${r.text}`);
  const ref = model.reference.text ? ` ${model.reference.label}: ${model.reference.text}, a reference, not a target.` : "";
  return `Bar chart, ${ind.title}, ${model.year}. ${parts.join("; ")}.${ref} Exact values are in the table below.`;
}

function renderBars(ind, model) {
  const list = el("div", { class: "bm-bars", role: "img", "aria-label": chartLabel(ind, model) });
  model.rows.forEach((r) => {
    const row = el("div", { class: `bm-row${r.focus ? " is-focus" : ""}${r.value === null ? " is-na" : ""}${r.group === "optional" ? " is-optional" : ""}` });
    row.append(el("div", { class: "bm-line" },
      el("span", { class: "bm-name", text: r.focus ? `${r.name} (U.S.)` : r.name }),
      el("span", { class: "bm-val", text: r.text })));
    const track = el("div", { class: "bm-track" });
    if (r.value !== null) track.append(el("span", { class: "bm-bar", style: `width:${r.width.toFixed(2)}%` }));
    if (model.reference.position !== null) {
      track.append(el("span", { class: "bm-ref", style: `left:${model.reference.position.toFixed(2)}%` }));
    }
    row.append(track);
    list.append(row);
  });
  return list;
}

function renderTable(ind, model) {
  const tbody = el("tbody", {}, model.rows.map((r) => el("tr", { class: r.focus ? "is-focus" : null },
    el("th", { scope: "row", text: r.focus ? `${r.name} (U.S.)` : r.name + (r.group === "optional" ? " (added)" : "") }),
    el("td", { class: "num", text: r.text }))));
  if (model.reference.text) {
    tbody.append(el("tr", { class: "is-ref" },
      el("th", { scope: "row", text: `${model.reference.label} (reference, not a target)` }),
      el("td", { class: "num", text: model.reference.text })));
  }
  return el("div", { class: "tbl-wrap bm-table" }, el("table", {},
    el("caption", { text: `${ind.title}, ${model.year}: exact values` }),
    el("thead", {}, el("tr", {}, el("th", { scope: "col", text: "Country" }), el("th", { scope: "col", class: "num", text: ind.unit === "years" ? "Years" : "International $" }))),
    tbody));
}

function stateNote(ind, formatTimestamp) {
  if (ind.state === "stale") {
    return el("p", { class: "blocker", text: `The last World Bank refresh failed ${formatTimestamp(ind.last_attempt_at)}. Showing the last verified figures from ${formatTimestamp(ind.last_success_at)}. Reason: ${ind.failure_reason}` });
  }
  return null;
}

function renderIndicator(ind, show, formatTimestamp) {
  const id = `bm-${ind.benchmark_id}`;
  const card = el("article", { class: "card bm-card", "aria-labelledby": `${id}-h` });
  card.append(el("h3", { id: `${id}-h`, text: ind.title }));
  card.append(el("p", { class: "bm-unit", text: ind.unit_label }));
  if (ind.state === "failed" || ind.year === null) {
    card.append(el("p", { class: "value na", text: "Not available" }));
    card.append(el("p", { class: "blocker", text: `The World Bank data could not be loaded yet. ${ind.failure_reason ? `Reason: ${ind.failure_reason}` : ""}`.trim() }));
    card.append(el("p", { class: "src" }, "Source: ", link(ind.source_url, ind.source_owner)));
    return card;
  }
  const model = chartModel(ind, show);
  card.append(el("p", { class: "bm-year" }, el("span", { class: "bm-year-n", text: String(model.year) }),
    el("span", { class: "bm-year-why", text: "Latest year with data for all seven G7 countries" })));
  const summary = focusSummary(ind, model);
  if (summary) card.append(el("p", { class: "bm-summary", text: summary }));
  const note = stateNote(ind, formatTimestamp);
  if (note) card.append(note); // append(null) would print the word "null"
  if (model.reference.text) {
    card.append(el("p", { class: "bm-legend" }, el("span", { class: "bm-key", "aria-hidden": "true" }),
      `${model.reference.label}: ${model.reference.text}. A reference point, not a target.`));
  }
  card.append(renderBars(ind, model));
  card.append(el("p", { class: "src" }, "Source: ", link(ind.source_url, `${ind.source_owner} (${ind.indicator_code})`)));
  card.append(renderTable(ind, model));
  const dl = el("dl");
  [
    ["Definition", ind.definition],
    ["Year rule", ind.year_rule],
    ["Peer median", `Median of ${model.reference.countries.length} peers: ${model.reference.countries.map((iso) => ind.countries.find((c) => c.iso3 === iso)?.name || iso).join(", ")}. India and Brazil are never included.`],
    ["World Bank last updated", ind.source_last_updated],
    ["Retrieved", ind.retrieved_at ? formatTimestamp(ind.retrieved_at) : null],
    ["Last refresh attempt", ind.last_attempt_at ? formatTimestamp(ind.last_attempt_at) : null],
  ].filter(([, v]) => v).forEach(([k, v]) => dl.append(el("dt", { text: k }), el("dd", { text: v })));
  card.append(el("details", {}, el("summary", { text: "Methodology and freshness" }), dl));
  return card;
}

/** Render the whole tab into `panel`. `show` persists between renders (the caller keeps it). */
export function renderBenchmarks(panel, data, show, formatTimestamp) {
  const box = el("div", { class: "bm" });
  box.append(el("h2", { class: "bm-q", text: data.question }));
  box.append(el("p", { class: "geo-note", text: data.reference?.description || "" }));
  const optional = [];
  const seen = new Set();
  data.indicators.forEach((i) => i.countries.forEach((c) => {
    if (c.group === "optional" && !seen.has(c.iso3)) { seen.add(c.iso3); optional.push(c); }
  }));
  const charts = el("div", { class: "grid bm-grid" });
  const draw = () => charts.replaceChildren(...data.indicators.map((i) => renderIndicator(i, show, formatTimestamp)));
  if (optional.length) {
    const fs = el("fieldset", { class: "bm-opts" }, el("legend", { text: OPTIONAL_LABEL }));
    optional.forEach((c) => {
      const cb = el("input", { type: "checkbox", id: `bm-add-${c.iso3}`, value: c.iso3 });
      cb.checked = show.has(c.iso3);
      cb.addEventListener("change", () => {
        if (cb.checked) show.add(c.iso3); else show.delete(c.iso3);
        draw();
      });
      fs.append(el("label", { for: `bm-add-${c.iso3}`, class: "bm-opt" }, cb, ` ${c.name}`));
    });
    box.append(fs);
  }
  draw();
  box.append(charts);
  box.append(el("p", { class: "geo-note bm-notice", text: data.notice }));
  panel.append(box);
}
