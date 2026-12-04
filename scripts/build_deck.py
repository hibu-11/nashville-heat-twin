"""
【中文】生成项目进展汇报 PPT（英文，16:9）：图表由当前模型输出画出，模型重跑后再执行本脚本即可更新。
输出 ~/Downloads/heat-twin-deck/Heat_Twin_Project_Update.pptx（及 fig/ 下的图）。不放进仓库，也不上传。
    .venv/bin/python scripts/build_deck.py [--out ~/Downloads/heat-twin-deck]

Builds the project-update slide deck (English, 16:9) from the current model outputs.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from pptx import Presentation  # noqa: E402
from pptx.dml.color import RGBColor  # noqa: E402
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE  # noqa: E402
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN  # noqa: E402
from pptx.oxml.ns import qn  # noqa: E402
from pptx.util import Emu, Inches, Pt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "site/data/twin/core"
EVID = ROOT / "twin/evidence"
SITE = "https://hibu-11.github.io/nashville-heat-twin/"

# 【中文】与成果网页一致的配色 / palette shared with the results page
C = {"ink": "#15202b", "muted": "#5a6772", "rule": "#d6dce1", "soft": "#eef1f4", "paper": "#ffffff",
     "s0": "#5a7894", "s2": "#c98213", "s4": "#c23a1e", "heat": "#d8642c", "device": "#6d4ac4", "power": "#2d4cc0",
     "cong": "#8f6c00", "water": "#0c8582", "t1": "#2b8a3e", "t2": "#1c7ed6", "t3": "#e8590c", "t4": "#c92a2a"}
FONT = "Arial"
SC = ["+0", "+2", "+4"]


def rgb(h):
    h = C.get(h, h).lstrip("#")          # 【中文】接受色名或十六进制 / palette name or hex
    return RGBColor(int(h[:2], 16), int(h[2:4], 16), int(h[4:], 16))


def read(p):
    p = Path(p)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


# ------------------------------------------------------------------------------------------------ charts
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 13, "axes.edgecolor": C["rule"], "axes.labelcolor": C["ink"],
                     "xtick.color": C["muted"], "ytick.color": C["muted"], "axes.spines.top": False, "axes.spines.right": False,
                     "axes.titleweight": "bold", "axes.titlesize": 14, "axes.titlecolor": C["ink"]})


def save(fig, path):
    fig.savefig(path, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return path


def fig_ttc(S, out):
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    for i, s in enumerate(SC):
        t = S["scenarios"][s]["time_to_care_min"]
        col = C["s" + s[1]]
        ax.plot([t["5"], t["95"]], [i, i], color=col, lw=10, alpha=0.3, solid_capstyle="round")
        ax.plot(t["50"], i, "o", color=col, ms=13)
        ax.plot(t["mean"], i, "D", mfc="white", mec=col, mew=2, ms=9)
        ax.text(t["95"] + 0.12, i, f"p95 {t['95']:.1f}", va="center", color=C["muted"], fontsize=12)
        ax.text(t["50"], i + 0.28, f"{t['50']:.2f}", ha="center", color=col, fontsize=12, fontweight="bold")
    ax.set_yticks(range(3), [f"{s} °C" for s in SC])
    ax.set_ylim(-0.6, 2.7)
    ax.set_xlim(0, max(S["scenarios"]["+4"]["time_to_care_min"]["95"] * 1.25, 3))
    ax.set_xlabel("Added minutes per emergency-department visit")
    ax.grid(axis="x", color=C["soft"])
    ax.text(0.0, -0.32, "● median   ◇ mean   bar: 5th–95th percentile of model summers", transform=ax.transAxes, color=C["muted"], fontsize=11)
    return save(fig, out)


def fig_outages(S, out):
    fig, (a, b) = plt.subplots(1, 2, figsize=(8.2, 3.4))
    cols = [C["s0"], C["s2"], C["s4"]]
    v = [S["scenarios"][s]["share_runs_with_any_outage"] * 100 for s in SC]
    a.bar(SC, v, color=cols, width=0.6)
    for i, x in enumerate(v):
        a.text(i, x + 1, f"{x:.0f}%", ha="center", fontsize=12, color=C["ink"])
    a.set_title("Summers with a heat outage")
    a.set_ylim(0, max(v) * 1.3)
    a.set_yticks([])
    a.spines["left"].set_visible(False)
    p = [S["scenarios"][s]["pop_hours"]["mean"] for s in SC]
    b.bar(SC, p, color=cols, width=0.6)
    for i, x in enumerate(p):
        b.text(i, x * 1.03 + max(p) * 0.01, f"{x / 1e3:,.0f}k", ha="center", fontsize=12, color=C["ink"])
    b.set_title("Person-hours without power (mean)")
    b.set_ylim(0, max(p) * 1.3)
    b.set_yticks([])
    b.spines["left"].set_visible(False)
    for ax in (a, b):
        ax.set_xticks(range(3), [f"{s} °C" for s in SC])
    fig.tight_layout()
    return save(fig, out)


REL = {"R21": "Heat exposure → heat illness", "R19": "Outdoor heat warms homes", "R22": "Extra patients lengthen ED waits",
       "R24": "Device users go to the ED", "R02": "Cooling load responds to heat", "R04": "Hot transformers fail",
       "R07": "Outage lasts the restoration time", "R01": "Spatial temperature field", "R13": "Outage darkens signals"}


def fig_drivers(Cn, out):
    rows = [(REL[k], Cn["relations"][k]["contribution"]["+4"]["time_to_care_min"]) for k in REL if k in Cn["relations"]]
    rows = [r for r in rows if abs(r[1]) >= 0.003]
    rows.sort(key=lambda r: r[1])
    fig, ax = plt.subplots(figsize=(7.4, 0.45 * len(rows) + 0.9))
    y = np.arange(len(rows))
    vals = [r[1] * 100 for r in rows]
    cols = [C["heat"] if "heat" in r[0].lower() or "homes" in r[0] else (C["s0"] if r[1] < 0 else (C["device"] if "ED" in r[0] else C["power"])) for r in rows]
    ax.barh(y, vals, color=cols, height=0.62)
    for i, v in enumerate(vals):
        ax.text(v + (1.5 if v >= 0 else -1.5), i, f"{v:.0f}%", va="center", ha="left" if v >= 0 else "right", fontsize=12)
    ax.set_yticks(y, [r[0] for r in rows])
    ax.axvline(0, color=C["muted"], lw=1)
    ax.set_xlim(min(0, min(vals)) - 15, 115)
    ax.set_xlabel("Share of the +4 °C mean removed when the link is switched off")
    ax.grid(axis="x", color=C["soft"])
    return save(fig, out)


def fig_bands(E, out):
    bins = E["scenarios"]["+4"]["bins"]
    keys = [("heat", "Heat illness", C["heat"]), ("device", "Home medical devices", C["device"]), ("power", "Hospital power loss", C["power"]),
            ("congestion", "Congestion", C["cong"])]
    fig, ax = plt.subplots(figsize=(7.4, 3.6))
    x = np.arange(len(bins))
    bottom = np.zeros(len(bins))
    for k, lab, col in keys:
        v = np.array([b[k] for b in bins])
        ax.bar(x, v, bottom=bottom, color=col, label=lab, width=0.62)
        bottom += v
    for i, b in enumerate(bins):
        ax.text(i, bottom[i] * 1.02 + 0.2, f"{b['total']:.1f}", ha="center", fontsize=12, color=C["ink"])
    ax.set_xticks(x, [b["bin"].replace(" and above", "+") for b in bins], fontsize=11)
    ax.set_ylabel("Added minutes per visit")
    ax.set_ylim(0, bottom.max() * 1.18)
    ax.legend(frameon=False, fontsize=11, loc="upper left")
    ax.set_title("+4 °C summers grouped from typical to worst")
    return save(fig, out)


def fig_valid(V, Vb, out):
    P, Pb = V["V1_power_outages"], (Vb or {}).get("V1_power_outages", {})
    cls = [c for c in ("cool", "warm", "hot", "extreme") if c in P["classes"]]
    names = {"cool": "Cool\n< 32 °C", "warm": "Warm\n32–35 °C", "hot": f"Hot\n35–{P['extreme_threshold_c']} °C", "extreme": f"Extreme\n≥ {P['extreme_threshold_c']} °C"}
    fig, ax = plt.subplots(figsize=(7.6, 3.8))
    for i, c in enumerate(cls):
        o = P["classes"][c]
        ax.plot([i - 0.22] * 2, o["obs_mean_excess_ci95"], color=C["ink"], lw=6, alpha=0.3, solid_capstyle="round")
        ax.plot(i - 0.22, o["obs_mean_excess"], "o", color=C["ink"], ms=10, label="Observed (95% CI)" if i == 0 else None)
        b = (Pb.get("classes") or {}).get(c)
        if b:
            ax.plot([i] * 2, b["model_5_95"], color=C["muted"], lw=6, alpha=0.25, solid_capstyle="round")
            ax.plot(i, b["model_mean"], "o", mfc="white", mec=C["muted"], ms=9, mew=2, label="Model before calibration" if i == 0 else None)
        ax.plot([i + 0.22] * 2, o["model_5_95"], color=C["power"], lw=6, alpha=0.35, solid_capstyle="round")
        ax.plot(i + 0.22, o["model_mean"], "o", color=C["power"], ms=10, label="Model after calibration" if i == 0 else None)
    ax.axhline(0, color=C["muted"], lw=1)
    ax.set_xticks(range(len(cls)), [names[c] + f"\n{P['classes'][c]['days']} days" for c in cls], fontsize=11)
    ax.set_ylabel("Extra customers out per day")
    ax.grid(axis="y", color=C["soft"])
    ax.legend(frameon=False, fontsize=11, loc="upper left")
    return save(fig, out)


def fig_load(V, Vb, out):
    L, Lb = V["V3_cooling_load"]["bins"], (Vb or {}).get("V3_cooling_load", {}).get("bins", [])
    fig, ax = plt.subplots(figsize=(6.2, 3.6))
    x = [b["mean_temp_f"] for b in L]
    ax.axvspan(95, 101, color=C["s4"], alpha=0.07)
    ax.vlines(x, [b["observed_p10_p90"][0] for b in L], [b["observed_p10_p90"][1] for b in L], color=C["ink"], alpha=0.3, lw=3)
    ax.plot(x, [b["observed_load_ratio"] for b in L], "o", color=C["ink"], ms=8, label="TVA observed (p10–p90)")
    if Lb:
        ax.plot([b["mean_temp_f"] for b in Lb], [b["model_low_mid_high"][1] for b in Lb], "--", color=C["muted"], lw=2, label="Model before")
    ax.plot(x, [b["model_low_mid_high"][1] for b in L], "-", color=C["power"], lw=2.5, label="Model after")
    ax.set_xlabel("Air temperature (°F)")
    ax.set_ylabel("Load relative to 75–80 °F")
    ax.legend(frameon=False, fontsize=11, loc="upper left")
    ax.grid(color=C["soft"])
    return save(fig, out)


# ------------------------------------------------------------------------------------------------ slide helpers
W, H = Inches(13.333), Inches(7.5)


def text(slide, x, y, w, h, runs, size=16, color="ink", bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, spacing=1.1):
    """runs: str or list of paragraphs; a paragraph is str or list of (text, {bold, color, size})"""
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.04)
    paras = runs if isinstance(runs, list) else [runs]
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = spacing
        parts = [(para, {})] if isinstance(para, str) else para
        for t, f in parts:
            r = p.add_run()
            r.text = t
            r.font.name = FONT
            r.font.size = Pt(f.get("size", size))
            r.font.bold = f.get("bold", bold)
            r.font.color.rgb = rgb(C[f.get("color", color)])
    return tb


def bullets(slide, x, y, w, h, items, size=16, gap=8, color="ink"):
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(gap)
        p.line_spacing = 1.08
        head, rest = (it if isinstance(it, tuple) else ("", it))
        r0 = p.add_run()
        r0.text = "■  "
        r0.font.size, r0.font.name = Pt(size - 6), FONT
        r0.font.color.rgb = rgb(C["s4"])
        if head:
            r = p.add_run()
            r.text = head + " "
            r.font.bold, r.font.size, r.font.name = True, Pt(size), FONT
            r.font.color.rgb = rgb(C[color])
        r = p.add_run()
        r.text = rest
        r.font.size, r.font.name = Pt(size), FONT
        r.font.color.rgb = rgb(C[color])
    return tb


def box(slide, x, y, w, h, fill="soft", line=None, shape=MSO_SHAPE.RECTANGLE):
    s = slide.shapes.add_shape(shape, x, y, w, h)
    s.fill.solid()
    s.fill.fore_color.rgb = rgb(C[fill])
    if line:
        s.line.color.rgb = rgb(C[line])
        s.line.width = Pt(1.25)
    else:
        s.line.fill.background()
    s.shadow.inherit = False
    return s


def label_box(slide, x, y, w, h, title, sub="", fill="paper", line="rule", color="ink", size=13):
    s = box(slide, x, y, w, h, fill, line)
    tf = s.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = Inches(0.06)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = title
    r.font.size, r.font.bold, r.font.name = Pt(size), True, FONT
    r.font.color.rgb = rgb(C[color])
    for line in (sub.split("\n") if sub else []):     # 【中文】换行拆成段落（Keynote 不接受文字中的换行符）/ one paragraph per line
        p2 = tf.add_paragraph()
        p2.alignment = PP_ALIGN.CENTER
        r2 = p2.add_run()
        r2.text = line
        r2.font.size, r2.font.name = Pt(size - 3), FONT
        r2.font.color.rgb = rgb(C["muted"])
    return s


def arrow(slide, x1, y1, x2, y2, color="muted", width=1.75):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, x1, y1, x2, y2)
    c.line.color.rgb = rgb(C[color])
    c.line.width = Pt(width)
    ln = c.line._get_or_add_ln()
    tail = ln.makeelement(qn("a:tailEnd"), {"type": "triangle", "w": "med", "len": "med"})
    ln.append(tail)
    return c


def table(slide, x, y, w, rows, col_w=None, size=13, head_fill="ink", row_h=0.42, hl_rows=()):
    nr, nc = len(rows), len(rows[0])
    t = slide.shapes.add_table(nr, nc, x, y, w, Inches(row_h * nr)).table
    if col_w:
        for j, cw in enumerate(col_w):
            t.columns[j].width = Inches(cw)
    for i, r in enumerate(rows):
        t.rows[i].height = Inches(row_h)
        for j, v in enumerate(r):
            cell = t.cell(i, j)
            cell.margin_left = cell.margin_right = Inches(0.08)
            cell.margin_top = cell.margin_bottom = Inches(0.03)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            cell.fill.fore_color.rgb = rgb(C[head_fill] if i == 0 else ("soft" if i in hl_rows else "paper"))
            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.CENTER
            run = p.add_run()
            run.text = str(v)
            run.font.name, run.font.size = FONT, Pt(size)
            run.font.bold = i == 0 or i in hl_rows
            run.font.color.rgb = rgb(C["paper"] if i == 0 else C["ink"])
    return t


class Deck:
    def __init__(self):
        self.p = Presentation()
        self.p.slide_width, self.p.slide_height = W, H
        self.n = 0

    def slide(self, title, kicker="", section=""):
        s = self.p.slides.add_slide(self.p.slide_layouts[6])
        self.n += 1
        box(s, 0, 0, Inches(0.16), H, "s4")
        if section:
            text(s, Inches(0.6), Inches(0.32), Inches(9), Inches(0.35), section.upper(), size=11, color="muted", bold=True)
        text(s, Inches(0.6), Inches(0.58), Inches(12.2), Inches(0.8), title, size=28, bold=True)
        if kicker:
            text(s, Inches(0.6), Inches(1.3), Inches(12.2), Inches(0.6), kicker, size=16, color="muted")
        line = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(0.6), Inches(7.0), Inches(12.73), Inches(7.0))
        line.line.color.rgb = rgb(C["rule"])
        text(s, Inches(0.6), Inches(7.05), Inches(9), Inches(0.3), "Nashville Heat-Cascade Digital Twin · project update", size=10, color="muted")
        text(s, Inches(11.7), Inches(7.05), Inches(1.0), Inches(0.3), str(self.n), size=10, color="muted", align=PP_ALIGN.RIGHT)
        return s

    # 【中文】不写演讲者备注：python-pptx 生成的备注页 Keynote 打不开 / no speaker notes: Keynote cannot open python-pptx notes pages


def picture(s, path, x, y, w=None, h=None):
    return s.shapes.add_picture(str(path), x, y, width=w, height=h)


# ------------------------------------------------------------------------------------------------ deck
def build(out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    fig = out_dir / "fig"
    fig.mkdir(exist_ok=True)
    S, Cn, E = read(CORE / "summary.json"), read(CORE / "contrib.json"), read(CORE / "extremes.json")
    V, Vb, HM = read(CORE / "validation.json"), read(EVID / "validation_precalibration.json"), read(EVID / "outage_history_match.json")
    LS, RS = read(EVID / "load_saturation.json"), read(EVID / "eaglei_restoration.json")
    V_ = read(CORE / "contrib_variants.json")
    TI, XS = read(CORE / "tiers.json"), read(CORE / "extreme_scenarios.json")
    T4 = {t["key"]: t["scenarios"]["+4"] for t in TI["tiers"]} if TI else {}
    sc = S["scenarios"]
    t0, t4 = sc["+0"]["time_to_care_min"], sc["+4"]["time_to_care_min"]
    top = E["scenarios"]["+4"]["bins"][-1]
    P = V["V1_power_outages"]
    X, Xb = P["extreme_minus_cool"], (Vb or {}).get("V1_power_outages", {}).get("extreme_minus_cool", {})
    ext = P["classes"]["extreme"]
    temp_src = (S.get("temperature") or {}).get("source", "bna")
    temp_txt = "NOAA URMA 2.5 km hourly analysis" if temp_src == "urma" else "BNA airport hourly record + 2022 traverse field"

    f_ttc, f_out = fig_ttc(S, fig / "time_to_care.png"), fig_outages(S, fig / "outages.png")
    f_drv, f_band = fig_drivers(Cn, fig / "drivers.png"), fig_bands(E, fig / "bands.png")
    f_val, f_load = fig_valid(V, Vb, fig / "validation_classes.png"), fig_load(V, Vb, fig / "load.png")

    d = Deck()
    # 1 title
    s = d.p.slides.add_slide(d.p.slide_layouts[6])
    d.n += 1
    box(s, 0, 0, W, H, "ink")
    box(s, Inches(0.8), Inches(2.35), Inches(0.12), Inches(2.2), "s4")
    text(s, Inches(1.15), Inches(1.6), Inches(11), Inches(0.5), "PROJECT UPDATE · " + dt.date.today().strftime("%B %Y").upper(), size=14, color="rule", bold=True)
    text(s, Inches(1.15), Inches(2.25), Inches(11.5), Inches(1.6), "Nashville Heat-Cascade Digital Twin", size=44, color="paper", bold=True)
    text(s, Inches(1.15), Inches(3.45), Inches(11), Inches(1.2),
         "How much longer does emergency care take when summer gets hotter, and why?", size=22, color="rule")
    text(s, Inches(1.15), Inches(5.6), Inches(11), Inches(0.9),
         [f"Davidson County, Tennessee · {S['population_in_zones']:,} people · {S['network']['substations']} substations · {S['network']['hospitals']} hospitals",
          f"Results: {SITE}results.html"], size=14, color="rule")

    # 2 why
    s = d.slide("One question, one measure", "Heat stresses the grid, water, roads and people at once. The twin follows all of them to a single endpoint.", "The project")
    label_box(s, Inches(0.6), Inches(2.2), Inches(5.6), Inches(1.6), "Time to care",
              "Added minutes per emergency visit\non the summer's busiest day\n= travel + waiting", fill="soft", line="s4", size=24)
    bullets(s, Inches(6.7), Inches(2.1), Inches(6.0), Inches(4.5), [
        ("Why this measure.", "Every pathway, from substation failures to heat illness, ends at the hospital door; one unit lets them be compared and added."),
        ("Scenarios.", "Summer 2023 as observed (+0 °C), and uniform warming of +2 and +4 °C."),
        ("Monte Carlo.", f"{S['runs']:,} model summers per scenario; every uncertain parameter is drawn from its range."),
        ("Study area.", f"Davidson County: {S['population_in_zones']:,} people, {S['network']['zones']} power service zones, {S['network']['signals']:,} traffic signals, {S['network']['water_plants']} water plants.")], size=16)
    label_box(s, Inches(0.6), Inches(4.2), Inches(2.7), Inches(1.1), "Line A", "infrastructure reaches hospitals", fill="paper", line="power")
    label_box(s, Inches(3.5), Inches(4.2), Inches(2.7), Inches(1.1), "Line B", "more people need care", fill="paper", line="heat")
    text(s, Inches(0.6), Inches(5.5), Inches(5.6), Inches(1.2), "Line A adds travel time (closures, dark signals); line B adds waiting (extra patients). Both are simulated hour by hour.", size=13, color="muted")

    # 3 model
    s = d.slide("How the model works", "Hourly simulation from air temperature to time to care; every link has a source and a confidence tier.", "The project")
    y1, y2, bw, bh = Inches(2.15), Inches(4.35), Inches(1.95), Inches(0.95)
    xs = [Inches(0.6 + 2.15 * i) for i in range(6)]
    A = [("Air temperature", "2.5 km grid, hourly"), ("Cooling load", "+ base load"), ("Transformer hot spot", "IEEE C57.91"),
         ("Substation failure", "probit fragility"), ("Zone outage", "restoration per failure"), ("Hospitals, signals", "closures, congestion")]
    for i, (t, sub) in enumerate(A):
        label_box(s, xs[i], y1, bw, bh, t, sub, line="power" if i else "ink")
        if i:
            arrow(s, xs[i - 1] + bw, y1 + bh / 2, xs[i], y1 + bh / 2)
    B = [("Indoor heat", "homes without AC, lost AC"), ("Heat illness", "calibrated on TN ED visits"), ("Device users", "outage outlasts battery"),
         ("ED demand", "peak-day extra visits"), ("ED waiting", "per-hospital queue")]
    xb = [Inches(0.6 + 2.15 * i) for i in range(5)]
    for i, (t, sub) in enumerate(B):
        label_box(s, xb[i], y2, bw, bh, t, sub, line="heat" if i < 2 else "device")
    arrow(s, xb[0] + bw, y2 + bh / 2, xb[1], y2 + bh / 2)
    arrow(s, xb[1] + bw, y2 + bh / 2, xb[3], y2 + bh / 2)
    arrow(s, xb[2] + bw, y2 + bh / 2, xb[3], y2 + bh / 2)
    arrow(s, xb[3] + bw, y2 + bh / 2, xb[4], y2 + bh / 2)
    arrow(s, xs[0] + bw / 2, y1 + bh, xb[0] + bw / 2, y2)
    arrow(s, xs[4] + bw / 2, y1 + bh, xb[2] + bw / 2, y2)
    tc = label_box(s, Inches(11.35), Inches(3.25), Inches(1.75), Inches(1.0), "Time to care", "travel + waiting", fill="soft", line="s4")
    arrow(s, xs[5] + bw / 2, y1 + bh, Inches(11.35) + Inches(0.6), Inches(3.25))
    arrow(s, xb[4] + bw, y2 + bh / 2, Inches(11.35), Inches(3.75) + Inches(0.2))
    text(s, Inches(0.6), Inches(1.75), Inches(3), Inches(0.35), "LINE A · INFRASTRUCTURE", size=11, color="power", bold=True)
    text(s, Inches(0.6), Inches(5.4), Inches(3), Inches(0.35), "LINE B · PEOPLE", size=11, color="heat", bold=True)
    bullets(s, Inches(0.6), Inches(5.85), Inches(12.2), Inches(1.1), [
        ("Not simulated (deferred):", "grid-wide outage spread, rotating outages, river-temperature derating, outdoor workers, economic loss.")], size=13)

    # 4 data
    s = d.slide("Data foundation", "Each input carries a confidence tier: T1 local dataset · T2 authoritative or reproducible · T3 transferred · T4 placeholder.", "The project")
    rows = [["Input", "Source", "Tier"],
            ["Hourly air temperature", temp_txt, "T1"],
            ["Substations, zones, signals, water", "OpenStreetMap, Metro Nashville, NES territory", "T1–T3"],
            ["Customer outages 2015–2025", "EAGLE-I (Oak Ridge National Laboratory)", "T1"],
            ["System load", "EIA-930 TVA hourly demand, EIA-861M sales", "T2"],
            ["Heat-illness ED visits", "Tennessee Department of Health, 2014–2023", "T1"],
            ["Electricity-dependent residents", "HHS emPOWER", "T1"],
            ["Population, poverty, age", "Census ACS by ZIP", "T1"],
            ["Roads and traffic", "FHWA HPMS 2024, TMAS counts", "T1"],
            ["Storm outages on hot days", "EAGLE-I + NOAA thunder records (compound events)", "T2"],
            ["Transformer loading and fragility", "IEEE C57.91 limits, utility reports, failure studies; no NES data", "T3"],
            ["ED baseline and device-user visits", "TN Joint Annual Report 2024, CMS; device visits from blackout studies", "T2–T3"]]
    table(s, Inches(0.6), Inches(1.95), Inches(12.1), rows, col_w=[3.8, 7.3, 1.0], size=13, row_h=0.38, hl_rows=(10, 11))
    text(s, Inches(0.6), Inches(6.62), Inches(12), Inches(0.35), "Shaded rows are the weakest links; they set most of the uncertainty in the results.", size=12, color="muted")

    # 5 headline
    s = d.slide(f"A typical visit takes {t4['50']:.1f} min longer at +4 °C",
                f"Median {t0['50']:.2f} → {t4['50']:.2f} min; the 95th percentile grows faster, {t0['95']:.1f} → {t4['95']:.1f} min.", "Results")
    picture(s, f_ttc, Inches(0.6), Inches(2.05), w=Inches(7.6))
    bullets(s, Inches(8.6), Inches(2.2), Inches(4.2), Inches(4.5), [
        ("Mostly waiting.", "Almost all added time is extra waiting in emergency departments."),
        ("Heat illness drives the middle and the tail.", f"In the worst 1% of +4 °C summers a visit takes {T4['main']['worst1'] if 'main' in T4 else top['total']:.1f} min longer, {top['heat'] / top['total']:.0%} of it from heat-illness patients crowding EDs."),
        ("Tails, not averages.", f"p99 {t4['99']:.1f} min, p99.9 {t4['99.9']:.1f} min at +4 °C (+0 °C: {t0['99']:.1f}, {t0['99.9']:.1f})."),
        ("Water, congestion, rutting:", "about zero.")], size=15)

    # 5b extreme scenarios: one row per heat wave, heat alone / + hot-day storm / + derecho stress test
    if XS:
        R = {r["tag"]: r for r in XS["rows"]}
        f4 = lambda tag, k: (R.get(tag) or {}).get("scenarios", {}).get("+4", {}).get(k)  # noqa: E731
        fm = lambda v: "—" if v is None else f"{v:.1f}"  # noqa: E731
        hw_tags = [r["tag"] for r in XS["rows"] if r["kind"] == "heatwave"]
        wd = max(hw_tags, key=lambda t: f4(t + "_derecho", "median") or 0) if hw_tags else None
        de = XS.get("derecho_evidence") or {}
        s = d.slide(f"Extremes: a derecho on the hottest day takes a visit to {fm(f4(wd + '_derecho', 'median'))} min (median, +4 °C)" if wd and f4(wd + "_derecho", "median") else "Extreme scenarios",
                    "Each heat wave alone, with a typical hot-day thunderstorm on its hottest afternoon, and with a derecho-scale outage (stress test).", "Results")
        rows = [["+4 °C, added min per ED visit", "Heat alone: median", "worst 1%", "+ storm: worst 1%", "worst 0.1%", "+ derecho: median", "p95", "worst 1%"]]
        for tag in hw_tags:
            rows.append([R[tag]["label"].replace("Heat wave ", "").replace(" (reconstructed)", "*"), fm(f4(tag, "median")), fm(f4(tag, "worst1")),
                         fm(f4(tag + "_storm", "worst1")), fm(f4(tag + "_storm", "worst01")), fm(f4(tag + "_derecho", "median")),
                         fm(f4(tag + "_derecho", "p95")), fm(f4(tag + "_derecho", "worst1"))])
        for tag, lab in (("main", "Whole summer 2023, main result"), ("calib_extreme", "Whole summer 2023, extreme tier")):
            rows.append([lab, fm(f4(tag, "median")), fm(f4(tag, "worst1")), "", "", "", "", ""])
        table(s, Inches(0.6), Inches(1.95), Inches(12.1), rows, col_w=[3.3, 1.2, 1.1, 1.3, 1.1, 1.4, 1.2, 1.5], size=12, row_h=0.42,
              hl_rows=(hw_tags.index(wd) + 1,) if wd else ())
        ev = XS.get("storm_evidence") or {}
        ps = ev.get("peak_share_hot_thunder", {})
        text(s, Inches(0.6), Inches(5.55), Inches(12.1), Inches(1.2),
             [f"Storm: thunderstorm outage at 16:00 on the hottest day, size drawn from Davidson hot-day storms (EAGLE-I; median {ps.get('p50', 0):.1%} of customers, max {ps.get('max', 0):.0%}).",
              f"Derecho: size and restoration of the 3 May 2020 Nashville derecho ({de.get('peak_share', 0):.0%} of customers; half restored after {de.get('hours_to_half', '—')} h). A stress test, not a forecast.",
              "* 2012 predates the 2.5 km temperature analysis; reconstructed from airport observations (≈1 °C error). 5,000 runs per heat-wave scenario; intervals on the results site."],
             size=11, color="muted")

    # 6 drivers
    s = d.slide("What drives the added time", "Switch one link off at a time (left) or split each summer's minutes by cause (right).", "Results")
    picture(s, f_drv, Inches(0.5), Inches(2.0), w=Inches(6.3))
    picture(s, f_band, Inches(6.9), Inches(2.0), w=Inches(6.0))
    text(s, Inches(0.6), Inches(6.35), Inches(12.2), Inches(0.6), "Links in one chain share the same effect, so shares do not add up. Same random numbers in every run.", size=12, color="muted")

    # 7 outages
    s = d.slide("Heat alone rarely takes out the grid", f"Summers with a heat outage: {sc['+0']['share_runs_with_any_outage']:.1%} at +0 °C, {sc['+4']['share_runs_with_any_outage']:.1%} at +4 °C; storms, not heat, cause most recorded outages.", "Results")
    picture(s, f_out, Inches(0.6), Inches(2.0), w=Inches(7.8))
    bullets(s, Inches(8.8), Inches(2.2), Inches(4.0), Inches(4.4), [
        ("Evidence-based transformers.", "Loading and fragility from IEEE limits and failure studies; consistent with no heat signal in 2015–2025 outage records."),
        ("Local outages.", "A failed substation blacks out only its own zone, for its restoration time."),
        ("Hospitals rarely close.", f"About {sc['+4']['hospital_power_hours']['mean']:.2f} hospital-hours per summer at +4 °C across {S['network']['hospitals']} hospitals."),
        ("Water never fails.", "Plants have standby generators and storage covers 9–11 hours.")], size=15)

    # 8 validation method
    s = d.slide("Validation: how the model is checked", "Every module is tested against records it was not built from; extreme heat is reported first.", "Validation")
    steps = [("1  Hindcast", f"Run every summer {P['years'][0]}–{P['years'][-1]} with the same {P['runs']:,} parameter draws and observed hourly temperature."),
             ("2  Observed outages", "EAGLE-I county customers out; extra = daily max minus each summer's cool-day background; storm days removed."),
             ("3  Heat classes", f"Cool < 32 °C, warm 32–35, hot 35–{P['extreme_threshold_c']}, extreme ≥ {P['extreme_threshold_c']} °C (top 2%, {ext['days']} days)."),
             ("4  Main test", "Extreme-minus-cool contrast: share of model runs inside the observed 95% interval."),
             ("5  Other modules", "Restoration (EAGLE-I durations), cooling load (TVA hourly), heat illness (leave-one-year-out), traffic demand (TMAS).")]
    for i, (h, t) in enumerate(steps):
        yy = Inches(2.05 + 0.92 * i)
        label_box(s, Inches(0.6), yy, Inches(2.6), Inches(0.78), h, fill="ink", color="paper", size=15)
        text(s, Inches(3.4), yy, Inches(9.3), Inches(0.78), t, size=15, anchor=MSO_ANCHOR.MIDDLE)
    text(s, Inches(0.6), Inches(6.7), Inches(12), Inches(0.3), "Zone-level outages, ED waits, indoor temperatures and hospital backup power cannot be tested yet (no records).", size=12, color="muted")

    # 9 validation results
    s = d.slide("Validation: results under extreme heat",
                ("Recorded outages rise with heat" if X["observed_ci95"][0] > 0 else ("Recorded outages rise slightly on extreme days, not significantly" if X["observed"] > 0 else "Recorded outages show no heat signal"))
                + f"; after calibration {X['share_runs_within_observed_ci']:.0%} of runs agree with them" +
                (f" (was {Xb['share_runs_within_observed_ci']:.0%})." if Xb else "."), "Validation")
    picture(s, f_val, Inches(0.5), Inches(2.0), w=Inches(6.6))
    R, Rb = V.get("V2_restoration", {}), (Vb or {}).get("V2_restoration", {})
    HI = V.get("V4_heat_illness", {})
    lo = {b["temp_f"]: b for b in V["V3_cooling_load"]["bins"]}
    lob = {b["temp_f"]: b for b in (Vb or {}).get("V3_cooling_load", {}).get("bins", [])}
    rise = lambda L, k: f"×{L['98–105'][k] / L['90–95'][k]:.3f}" if "98–105" in L and "90–95" in L else "—"  # noqa: E731
    riseM = lambda L: f"×{L['98–105']['model_low_mid_high'][1] / L['90–95']['model_low_mid_high'][1]:.3f}" if "98–105" in L and "90–95" in L else "—"  # noqa: E731
    gh = (R.get("groups") or {}).get("Tmax ≥ 35 °C", {})
    rows = [["Test (extreme heat)", "Observed", "Before", "After"],
            ["Runs consistent with outage contrast", "—", f"{Xb.get('share_runs_within_observed_ci', 0):.0%}" if Xb else "—", f"{X['share_runs_within_observed_ci']:.0%}"],
            ["Chance of a heat outage, extreme day", "no signal", f"{(Vb or {}).get('V1_power_outages', {}).get('classes', {}).get('extreme', {}).get('model_share_run_days_with_outage', 0):.1%}" if Vb else "—", f"{ext['model_share_run_days_with_outage']:.1%}"],
            ["Restoration time, median", f"{gh.get('duration_h', [0, 0])[1]} h", f"{Rb['model_R_h'][1]} h" if Rb.get("model_R_h") else "—", f"{R['model_R_h'][1]} h"],
            ["Load rise, 90–95 → 98–105 °F", rise(lo, "observed_load_ratio"), riseM(lob), riseM(lo)],
            ["Heat-illness error, hottest years", "—", "—", f"{HI['extreme_years']['mean_signed_pct_error']:+.1f}%" if HI.get("extreme_years") else "—"]]
    table(s, Inches(7.3), Inches(2.1), Inches(5.5), rows, col_w=[2.5, 1.0, 1.0, 1.0], size=12, row_h=0.5)
    text(s, Inches(7.3), Inches(5.3), Inches(5.5), Inches(1.4),
         "The after-column is fitted to the same records (in-sample). An independent test needs NES zone or feeder outage records, or later summers.", size=12, color="muted")

    # 10 calibration
    s = d.slide("Calibration: fitted to local records", "The first validation showed outages under extreme heat that were too frequent and too long. Two fits and evidence-based transformer settings form the main result.", "Validation")
    cards = [("Restoration time", f"Drawn per failure from EAGLE-I large non-storm outages (median {RS['lognormal_fit']['median_h']:.2f} h), replacing one value per run with a 5 h median.", "power"),
             ("Cooling-load saturation", (f"Above about {LS['Ts_f']:.0f} °F cooling load stops rising, as TVA demand does (fitted slope ratio {LS['g']:.2f}, kept at 0–0.3)." if LS['g'] < 0.05 else
                                   f"Above {LS['Ts_f']} °F the cooling-load slope drops to {LS['g']} of its value below, as TVA demand does."), "heat"),
             ("Transformer settings from evidence", f"IEEE limits and failure studies; {HM['share_rejected']:.0%} of hindcast runs over-predict extreme-day outages, so the history-matching filter does not bind. It is used for the extreme tier.", "device")]
    for i, (h, t, col) in enumerate(cards):
        x = Inches(0.6 + 4.15 * i)
        box(s, x, Inches(2.1), Inches(3.9), Inches(0.1), col)
        text(s, x, Inches(2.3), Inches(3.9), Inches(0.5), h, size=19, bold=True)
        text(s, x, Inches(2.85), Inches(3.9), Inches(1.9), t, size=14, color="muted")
    lp = Path(ROOT / "data/standard/results/core-20261120T192400Z-7f3fc1a6c4/summary.json")
    old = read(lp)
    if old:
        o4 = old["scenarios"]["+4"]
        rows = [["+4 °C", "Nov 20 model (airport temperature, uncalibrated)", "Now (gridded temperature, calibrated)"],
                ["Time to care, median (p95; mean)", f"{o4['time_to_care_min']['50']:.2f} ({o4['time_to_care_min']['95']:.0f}; {o4['time_to_care_min']['mean']:.0f}) min",
                 f"{t4['50']:.2f} ({t4['95']:.1f}; {t4['mean']:.1f}) min"],
                ["Summers with a heat outage", f"{o4['share_runs_with_any_outage']:.0%}", f"{sc['+4']['share_runs_with_any_outage']:.0%}"],
                ["Person-hours without power (mean)", f"{o4['pop_hours']['mean'] / 1e6:.2f}M", f"{sc['+4']['pop_hours']['mean'] / 1e3:.0f}k"],
                ["Device-user ED visits per summer", f"{o4['dep_visits']['mean']:.0f}", f"{sc['+4']['dep_visits']['mean']:.1f}"]]
        table(s, Inches(0.6), Inches(4.75), Inches(12.1), rows, col_w=[4.5, 3.8, 3.8], size=13, row_h=0.4)

    # 10b calibration tiers
    if {"main", "extreme"} <= set(T4):
        s = d.slide(f"Worst case the records allow: worst 1% {T4['extreme']['worst1']:.0f} min at +4 °C (main {T4['main']['worst1']:.0f})",
                    f"The median hardly moves ({min(v['median'] for k, v in T4.items() if k != 'none'):.1f}–{max(v['median'] for k, v in T4.items() if k != 'none'):.1f} min); the tails are reported for the main result and two pessimistic tiers.", "Validation")
        rows = [["+4 °C, added min per ED visit", "Median", "p95", "Worst 5%", "Worst 1%", "Worst 0.1%", "Summers with outage", "Person-hours w/o power"]]
        names = {"main": "Main result", "upper": "Storm-stretched restoration", "extreme": "Extreme tier", "none": "Uncalibrated (rejected)"}
        for k in ("main", "upper", "extreme", "none"):
            if k in T4:
                v = T4[k]
                rows.append([names[k], f"{v['median']:.2f}", f"{v['p95']:.1f}", f"{v['worst5']:.1f}", f"{v['worst1']:.1f}", f"{v['worst01']:.1f}" if v.get("worst01") is not None else "—", f"{v['outage_share']:.0%}",
                             f"{v['pop_hours'] / 1e6:.2f}M" if v["pop_hours"] >= 1e6 else f"{v['pop_hours'] / 1e3:.0f}k"])
        table(s, Inches(0.6), Inches(2.1), Inches(12.1), rows, col_w=[3.2, 1.1, 1.1, 1.3, 1.3, 1.3, 1.5, 1.3], size=14, row_h=0.5, hl_rows=(1, 3))
        bullets(s, Inches(0.6), Inches(4.85), Inches(12.1), Inches(2.2), [
            ("Main result:", "evidence-based parameters; restoration and load saturation fitted to EAGLE-I and TVA records."),
            ("Storm-stretched restoration:", "restoration drawn from storm-period outages, when repair crews are stretched."),
            ("Extreme tier:", "pessimistic transformer settings kept only where the 2015–2025 hindcast agrees with recorded outages, plus storm restoration."),
            ("Uncalibrated:", "shown for reference only; validation rejected its parameters, so it is not a bound.")], size=14, gap=4)

    # 11 side studies
    s = d.slide("Side studies: does heat slow the roads?", "Three independent checks, kept outside the main model.", "Side studies")
    rows = [["Question", "Data", "Finding (per hospital trip)"],
            ["Pavement rutting under extreme heat", "FHWA HPMS 2024, AASHTO MEPDG, 311 requests", "< 0.0001 min on the hottest days; ≈ 0.003 min at +4 °C"],
            ["More crashes on hot days?", "Metro Nashville police crashes 2019–2026 (225k)", "+2.9% crashes on days ≥ 95 °F, no rise in injuries; ≤ 0.05 min"],
            ["Observed travel times on hot days", "Austin Bluetooth, Chicago bus GPS (no public Nashville data)", "No measurable change (−0.09%, CI −0.43 to +0.24%)"],
            ["Pavement friction and braking", "Literature + local crash timing", "< 0.00001 min; no local signature"]]
    table(s, Inches(0.6), Inches(2.1), Inches(12.1), rows, col_w=[3.6, 4.3, 4.2], size=13, row_h=0.62)
    text(s, Inches(0.6), Inches(5.5), Inches(12.1), Inches(1.0),
         "Conclusion: extreme heat does not lengthen trips to hospitals through crashes or pavement damage in any measurable way. A Nashville-observed test needs TDOT RDS, NPMRDS or WeGo AVL data (requests drafted).", size=15)

    # 12 progress
    s = d.slide("Progress so far", "From a data prototype to a calibrated, validated model focused on extremes in six weeks.", "Status")
    tl = [("Oct 23", "Data platform", "layers, assets, open data"), ("Oct 27", "Cascade model v0", "power → water → roads"),
          ("Nov 3", "Core model", "evidence-based main chain"), ("Nov 11", "County + line B", "heat illness, ED waiting"),
          ("Nov 17", "Extremes", "worst-summer analysis"), ("Nov 27", "Results pages", "atlas, results site"),
          ("Dec 1", "Validation", "calibration, 2.5 km temperature"), ("Dec 3", "Tails", "evidence, extremes, compound storms")]
    y0 = Inches(3.35)
    ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(1.4), y0, Inches(12.1), y0)
    ln.line.color.rgb, ln.line.width = rgb(C["rule"]), Pt(3)
    for i, (dte, h, t) in enumerate(tl):
        x = Inches(1.4 + 10.7 / (len(tl) - 1) * i)
        box(s, x - Inches(0.11), y0 - Inches(0.11), Inches(0.22), Inches(0.22), "s4" if i == len(tl) - 1 else "ink", shape=MSO_SHAPE.OVAL)
        text(s, x - Inches(0.9), y0 - Inches(0.8), Inches(1.8), Inches(0.4), dte, size=14, bold=True, color="s4" if i == len(tl) - 1 else "ink", align=PP_ALIGN.CENTER)
        text(s, x - Inches(0.85), y0 + Inches(0.25), Inches(1.7), Inches(1.2), [[(h, {"bold": True, "size": 14})], [(t, {"size": 12, "color": "muted"})]], align=PP_ALIGN.CENTER)
    bullets(s, Inches(0.6), Inches(5.0), Inches(12.2), Inches(1.8), [
        ("Deliverables:", f"public results site and relation atlas ({SITE}), validation report, reproducible pipeline with tests."),
        ("Every parameter", "carries a source, locator and confidence tier; all literature DOIs checked.")], size=14)

    # 13 challenges
    s = d.slide("Challenges and blockers", "Most remaining uncertainty is a data-access problem, not a modelling one.", "Status")
    items = [("No utility data.", "NES transformer loading, ratings and zone or feeder outage records are not public; transformer settings are transferred (T3) and validation is county-level only."),
             ("Recorded outages are storm-driven.", f"On {ext['days']} extreme days the heat signal in EAGLE-I is weak and not significant, so heat failures cannot be separated from other outages; calibration is in-sample."),
             ("Emergency-department baseline partly transferred.", "ED volumes and rooms are local (JAR 2024), utilisation level and q come from other studies; a stretched baseline raises the +4 °C p95 to " +
              (f"{V_['results']['+4']['ED stretched (rho0 0.88, D0 1590, Wb 45)']['time_to_care_p95']:.0f} min." if V_ else "much higher values.")),
             ("Device-user behaviour unknown.", "The chance an outage sends a home-device user to the ED is transferred from blackout studies (T3); it sets the compound-event tail."),
             ("Traffic speeds need agency access.", "TDOT RDS, NPMRDS and WeGo AVL require data agreements."),
             ("Temperature.", "Moved from one airport station to a 2.5 km grid; a city-scale atmospheric model is still to come.")]
    bullets(s, Inches(0.6), Inches(2.0), Inches(12.2), Inches(4.9), items, size=15, gap=10)

    # 14 next steps
    s = d.slide("Next steps", "Ordered by how much each step reduces uncertainty.", "Status")
    rows = [["Step", "What it settles", "Needs"],
            ["Send data requests (TDH, NFD EMS, Highland Rim HCC, emPOWER, NES)", "Daily ED load, heat-illness and device visits, offload times", "Advisor review; brief version ready"],
            ["Replace the 2.5 km grid with an urban atmospheric model", "Street-scale heat, future heat waves", "Model output in the hourly grid format"],
            ["Independent validation", "Out-of-sample skill", "NES records or summer 2026"],
            ["Compound heat + storm scenarios at scale", "Worst cases beyond heat alone", "NES outage records with cause codes"],
            ["Climate scenarios beyond uniform warming", "Heat-wave shape and duration", "Downscaled projections"],
            ["Write-up", "Report and paper", "—"]]
    table(s, Inches(0.6), Inches(2.0), Inches(12.1), rows, col_w=[5.3, 3.6, 3.2], size=13, row_h=0.6, hl_rows=(1,))

    # 15 resources
    s = d.slide("Resources", "", "Status")
    bullets(s, Inches(0.6), Inches(1.9), Inches(12.2), Inches(4.8), [
        ("Results site:", SITE + "results.html"),
        ("Relation atlas (every link, equation, source):", SITE + "architecture/relation-atlas-en.html"),
        ("Map viewer:", SITE),
        ("Code and documentation:", "github.com/hibu-11/nashville-heat-twin (docs/CORE_MODEL.md, docs/VALIDATION.md, docs/DATA_CATALOG.md)"),
        ("Reproduce:", "python -m pipeline.run_all (about 4–5 hours with 10,000 core runs); python -m pipeline.validate (about 20 min)")], size=16, gap=14)
    text(s, Inches(0.6), Inches(6.3), Inches(12.2), Inches(0.5), f"Figures from model run {S['run_id']}.", size=11, color="muted")

    path = out_dir / "Heat_Twin_Project_Update.pptx"
    d.p.save(path)
    print(f"wrote {path} ({d.n} slides, run {S['run_id']})")
    return path


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(Path.home() / "Downloads/heat-twin-deck"))
    build(Path(ap.parse_args().out).expanduser())
