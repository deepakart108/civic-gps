// Formatting helpers shared by the dashboard and the Node tests.
// Values are never rounded in storage; rounding here is for display only.

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
  "October", "November", "December"];
const SHORT = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const MINUS = "−";

export function freqOf(metric) {
  const c = metric.cadence || "";
  if (c.startsWith("monthly")) return "M";
  if (c.startsWith("quarterly")) return "Q";
  if (c.startsWith("annual")) return "A";
  if (c.startsWith("daily")) return "D";
  if (c.startsWith("event")) return "E";
  return "M";
}

function parts(iso) {
  const [y, m, d] = iso.split("-").map(Number);
  return { y, m, d };
}

export function formatDate(iso) {
  const { y, m, d } = parts(iso);
  return `${SHORT[m - 1]} ${d}, ${y}`;
}

export function formatPeriod(metric, obs) {
  if (!obs) return "";
  const { y, m } = parts(obs.period_start);
  switch (freqOf(metric)) {
    case "M": return `${MONTHS[m - 1]} ${y}`;
    case "Q": return `Q${Math.floor((m - 1) / 3) + 1} ${y}`;
    case "A": return `${y}–${parts(obs.period_end).y} (5-year estimate)`;
    default: return formatDate(obs.period_start);
  }
}

export function formatShortPeriod(metric, obs) {
  const { y, m } = parts(obs.period_start);
  switch (freqOf(metric)) {
    case "M": return `${SHORT[m - 1]} ${y}`;
    case "Q": return `Q${Math.floor((m - 1) / 3) + 1} ${y}`;
    case "A": return `${y}–${parts(obs.period_end).y}`;
    default: return formatDate(obs.period_start);
  }
}

function withSign(n, text) {
  if (n > 0) return `+${text}`;
  if (n < 0) return `${MINUS}${text}`;
  return text;
}

function money(abs, digits = 2) {
  if (abs >= 1e12) return `$${(abs / 1e12).toFixed(digits)} trillion`;
  if (abs >= 1e9) return `$${(abs / 1e9).toFixed(digits)} billion`;
  if (abs >= 1e6) return `$${(abs / 1e6).toFixed(digits)} million`;
  return `$${Math.round(abs).toLocaleString("en-US")}`;
}

/** Exact dollars and cents from the source's decimal string, e.g. "40813138718473.76" -> "$40,813,138,718,473.76". */
export function formatExactMoney(text) {
  if (typeof text !== "string" || !/^-?[0-9]+(\.[0-9]+)?$/.test(text)) return null;
  const neg = text.startsWith("-");
  const [whole, frac = ""] = text.replace("-", "").split(".");
  const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return `${neg ? MINUS : ""}$${grouped}${frac ? "." + frac.padEnd(2, "0") : ""}`;
}

/** Display a value. Null always reads "Not available", never 0. */
export function formatValue(metric, value, lower = null) {
  if (value === null || value === undefined || Number.isNaN(value)) return "Not available";
  switch (metric.kind) {
    case "rate": return `${value.toFixed(1)}%`;
    case "range": return lower === null || lower === undefined
      ? `${value.toFixed(2)}%` : `${lower.toFixed(2)}%–${value.toFixed(2)}%`;
    case "currency": return (value < 0 ? MINUS : "") + money(Math.abs(value));
    case "currency_millions": return (value < 0 ? MINUS : "") + money(Math.abs(value) * 1e6);
    case "count": return Math.round(value).toLocaleString("en-US");
    case "duration": {
      const secs = Math.round(value * 60);
      return `${Math.floor(secs / 60)} min ${String(secs % 60).padStart(2, "0")} sec`;
    }
    default: return String(value);
  }
}

/** A comparison line, e.g. "+0.2 percentage points vs previous month (October 2026)". */
export function formatChange(metric, cmp) {
  const c = cmp.change;
  let text;
  if (cmp.change_unit === "percentage points") {
    const n = Math.abs(c).toFixed(metric.kind === "range" ? 2 : 1);
    text = Number(n) === 0 ? "No change" : withSign(c, `${n} percentage points`);
  } else {
    const abs = Math.abs(c);
    let body;
    if (metric.kind === "currency") body = money(abs);
    else if (metric.kind === "currency_millions") body = money(abs * 1e6);
    else body = Math.round(abs).toLocaleString("en-US");
    text = c === 0 ? "No change" : withSign(c, body);
    if (cmp.relative_change_pct !== undefined && c !== 0) {
      text += ` (${withSign(cmp.relative_change_pct, `${Math.abs(cmp.relative_change_pct).toFixed(2)}%`)})`;
    }
  }
  const ref = { period_start: cmp.from_period_start, period_end: cmp.from_period_end };
  return `${text} vs ${cmp.label} (${formatShortPeriod(metric, ref)})`;
}

export function stateLabel(state) {
  return {
    live: { text: "Official data", icon: "✓", tone: "good" },
    snapshot: { text: "Dated official figure, not live", icon: "◷", tone: "neutral" },
    stale: { text: "Stale: last refresh failed", icon: "!", tone: "warning" },
    failed: { text: "Refresh failed: no data", icon: "×", tone: "critical" },
    blocked: { text: "Blocked: setup needed", icon: "–", tone: "neutral" },
    pending_source: { text: "Source not yet verified", icon: "…", tone: "neutral" },
  }[state] || { text: state, icon: "?", tone: "neutral" };
}

export function formatTimestamp(iso) {
  if (!iso) return "never";
  const d = new Date(iso);
  return d.toLocaleString("en-US", { timeZone: "America/Chicago", year: "numeric", month: "short",
    day: "numeric", hour: "numeric", minute: "2-digit" }) + " CT";
}
