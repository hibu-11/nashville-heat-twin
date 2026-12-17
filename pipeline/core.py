"""
【中文】精简主线模型（骨架）的入口。链条与取舍理由见 docs/CORE_MODEL.md 和 twin/core.yaml。
完整模型仍是 `python -m pipeline.cascade`（并保存在 git 分支 full-model / 标签 full-model-v1）。

    python -m pipeline.core [--runs 2000] [--seed 20261027] [--start 2023-06-01] [--end 2023-08-31]
                            [--scenarios 0,2,4] [--temperature grid|bna]

输出 data/standard/results/<run_id>/ 与 site/data/twin/core/（summary.json、timeseries.json、stress_hours.json）。
stress_hours.json 与完整模型格式相同，可直接给 `python -m pipeline.access --stress …` 使用。

Core (skeleton) model entry point. The full model remains `python -m pipeline.cascade`.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys

import numpy as np
import pandas as pd
import yaml
from scipy.stats import spearmanr

from . import access, care, lineb
from .adapters.base import write_json
from .build import ROOT, code_version
from .cascade import load, river_inputs
from .temperature import model_temperatures
from .twin.cascade import Network, c_to_f
from .twin.core import CORE_PARAMS, FRAGILITY_PARAMS, SHORTFALL_PARAMS, cooling, sample_core, simulate_core
from .twin.params import Params
from .twin.river import shed_fraction
from .twin.validate import spearman_ci

# 【中文】与完整模型对比的指标 / outputs compared with the full model
COMPARE = ["thermal", "pop_hours", "hospital_hours", "water_out_hours", "shed_station_hours"]


DECOMP_KEYS = ("heat", "device", "power", "water", "congestion", "rutting")


def decomposition_summary(ed: dict) -> dict:
    """【中文】按就医时间排序分组（全部、中间 50%、最坏 5%、最坏 1%），每组各原因的平均分钟数 / mean minutes by cause."""
    t, dc = ed["time"], ed["decomp"]
    groups = {"all": np.ones(len(t), bool), "middle50": (t >= np.percentile(t, 25)) & (t <= np.percentile(t, 75)),
              "top5": t >= np.percentile(t, 95), "top1": t >= np.percentile(t, 99), "top01": t >= np.percentile(t, 99.9)}
    out = {}
    for g, m in groups.items():
        out[g] = {k: round(float(dc[k][m].mean()), 3) for k in DECOMP_KEYS} | {
            "total": round(float(t[m].mean()), 3), "runs": int(m.sum()),
            "travel": round(float(dc["travel"][m].mean() + dc["congestion"][m].mean() + dc["rutting"][m].mean()), 3),
            "wait": round(float(dc["wait"][m].mean()), 3),
            "share_visits_at_cap": round(float(ed["share_visits_at_cap"][m].mean()), 3),
            "hospitals_at_cap": round(float(ed["hospitals_at_cap"][m].mean()), 2)}
    return out


def adequacy_shed(river, Ta, th, dT):
    """【中文】K4：只含负荷侧的系统缺口。TVA 逐小时负荷按 C-P1 斜率随情景增温放大，
    与可用容量 a·C_sys + P_imp 比较；不含河温降额（完整模型 M-18 的供给侧）。
    K4: demand-side shortfall only (no river derating). Returns (N, H) shed share or None."""
    if river is None:
        return None
    h = river["hourly"]
    TF = c_to_f(Ta)[None, :]
    beta, T0, Ts, g = (th[k][:, None] for k in ("C-P1", "C-P1.T0", "C-P1.Ts", "C-P1.g"))
    scale = (1 + cooling(TF + dT * 9 / 5, beta, T0, Ts, g)) / (1 + cooling(TF, beta, T0, Ts, g))
    load_mw = np.nan_to_num(h["load_mw"].to_numpy(float), nan=0.0)[None, :] * scale
    H = len(Ta)
    _, shed = shed_fraction(np.zeros(H), np.full(H, 1e9), load_mw, 0.0, river["model"]["system_capacity_mw"], th)
    return shed


# 【中文】研究区内某类设施全部不可达时，对受影响人口计的就医时间增量（假设；研究区外的设施不在路网里）
# Added minutes counted for cells that lose every facility of a type inside the area (assumption: facilities outside
# the area are not on the network).
LOST_PENALTY_MIN = 30.0


def access_runs(ctx, net, sim, th, hours, tz, off=frozenset()):
    """【中文】K8：每次运行在其降级路段最多的小时，按该次运行实际熄灭的信号灯（通行能力 × φ_dark）和实际关闭的
    医院，计算各人口格到最近可用医院的时间，与同一小时的正常情况相减。从未降级的运行变化为 0。
    K8: per run, at its hour with the most degraded segments, travel time with that run's dark signals and
    facility outages minus the normal time at the same hour. Runs that never degrade contribute zero.
    off: "R14" (or R15 / R16) ignores dark-signal capacity loss; "R17" ignores facility closures.
    care_time_loss = population-mean added minutes to the nearest hospital, with cells that lose every hospital
    counted at LOST_PENALTY_MIN (older line A metric, kept for comparison)."""
    no_phi = bool(off & {"R14", "R15", "R16"})
    edges, pop = ctx["edges"], ctx["pop"]
    ridx = {r: i for i, r in enumerate(net.roads)}
    e_road = np.array([ridx.get(r, -1) for r in edges["road_id"]])
    ctl = e_road >= 0
    w = sim["worst"]
    N = len(w["hour"])
    keys = list(ctx["dest"])
    m = {k: {"delta": np.zeros(N), "affected_pop": np.zeros(N), "cell_max": np.zeros(N), "over_thr": np.zeros(N),
             "lost": np.zeros(N, bool), "pen": np.zeros(N), "cong": np.zeros(N)} for k in keys}
    local = hours.tz_convert(tz).hour
    base = {}
    for r in np.where(w["hour"] >= 0)[0]:
        lh = int(local[w["hour"][r]])
        if lh not in base:
            base[lh] = access.evaluate(ctx, lh, summary=False)[1]
        phi = np.ones(len(edges))
        if not no_phi:
            phi[ctl] = np.where(w["roads"][r, e_road[ctl]], th["C-T5"][r], 1.0)
        down = {} if "R17" in off else {i: 1.0 for i, d in zip(net.hosp, w["hosp"][r]) if d}
        _, t = access.evaluate(ctx, lh, phi, down, summary=False)
        # 【中文】只有信号灯熄灭（不含设施关闭）的路程，用于就医时间中的拥堵部分 / congestion only, no closures
        _, tc = access.evaluate(ctx, lh, phi, None, summary=False) if (down and not no_phi) else (None, t if not down else base[lh])
        for k in keys:
            c0, c1 = base[lh][k], tc[k]
            okc = np.isfinite(c0) & np.isfinite(c1)
            m[k]["cong"][r] = float((np.where(okc, c1 - c0, 0.0) * pop).sum() / pop.sum())
            t0, t1 = base[lh][k], t[k]
            ok = np.isfinite(t0)
            dt_ = np.where(ok & np.isfinite(t1), t1 - t0, np.nan)
            m[k]["lost"][r] = bool((ok & ~np.isfinite(t1)).any())
            d = np.nan_to_num(dt_, nan=0.0)
            m[k]["delta"][r] = float((d * pop).sum() / pop.sum())
            dp = np.where(ok & ~np.isfinite(t1), LOST_PENALTY_MIN, d)
            m[k]["pen"][r] = float((dp * pop).sum() / pop.sum())
            m[k]["affected_pop"][r] = float(pop[d > 1.0].sum())
            m[k]["cell_max"][r] = float(d.max())
            thr = ctx["dest"][k]["thr"]
            m[k]["over_thr"][r] = float(pop[(t1 > thr) & ~(t0 > thr)].sum())
    q = lambda a: {p_: round(float(np.percentile(a, p_)), 3) for p_ in (50, 95, 99)} | {"mean": round(float(np.mean(a)), 3), "max": round(float(np.max(a)), 3)}  # noqa: E731
    care = sum(m[k]["pen"] for k in keys)
    out = {"runs_with_degraded_segments": round(float((w["hour"] >= 0).mean()), 4),
           "care_time_loss_min": q(care), "lost_penalty_min": LOST_PENALTY_MIN, "_care_runs": care,
           "_congestion_hospital": m["hospital"]["cong"] if "hospital" in m else np.zeros(N),
           "hospital_congestion_min": q(m["hospital"]["cong"]) if "hospital" in m else None}
    for k in keys:
        x = m[k]
        out[k] = {"threshold_min": ctx["dest"][k]["thr"], "delta_pop_mean_min": q(x["delta"]),
                  "affected_pop_over_1min": q(x["affected_pop"]), "largest_cell_increase_min": q(x["cell_max"]),
                  "pop_newly_over_threshold": q(x["over_thr"]), "runs_with_none_available": round(float(x["lost"].mean()), 4)}
    return out


def lineb_inputs(assets, net, hours, tz):
    """【中文】B 线输入：各分区呼吸机等设备用户人数（emPOWER）、每小时所属的日序号 / line B inputs."""
    return {"zone_dep": lineb.zone_dependents(assets, net, ROOT / "raw/health/empower_zip_davidson.json",
                                              ROOT / "raw/health/zcta_health.gpkg"),
            "day": pd.factorize(hours.tz_convert(tz).date)[0]}


def compound_storm(net, Ta_zone, hours, tz, N, rng, kind: str = "hot") -> dict:
    """【中文】复合事件：热浪中最热的一天（全县平均日最高气温最高）当地 16:00 来一场雷暴。每次运行从 Davidson 高温雷暴日的
    峰值停电比例（EAGLE-I，twin/evidence/hot_storm_outages.json）抽一个比例 f，每座供电站以概率 f 停电，
    停电时长按风暴期用户恢复时长（中位 3.0 h，σ 1.13；EAGLE-I 风暴事件）抽样。

    Compound event: a thunderstorm at 16:00 local on the hottest day; each run draws the share of customers out from
    hot-day storm peaks in Davidson EAGLE-I, each serving station goes out with that probability, and stays out for a
    storm-period restoration time (median 3.0 h, sigma 1.13)."""
    loc = hours.tz_convert(tz)
    daymax = pd.Series(np.asarray(Ta_zone).mean(1), index=loc).groupby(loc.date).max()
    hot_day = daymax.idxmax()
    start = int(np.flatnonzero((loc.date == hot_day) & (loc.hour == 16))[0])
    S = len(net.sid)
    if kind == "derecho2020":
        # 【中文】压力测试（2026-12-04）：2020 年 5 月 3 日强风暴的规模（Davidson 用户的 34.5%）与恢复曲线（EAGLE-I）。
        # 每座供电站以该比例停电，停电时长从实测恢复曲线（每户停电时长的经验生存函数）抽样，中位约 43 h。
        # stress test: the 3 May 2020 derecho's share of customers out and its restoration curve from EAGLE-I
        ev = json.loads((ROOT / "twin/evidence/derecho_2020.json").read_text(encoding="utf-8"))
        surv = np.asarray(ev["survival_hourly"], float)
        f = np.full(N, ev["peak_share"])
        u = rng.random((N, S)) * surv[0]          # 【中文】逆变换：S(t) ≥ u 的最后一小时 / inverse of the survival curve
        dur = np.maximum(1, (surv[None, None, :] > u[..., None]).sum(-1)).astype(int)
        label = f"derecho-scale outage ({ev['peak_share']:.1%} of customers, median restoration {ev['hours_to_half']} h)"
    else:
        ev = json.loads((ROOT / "twin/evidence/hot_storm_outages.json").read_text(encoding="utf-8"))
        pool = np.asarray(ev["samples_peak_share_hot_thunder"], float)
        f = rng.choice(pool, N)
        dur = np.maximum(1, np.round(3.0 * np.exp(1.13 * rng.standard_normal((N, S))))).astype(int)
        label = f"customer share drawn from {len(pool)} hot-day storm peaks (median {np.median(pool):.2%}, max {pool.max():.1%})"
    hit = (rng.random((N, S)) < f[:, None]) & net.subs["serving"].to_numpy()[None, :]
    print(f"[core] compound storm on {hot_day} 16:00: {label}; {hit.sum(1).mean():.1f} stations out per run on average, "
          f"mean duration {dur[hit].mean() if hit.any() else 0:.1f} h")
    return {"start": start, "hit": hit, "dur": dur, "day": str(hot_day), "share": f, "kind": kind}


def time_to_care(cp, sim, th, acc, off=frozenset(), decompose=False, dT=0.0):
    """【中文】就医时间（每次急诊就诊的路程 + 等待增量）；decompose=True 时附上 Shapley 分解。见 pipeline.care。
    K11 车辙（M-49）：情景升温 dT 使车辙加深 → 路面变粗糙 → 车速下降，增量可加，与拥堵一样单独列出（敲除 R27）。
    Time to care per ED visit (travel + waiting), optionally with its Shapley decomposition; see pipeline.care.
    K11 rutting (M-49) adds a separate, additive delay from scenario warming (knockout R27)."""
    off = frozenset(off) | {"R27"}        # v2: rutting (K11) is not in the core
    cong = None if (off & {"R14", "R15", "R16"}) else acc.pop("_congestion_hospital")
    acc.pop("_congestion_hospital", None)
    acc.pop("_care_runs", None)
    ed = care.ed_time(cp, sim["care"], th, congestion=cong, off=off)
    n = len(ed["time"])
    rut = np.zeros(n) if "R27" in off else cp.get("rut_unit", 0.0) * dT * th["C-T8"] * th["C-T11"] * th["C-T12"]
    ed["rutting"] = rut
    ed["time"] = ed["time"] + rut
    if decompose:
        ed["decomp"] = care.decompose(cp, sim["care"], th, congestion=cong)
        ed["decomp"]["rutting"] = rut
    return ed


def main(argv=None):
    ap = argparse.ArgumentParser(description="Run the core (skeleton) heat-cascade model")
    ap.add_argument("--runs", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=20261027)
    ap.add_argument("--start", default="2023-06-01")
    ap.add_argument("--end", default="2023-08-31")
    ap.add_argument("--scenarios", default="0,2,4", help="uniform air-temperature offsets in °C; 0 must be included")
    ap.add_argument("--temperature", choices=["grid", "bna"], default="grid",
                    help="air-temperature driver: gridded field (default, pipeline.temperature) or the former BNA series + traverse offsets")
    ap.add_argument("--outage-source", default="eaglei_davidson")
    ap.add_argument("--calibration", choices=["main", "lower", "upper", "extreme", "none"], default="main",
                    help="calibration tier: main (default; fitted restoration + load saturation, no fragility filter), "
                         "lower (adds the history-matching fragility filter C-P3.T50min), "
                         "upper (main + restoration drawn from storm-period outages), extreme (pessimistic transformer "
                         "priors filtered by history matching + storm restoration), none (original parameters, rejected)")
    ap.add_argument("--compound", action="store_true",
                    help="compound event: a thunderstorm outage on the hottest day (16:00 local), customer share drawn from "
                         "hot-day storm outages in Davidson EAGLE-I (twin/evidence/hot_storm_outages.json), storm-period restoration")
    ap.add_argument("--storm", choices=["hot", "derecho2020"], default="hot",
                    help="compound storm kind: hot = hot-day thunderstorm peaks (default); derecho2020 = stress test with the "
                         "3 May 2020 derecho's size and restoration curve (twin/evidence/derecho_2020.json)")
    ap.add_argument("--tag", default="", help="write to site/data/twin/core/<tag>/ (e.g. a heat-wave run) instead of the main core output")
    ap.add_argument("--power", choices=["load", "fragility"], default="load",
                    help="K2–K3 power model: base + cooling load → IEEE hot spot (default) or the two-parameter air-temperature "
                         "fragility (M-48, CORE_MODEL §4.7)")
    ap.add_argument("--shortfall", action="store_true", help="add the TVA system shortfall (deferred D12)")
    ap.add_argument("--supply-dependency", action="store_true", help="propagate outages down the supply topology (deferred D13)")
    args = ap.parse_args(argv)
    scen = [float(x) for x in args.scenarios.split(",")]
    if 0.0 not in scen:
        sys.exit("--scenarios must include 0")

    cfg = yaml.safe_load((ROOT / "datasets.yaml").read_text(encoding="utf-8"))
    proj = cfg["project"]
    tz = proj.get("timezone", "UTC")
    std = ROOT / proj.get("standard_dir", "data/standard")
    site_root = ROOT / proj.get("site_data_dir", "site/data") / "twin"
    site = site_root / "core" / args.tag if args.tag else site_root / "core"
    site.mkdir(parents=True, exist_ok=True)
    dep_cfg = next(d for d in cfg["datasets"] if d["kind"] == "dependency_rules")
    core_spec = yaml.safe_load((ROOT / "twin" / "core.yaml").read_text(encoding="utf-8"))

    assets, deps, couplings = load(std, "assets"), load(std, "dependencies"), load(std, "couplings")
    if args.calibration != "main":
        # 【中文】三档报告：下界、上界（及对照）只写到 --tag 子目录 / lower and upper tiers go to a --tag folder
        if not args.tag:
            sys.exit("--calibration other than 'main' needs --tag")
        from .validate import variant
        couplings = variant(couplings, args.calibration == "none", args.calibration == "none", args.calibration == "upper",
                            extreme=args.calibration == "extreme")
    if args.compound and not args.tag:
        sys.exit("--compound needs --tag")
    drivers, events = load(std, "drivers"), load(std, "events")
    build = json.loads((ROOT / proj.get("site_data_dir", "site/data") / "build.json").read_text(encoding="utf-8"))
    PARAMS = CORE_PARAMS + (FRAGILITY_PARAMS if args.power == "fragility" else []) + (SHORTFALL_PARAMS if args.shortfall else [])
    missing = [k for k in PARAMS if k not in set(couplings["coupling_id"])]
    if missing:
        sys.exit(f"couplings table lacks {missing}; run `python -m pipeline.build` after editing twin/couplings.csv")

    hours = pd.date_range(pd.Timestamp(args.start, tz=tz), pd.Timestamp(args.end, tz=tz) + pd.Timedelta(hours=23),
                          freq="h").tz_convert("UTC")
    wide = drivers.pivot_table(index="timestamp", columns="variable", values="value").reindex(hours)
    Ta = wide["air_temp_c"].interpolate(limit_direction="both").to_numpy()
    storm = pd.Series(wide["thunder"].fillna(0).to_numpy()).rolling(7, center=True, min_periods=1).max().to_numpy() > 0
    local_h = hours.tz_convert(tz).hour
    day_mask = np.asarray((local_h >= 8) & (local_h < 20))

    params = Params(couplings)
    net = Network(assets, deps, dep_cfg)
    Ta, Ta_sub, Ta_zone, air_info = model_temperatures(cfg, assets, net, Ta, hours, tz, args.temperature)
    river = river_inputs(cfg, hours)
    print(f"[core] {len(net.sid)} substations, {len(net.zone_id)} zones, {int(net.U.sum())} supply edges, {len(hours)} hours")

    actx = access.prepare(cfg, std, assets, deps, drivers, params, verbose=False)
    actx["dest"] = {"hospital": actx["dest"]["hospital"]}  # 【中文】医疗设施只含医院（2026-11-17）/ hospitals only
    print(f"[core] access network: {actx['net']['stats']['edges']} edges, {len(actx['cells'])} population cells")
    LB = lineb_inputs(assets, net, hours, tz)
    CP = care.prepare(actx, net, assets)
    print(f"[core] line B: {LB['zone_dep'].sum():,.0f} ventilator and other device users; rutting: "
          f"{actx['net']['stats'].get('rutting_length_share', 0):.1%} of road length has a measured rut depth, "
          f"{CP['rut_unit']:.4f} min per ED visit per mph-per-inch slowdown")
    sims, th0 = {}, None
    for dT in scen:
        rng = np.random.default_rng(args.seed)          # 【中文】公共随机数 / common random numbers
        th = sample_core(params, args.runs, rng, history_match=args.calibration in ("lower", "extreme"))
        th0 = th if dT == 0 else th0
        print(f"[core] {dT:+.0f} °C: {args.runs} runs …")
        # 【中文】系统缺口（原 K4）2026-11-20 起暂缓（D12），只在 --shortfall 时计算 / K4 shortfall only with --shortfall
        shed = adequacy_shed(river, Ta, th, dT) if args.shortfall else None
        storm_ev = compound_storm(net, Ta_zone if Ta_zone is not None else np.repeat(Ta[:, None], len(net.zone_id), 1),
                                  hours, tz, args.runs, np.random.default_rng(args.seed + 7), args.storm) if args.compound else None
        sims[dT] = simulate_core(net, Ta + dT, th, rng, day_mask,
                                 Ta_sub=None if Ta_sub is None else Ta_sub + dT,
                                 Ta_zone=None if Ta_zone is None else Ta_zone + dT, shed=shed, lineb=LB, power=args.power,
                                 supply_dependency=args.supply_dependency, storm=storm_ev)
        sims[dT]["runs_with_shed"] = None if shed is None else round(float((shed.max(1) > 0).mean()), 4)
        sims[dT]["access"] = access_runs(actx, net, sims[dT], th, hours, tz)
        # 【中文】就医时间：每次急诊就诊的路程（含改道与拥堵）+ 分医院的等待增量 / per ED visit travel + waiting
        sims[dT]["ed"] = time_to_care(CP, sims[dT], th, sims[dT]["access"], decompose=True, dT=dT)
        sims[dT]["th"] = th
    mc = sims[0.0]
    tot = mc["totals"]

    # ------------------------------------------------------------------ validation (same tests as the full model)
    eagle = events[events["source_id"] == args.outage_source].set_index("start_time")["severity"]
    obs = eagle.reindex(hours).fillna(0).to_numpy()
    day = np.asarray(hours.tz_convert(tz).date)
    model = mc["pop_out"].mean(0)
    val = {"power_all_hours": spearman_ci(model, obs, day),
           "power_non_storm_hours": spearman_ci(model[~storm], obs[~storm], day[~storm])}

    # ------------------------------------------------------------------ sensitivity
    sens = []
    for k in PARAMS:
        v = th0[k]
        if np.ptp(v) == 0:
            continue
        row = {"param": k, "name": params.table.at[k, "param_name"], "basis": params.table.at[k, "basis"]}
        for name in ("pop_hours", "indoor_outage_pop_hours", "thermal"):
            y = tot[name]
            row[name] = round(float(spearmanr(v, y).statistic), 3) if np.std(y) > 0 else None
        sens.append(row)
    sens.sort(key=lambda r: -abs(r["pop_hours"] or 0))

    # ------------------------------------------------------------------ comparison with the latest full-model run
    full = None
    fp = site_root / "results" / "summary.json"
    if fp.exists():
        fs = json.loads(fp.read_text(encoding="utf-8"))
        full = {"run_id": fs["run_id"], "scenarios": {
            s: {k: v[k]["mean"] for k in COMPARE if k in v} | {"overload": v["overload"]["mean"]}
            for s, v in fs["scenarios"].items()}}

    # 【中文】尾部（2026-12-03）：加 p99、p99.9 与最大值 / tail percentiles added
    q = lambda a: {p: round(float(np.percentile(a, p)), 2) for p in (5, 50, 95, 99, 99.9)} | {  # noqa: E731
        "mean": round(float(np.mean(a)), 2), "max": round(float(np.max(a)), 2)}
    stamp = dt.datetime.now(dt.timezone.utc)
    phash = hashlib.sha256(couplings.to_csv(index=False).encode()).hexdigest()[:10]
    run_id = f"core-{stamp:%Y%m%dT%H%M%SZ}-{phash}" + (f"-{args.tag}" if args.tag else "")
    run = {"run_id": run_id, "model": "core skeleton (docs/CORE_MODEL.md)", "created": stamp.isoformat(timespec="seconds"),
           "code_version": code_version(), "inputs_build_run_id": build.get("run_id"), "couplings_sha256": phash,
           "seed": args.seed, "runs": args.runs, "calibration": args.calibration, "period": [args.start, args.end], "timezone": tz,
           "scenarios_delta_c": scen, "power_model": args.power,
           "shortfall": args.shortfall, "compound": args.compound, "storm": args.storm if args.compound else None, "supply_dependency": args.supply_dependency, "rut_unit_min": round(CP["rut_unit"], 5), "temperature": air_info, "outage_source": args.outage_source, "hours": len(hours),
           "links": [k["id"] for k in core_spec["links"]], "deferred": [d["id"] for d in core_spec["deferred"]],
           "network": {"substations": len(net.sid), "zones": len(net.zone_id), "supply_edges": int(net.U.sum()),
                       "hospitals": len(net.hosp),
                       "water_plants": len(net.plants), "signals": len(net.signals)}}
    scen_summary = {}
    for dT, r in sims.items():
        t = r["totals"]
        scen_summary[f"{dT:+.0f}"] = {k: q(v) for k, v in t.items()} | {
            "share_runs_with_any_failure": round(float((t["thermal"] > 0).mean()), 3),
            "share_runs_with_any_outage": round(float((t["pop_hours"] > 0).mean()), 3),
            "runs_with_shed": r["runs_with_shed"],
            "indoor_ac_max_c": None if np.all(np.isnan(r["hourly"]["indoor_ac_max_c"])) else
            round(float(np.nanmax(r["hourly"]["indoor_ac_max_c"])), 1),
            "max_air_temp_c": round(float(np.max(Ta) + dT), 1), "access": r["access"],
            "time_to_care_min": q(r["ed"]["time"]), "ed_travel_increase_min": q(r["ed"]["travel"]),
            "ed_congestion_min": q(r["ed"].get("congestion", np.zeros(1))), "ed_rutting_min": q(r["ed"]["rutting"]),
            "wait_increase_min": q(r["ed"]["wait"]),
            "share_visits_at_cap": q(r["ed"]["share_visits_at_cap"]), "decomposition": decomposition_summary(r["ed"])}
    summary = run | {"population_in_zones": int(net.zone_pop.sum()), "elderly_in_zones": int(net.zone_eld.sum()),
                     "poverty_in_zones": int(net.zone_pov.sum()), "scenarios": scen_summary,
                     "validation": val, "sensitivity": sens, "full_model": full}
    res_dir = std / "results" / run_id
    res_dir.mkdir(parents=True, exist_ok=True)
    write_json(res_dir / "run.json", run | {"parameter_draws": {k: th0[k].tolist() for k in PARAMS}})
    write_json(res_dir / "summary.json", summary)
    write_json(site / "summary.json", summary)
    write_json(site / "timeseries.json", {
        "run_id": run_id, "start": hours[0].strftime("%Y-%m-%dT%H:%MZ"), "n": len(hours), "timezone": tz,
        "air_temp_c": np.round(Ta, 2).tolist(), "observed_customers_out": obs.astype(int).tolist(),
        "scenarios": {f"{dT:+.0f}": {"pop_out_mean": np.round(r["pop_out"].mean(0), 1).tolist(),
                                    "indoor_outage_pop_mean": np.round(r["hourly"]["indoor_out_pop"][:, 0], 1).tolist(),
                                    "subs_down_mean": np.round(r["hourly"]["n_down"][:, 0], 3).tolist(),
                                    # v2: extra ED visits per day (heat illness + device users, with carryover), mean and p95 over runs
                                    "extra_ed_day_mean": np.round(r["extra_day"].mean(0), 2).tolist() if r.get("extra_day") is not None else None,
                                    "extra_ed_day_p95": np.round(np.percentile(r["extra_day"], 95, axis=0), 2).tolist() if r.get("extra_day") is not None else None}
                      for dT, r in sims.items()}})
    stress = {"run_id": run_id, "roads": net.roads, "hospitals": net.hosp, "scenarios": {}}
    for dT, r in sims.items():
        hh = r["hourly"]
        k = int(np.argmax(hh["roads_degraded"][:, 0]))
        stress["scenarios"][f"{dT:+.0f}"] = {
            "hour_utc": hours[k].isoformat(), "hour_local": hours[k].tz_convert(tz).isoformat(),
            "roads_degraded_mean": round(float(hh["roads_degraded"][k, 0]), 2),
            "p_road_degraded": np.round(hh["roads_p"][k], 4).tolist(),
            "p_hospital_down": np.round(hh["hosp"][k], 4).tolist()}
    write_json(res_dir / "stress_hours.json", stress)
    write_json(site / "stress_hours.json", stress)
    # 【中文】逐次运行的明细，供 pipeline.extremes 做极端情况分析与通径分析 / per-run detail for pipeline.extremes
    for dT, r in sims.items():
        np.savez_compressed(res_dir / f"runs_{dT:+.0f}.npz", **{f"th:{k}": r["th"][k] for k in PARAMS},
                            **{f"tot:{k}": v for k, v in r["totals"].items()},
                            **{f"ed:{k}": v for k, v in r["ed"].items() if k != "decomp"},
                            **{f"dec:{k}": v for k, v in r["ed"]["decomp"].items()},
                            **{f"care:{k}": v for k, v in r["care"].items()})

    for s, v in scen_summary.items():
        print(f"[core] {s} °C: any outage {v['share_runs_with_any_outage']:.1%}, person-hours without power "
              f"{v['pop_hours']['mean']:,.0f}, indoor heat person-hours from outages {v['indoor_outage_pop_hours']['mean']:,.0f} "
              f"(65+ {v['indoor_outage_elderly_hours']['mean']:,.0f}), shed runs {v['runs_with_shed']}")
        a_ = v["access"]
        print(f"        hospitals closed {v['hospital_hours']['mean']:.2f} h (power {v['hospital_power_hours']['mean']:.2f}, "
              f"water {v['hospital_water_hours']['mean']:.2f}); access at each run's worst hour: hospital Δ mean "
              f"{a_['hospital']['delta_pop_mean_min']['mean']} min (p99 {a_['hospital']['delta_pop_mean_min'][99]})")
        print(f"        line B: excess heat-illness visits {v['heat_visits_excess']['mean']:.1f}, device-user visits "
              f"{v['dep_visits']['mean']:.2f}, peak-day extra visits {v['peak_day_extra_visits']['mean']:.2f}; per ED visit: "
              f"travel +{v['ed_travel_increase_min']['mean']:.3f}, wait +{v['wait_increase_min']['mean']:.2f}, time to care "
              f"{v['time_to_care_min'][50]:.2f} (p95 {v['time_to_care_min'][95]:.2f}; mean {v['time_to_care_min']['mean']:.2f}) min")
        top = v["decomposition"]["top5"]
        print("        worst 5% of runs, minutes by cause: " + ", ".join(f"{k} {top[k]:.1f}" for k in DECOMP_KEYS))
    print(f"[core] {run_id}: ρ(model, EAGLE-I) {val['power_all_hours']['rho']}, top sensitivity "
          f"{[(r['param'], r['pop_hours']) for r in sens[:3]]}")


if __name__ == "__main__":
    main()
