"""
【中文】v2 逐时浏览页（取代 v0 级联页）：把骨架模型的逐时与逐日输出（timeseries.json、summary.json）注入一页静态 HTML，
写出 site/explorer.html。气温为网格气温场的全县平均，°F 显示。
    .venv/bin/python scripts/build_explorer.py

v2 hourly explorer (replaces the v0 cascade page): embeds the core model's hourly and daily outputs in one static page.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "site/data/twin/core"
OUT = ROOT / "site/explorer.html"


def main():
    ts = json.loads((CORE / "timeseries.json").read_text(encoding="utf-8"))
    s = json.loads((CORE / "summary.json").read_text(encoding="utf-8"))
    keep = ("time_to_care_min", "heat_visits_excess", "dep_visits", "share_runs_with_any_outage", "pop_hours",
            "hospital_power_hours", "peak_day_extra_visits")
    data = {"run_id": ts["run_id"], "start": ts["start"], "n": ts["n"], "tz": ts["timezone"], "runs": s["runs"],
            "air_c": ts["air_temp_c"], "scen": ts["scenarios"],
            "summary": {k: {f: v[f] for f in keep if f in v} for k, v in s["scenarios"].items()}}
    html = PAGE.replace("/*DATA*/null", json.dumps(data, separators=(",", ":")))
    OUT.write_text(html, encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)} ({ts['run_id']}, {ts['n']} hours)")


PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Hourly explorer · Nashville Heat Twin v2</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500&display=swap" rel="stylesheet">
<style>
:root { --ink: #1f2933; --muted: #5b6570; --line: #d9dde2; --bg: #f3f4f6; --card: #fff;
        --heat: #b5523b; --power: #2b44c2; --health: #c2335f; --s0: #5b7ea3; --s2: #d08a1c; --s4: #c0392b; }
* { box-sizing: border-box; }
body { margin: 0; font-family: "IBM Plex Sans", Arial, sans-serif; color: var(--ink); background: var(--bg); }
.wrap { max-width: 1180px; margin: 0 auto; padding: 36px 28px 60px; }
.kicker { font-family: "IBM Plex Mono", monospace; font-size: 12px; letter-spacing: .08em; color: var(--muted); text-transform: uppercase; }
h1 { font-size: 40px; margin: 6px 0 10px; letter-spacing: -.01em; }
.lede { max-width: 760px; line-height: 1.55; font-size: 16px; margin: 0 0 14px; }
.nav a { margin-right: 18px; color: #1f5c99; font-size: 14px; }
.bar { display: flex; gap: 8px; align-items: center; margin: 26px 0 14px; flex-wrap: wrap; }
.bar span { font-size: 13px; color: var(--muted); margin-right: 6px; }
.bar button { font: 500 14px "IBM Plex Sans", Arial; border: 1px solid var(--line); background: #fff; padding: 7px 14px; border-radius: 6px; cursor: pointer; }
.bar button.on { background: var(--ink); color: #fff; border-color: var(--ink); }
.cards { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin-bottom: 18px; }
.card { background: var(--card); border: 1px solid var(--line); border-radius: 8px; padding: 14px 16px; }
.card .v { font-size: 28px; font-weight: 700; }
.card .l { font-size: 13px; color: var(--muted); margin-top: 2px; line-height: 1.35; }
.panel { background: var(--card); border: 1px solid var(--line); border-radius: 8px; padding: 16px 18px 10px; margin-bottom: 16px; }
.panel h2 { font-size: 17px; margin: 0 0 2px; }
.panel .sub { font-size: 13px; color: var(--muted); margin: 0 0 8px; }
.tag { display: inline-block; font: 600 11px "IBM Plex Mono", monospace; padding: 2px 7px; border-radius: 4px; color: #fff; margin-right: 8px; vertical-align: 2px; }
svg { width: 100%; height: auto; display: block; }
svg text { font-family: "IBM Plex Mono", monospace; font-size: 11px; fill: var(--muted); }
.note { font-size: 13px; color: var(--muted); line-height: 1.5; max-width: 900px; }
.tip { position: fixed; pointer-events: none; background: var(--ink); color: #fff; font: 12px "IBM Plex Mono", monospace; padding: 6px 8px; border-radius: 4px; display: none; white-space: pre; }
@media (max-width: 800px) { .cards { grid-template-columns: repeat(2, 1fr); } }
</style>
</head>
<body>
<div class="wrap">
  <div class="kicker">Nashville heat-cascade digital twin · v2 · Davidson County</div>
  <h1>Hourly explorer</h1>
  <p class="lede">Summer 2023 hour by hour, as the core model runs it: gridded air temperature drives the grid (line A) and heat illness (line B); both end in the added time to care per emergency-department visit. Pick a warming scenario.</p>
  <div class="nav"><a href="index.html">Map</a><a href="results.html">Results</a><a href="architecture/relation-atlas-en.html">Relation atlas</a></div>
  <div class="bar"><span>Scenario</span><button data-s="+0" class="on">2023 observed</button><button data-s="+2">+3.6 °F</button><button data-s="+4">+7.2 °F</button></div>
  <div class="cards" id="cards"></div>
  <div class="panel"><h2><span class="tag" style="background:var(--heat)">Input</span>Air temperature</h2>
    <p class="sub">County mean of the hourly gridded field (NOAA URMA 2.5 km); warming scenarios add a uniform offset.</p><div id="c1"></div></div>
  <div class="panel"><h2><span class="tag" style="background:var(--health)">Line B</span>Extra emergency-department visits per day</h2>
    <p class="sub">Heat illness plus home medical-device users, with carryover between days; line = mean over runs, band = 95th percentile.</p><div id="c2"></div></div>
  <div class="panel"><h2><span class="tag" style="background:var(--power)">Line A</span>Grid: substations down and people without power</h2>
    <p class="sub">Expected number of the 159 substations out of service (bars) and mean population without power (line), each hour.</p><div id="c3"></div></div>
  <p class="note" id="foot"></p>
</div>
<div class="tip" id="tip"></div>
<script>
const D = /*DATA*/null;
const F = c => c * 1.8 + 32, fmt = (v, d = 0) => v == null ? "—" : Number(v).toLocaleString("en-US", { maximumFractionDigits: d, minimumFractionDigits: d });
const t0 = Date.parse(D.start), HOUR = 3600e3;
const local = i => new Date(t0 + i * HOUR).toLocaleString("en-US", { timeZone: D.tz, month: "short", day: "numeric", hour: "numeric" });
const dayLabel = d => new Date(t0 + (d * 24 + 12) * HOUR).toLocaleDateString("en-US", { timeZone: D.tz, month: "short", day: "numeric" });
const SC = { "+0": "var(--s0)", "+2": "var(--s2)", "+4": "var(--s4)" };
let cur = "+0";
const W = 1120, H = 210, mL = 52, mR = 54, mT = 10, mB = 26;
function axes(n, yMax, yFmt, months = true, right = null) {
  const x = i => mL + (W - mL - mR) * i / (n - 1), y = v => H - mB - (H - mB - mT) * v / yMax;
  let s = "";
  for (let k = 0; k <= 4; k++) { const v = yMax * k / 4; s += `<line x1="${mL}" x2="${W - mR}" y1="${y(v)}" y2="${y(v)}" stroke="#eceef1"/><text x="${mL - 6}" y="${y(v) + 4}" text-anchor="end">${yFmt(v)}</text>`; }
  if (right) for (let k = 0; k <= 4; k++) { const v = right.max * k / 4; s += `<text x="${W - mR + 6}" y="${y(v * yMax / right.max) + 4}">${right.fmt(v)}</text>`; }
  if (months) { const per = n / 92; [["Jun 1", 0], ["Jul 1", 30], ["Aug 1", 61], ["Aug 31", 91]].forEach(([l, d]) => { const xi = x(Math.min(n - 1, d * per)); s += `<line x1="${xi}" x2="${xi}" y1="${mT}" y2="${H - mB}" stroke="#e3e6ea"/><text x="${xi}" y="${H - 8}" text-anchor="middle">${l}</text>`; }); }
  return { x, y, s };
}
const path = (arr, x, y) => arr.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(v).toFixed(1)}`).join("");
function hover(el, n, xOf, text) {
  const tip = document.getElementById("tip"), svg = el.querySelector("svg");
  svg.addEventListener("mousemove", e => { const r = svg.getBoundingClientRect(), sx = (e.clientX - r.left) * W / r.width;
    const i = Math.max(0, Math.min(n - 1, Math.round((sx - mL) / (W - mL - mR) * (n - 1))));
    tip.textContent = text(i); tip.style.display = "block"; tip.style.left = e.clientX + 12 + "px"; tip.style.top = e.clientY + 12 + "px"; });
  svg.addEventListener("mouseleave", () => tip.style.display = "none");
}
function draw() {
  const S = D.scen[cur], off = { "+0": 0, "+2": 2, "+4": 4 }[cur], n = D.n;
  // cards
  const sm = D.summary[cur], t = sm.time_to_care_min;
  document.getElementById("cards").innerHTML = [
    [`+${fmt(t["50"], 1)} min`, "added time to care per ED visit, median summer"],
    [`+${fmt(t["95"], 1)} min`, "95th-percentile summer"],
    [fmt(sm.heat_visits_excess.mean), "extra heat-illness ED visits per summer (mean)"],
    [fmt(sm.share_runs_with_any_outage * 100, 1) + "%", "summers with at least one heat outage"]]
    .map(([v, l]) => `<div class="card"><div class="v" style="color:${SC[cur]}">${v}</div><div class="l">${l}</div></div>`).join("");
  // air temperature
  const T = D.air_c.map(c => F(c + off)), B0 = 50, A = axes(n, 60, v => fmt(v + B0) + "°");
  document.getElementById("c1").innerHTML = `<svg viewBox="0 0 ${W} ${H}">${A.s}<path d="${path(D.air_c.map(c => F(c) - B0), A.x, A.y)}" fill="none" stroke="#b9bfc6" stroke-width="1"/>` +
    (off ? `<path d="${path(T.map(v => v - B0), A.x, A.y)}" fill="none" stroke="${SC[cur]}" stroke-width="1"/>` : "") + `</svg>`;
  hover(document.getElementById("c1"), n, A.x, i => `${local(i)}\n${fmt(T[i], 1)} °F`);
  // daily ED visits
  const m = S.extra_ed_day_mean || [], p = S.extra_ed_day_p95 || [], nd = m.length;
  if (nd) {
    const ym = Math.max(...Object.values(D.scen).map(s => Math.max(...(s.extra_ed_day_p95 || [0])))) * 1.05 || 1, B = axes(nd, ym, v => fmt(v));
    const band = path(p, B.x, B.y) + p.map((_, i) => `L${B.x(nd - 1 - i).toFixed(1)} ${B.y(0).toFixed(1)}`).join("") + "Z";
    document.getElementById("c2").innerHTML = `<svg viewBox="0 0 ${W} ${H}">${B.s}<path d="${path(p, B.x, B.y)}" fill="none" stroke="${SC[cur]}" stroke-opacity=".35" stroke-dasharray="3 2"/>` +
      `<path d="${band}" fill="${SC[cur]}" fill-opacity=".08"/><path d="${path(m, B.x, B.y)}" fill="none" stroke="${SC[cur]}" stroke-width="2"/></svg>`;
    hover(document.getElementById("c2"), nd, B.x, i => `${dayLabel(i)}\nmean ${fmt(m[i], 1)} · p95 ${fmt(p[i], 1)} extra visits`);
  } else document.getElementById("c2").innerHTML = `<p class="note">Daily visits are not in this model run.</p>`;
  // grid
  const sd = S.subs_down_mean, po = S.pop_out_mean;
  const ymS = Math.max(0.05, ...Object.values(D.scen).map(s => Math.max(...s.subs_down_mean))) * 1.1, ymP = Math.max(1, ...Object.values(D.scen).map(s => Math.max(...s.pop_out_mean))) * 1.1;
  const C = axes(n, ymS, v => fmt(v, 2), true, { max: ymP, fmt: v => fmt(v) });
  const bars = sd.map((v, i) => v > 0.0005 ? `<rect x="${C.x(i).toFixed(1)}" y="${C.y(v).toFixed(1)}" width="1.4" height="${(C.y(0) - C.y(v)).toFixed(1)}" fill="var(--power)" opacity=".55"/>` : "").join("");
  document.getElementById("c3").innerHTML = `<svg viewBox="0 0 ${W} ${H}">${C.s}${bars}<path d="${path(po.map(v => v * ymS / ymP), C.x, C.y)}" fill="none" stroke="${SC[cur]}" stroke-width="1.2"/></svg>`;
  hover(document.getElementById("c3"), n, C.x, i => `${local(i)}\n${fmt(sd[i], 3)} substations down\n${fmt(po[i])} people without power`);
}
document.querySelectorAll(".bar button").forEach(b => b.addEventListener("click", () => {
  document.querySelectorAll(".bar button").forEach(x => x.classList.toggle("on", x === b)); cur = b.dataset.s; draw(); }));
document.getElementById("foot").textContent = `Model run ${D.run_id}, ${fmt(D.runs)} Monte Carlo summers per scenario. Line A is rare under heat alone: most hours have no expected substation failure. Research prototype; model estimates, not forecasts.`;
draw();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
