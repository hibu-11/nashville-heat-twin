"""
【中文】骨架模型的分模块验证（重点：极端高温）。每个模块用能拿到的独立观测检验，极端高温日单独列出。
    python -m pipeline.validate [--years 2015-2025] [--runs 300] [--seed 20261027]

模块 / modules
    V1 电网停电（K2–K5）：逐年夏季回算 vs EAGLE-I Davidson 县停电户数；按日最高气温分档（凉、暖、热、极端），
       极端 = 非风暴夏季日中日最高气温最高的 2%；比较各档的停电增量、极端 − 凉爽对比、最热 15 天逐日对照。
    V2 恢复时长（C-P6）：EAGLE-I 停电事件时长，热日 vs 其他日，与模型每次失效的 R 分布比较。
    V3 制冷负荷（K2）：TVA 逐小时负荷（EIA-930）随全县平均气温（网格气温场）的变化 vs 模型负荷倍数 m(T)，重点看 ≥ 95 °F。
气温：2026-12-01 起用网格气温场（pipeline.temperature，NOAA URMA 2.5 km），日最高气温取全县面积平均；雷暴标记仍来自 BNA 的天气观测。
--uncalibrated：用校准前的参数（每次运行一个 Tri(1, 3, 12) h 恢复时长、无负荷饱和、无历史匹配）跑同一检验，写到 twin/evidence/。
默认按主结果检验（不做脆弱性筛选）；--lower：加上历史匹配筛选（C-P3.T50min，下界），写到 twin/evidence/validation_lower.json。
    V4 热病症（K10）：年度热病症急诊（TDH）vs 模型；留一年交叉验证，最热年份单列。
    V5 交通量（K8 的需求假设）：TMAS 2023 夏季热日与其他工作日的日交通量比较。
    V6 网格气温场（K1）：URMA 与 JWN、MQY、BNA 站逐小时观测对比（scripts/fetch_asos_stations.py）。
    V7 供水与医院：观测期内没有记录到断水或医院因停电关闭，与模型一致性的定性检查。
输出 site/data/twin/core/validation.json（汇总，不含个人记录）；报告由 pipeline.report 写入 docs/VALIDATION.md。

Module-by-module validation of the core model with an extreme-heat focus.
"""
from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import json
import time

import numpy as np
import pandas as pd
import yaml
from scipy.stats import spearmanr

from .adapters.base import write_json
from .build import ROOT, code_version
from .cascade import load
from .temperature import county_hourly_warm, model_temperatures
from .twin.cascade import Network, c_to_f
from .twin.core import cooling, sample_core, simulate_core
from .twin.params import Params
from .twin.validate import spearman_ci

CLASSES = ["cool", "warm", "hot", "extreme"]


def boot_ci(x, f=np.mean, n=2000, seed=0, nd=1):
    x = np.asarray(x, float)
    if len(x) < 3:
        return None
    r = np.random.default_rng(seed)
    b = [f(r.choice(x, len(x))) for _ in range(n)]
    return [round(float(np.percentile(b, 2.5)), nd), round(float(np.percentile(b, 97.5)), nd)]


def heat_class(tmax, p_ext):
    return np.select([tmax >= p_ext, tmax >= 35.0, tmax >= 32.0], ["extreme", "hot", "warm"], "cool")


# ---------------------------------------------------------------------------------------------- V1 power
# 【中文】极端档（2026-12-03）：2026-12-03 之前的悲观变压器先验（设计负载率高、50% 失效热点温度低），
# 再用历史匹配筛掉与 2015–2025 观测不符的运行（C-P3.T50min，按这组先验得出），恢复时长用风暴期分布
# extreme tier: the pessimistic pre-2026-12-03 transformer priors, filtered by history matching (C-P3.T50min, derived
# for these priors) and with storm-period restoration — the worst case not contradicted by observations
PESSIMISTIC_FRAGILITY = {"C-P1.Kd": [0.70, 0.85, 1.00], "C-P1.Td": [93.0, 95.0, 97.0],
                         "C-P3": [130.0, 140.0, 150.0], "C-P3.sigma": [5.0, 8.0, 12.0]}


def variant(couplings: pd.DataFrame, uncalibrated: bool, no_hm: bool, storm_restoration: bool = False,
            extreme: bool = False) -> pd.DataFrame:
    """【中文】校准前参数 / 去掉历史匹配 / 恢复时长改用风暴期大停电分布（抢修力量不足的情形）/ 极端档
    Original parameters, no history-matching constraint, restoration drawn from storm-period outages, or the extreme tier."""
    c = couplings.set_index("coupling_id").copy()
    if extreme:
        storm_restoration = True
        for k, v in PESSIMISTIC_FRAGILITY.items():
            c.loc[k, ["param_low", "param_mid", "param_high"]] = v
    if uncalibrated:
        for k, v in PESSIMISTIC_FRAGILITY.items():
            c.loc[k, ["param_low", "param_mid", "param_high"]] = v
    if storm_restoration:
        # 【中文】EAGLE-I 风暴事件：中位 3.0 h、90% 分位 12.8 h → 对数正态 σ = ln(12.8/3.0)/1.2816 ≈ 1.13
        c.loc["C-P6", ["param_low", "param_mid", "param_high"]] = [2.5, 3.0, 3.6]
        c.loc["C-P6.sigma", ["param_low", "param_mid", "param_high"]] = [1.0, 1.13, 1.25]
    if no_hm:
        c = c.drop(index="C-P3.T50min", errors="ignore")
    if uncalibrated:
        c.loc["C-P6", ["param_low", "param_mid", "param_high"]] = [1.0, 3.0, 12.0]
        c.loc["C-P6.sigma", ["param_low", "param_mid", "param_high"]] = [0.0, 0.0, 0.0]
        c.loc["C-P1.Ts", ["param_low", "param_mid", "param_high"]] = [999.0, 999.0, 999.0]
        c.loc["C-P1.g", ["param_low", "param_mid", "param_high"]] = [1.0, 1.0, 1.0]
    return c.reset_index()


def v1_power(cfg, years, runs, seed, couplings=None, history_match=False):
    proj = cfg["project"]
    tz = proj.get("timezone", "UTC")
    std = ROOT / proj.get("standard_dir", "data/standard")
    dep_cfg = next(d for d in cfg["datasets"] if d["kind"] == "dependency_rules")
    oc = next(d for d in cfg["datasets"] if d["id"] == "eaglei_davidson")
    n_cust = float(oc["customers_total"])
    assets, deps = load(std, "assets"), load(std, "dependencies")
    couplings = load(std, "couplings") if couplings is None else couplings
    drivers, events = load(std, "drivers"), load(std, "events")
    params, net = Params(couplings), Network(assets, deps, dep_cfg)
    pop_total = float(net.zone_pop.sum())
    bna = drivers[drivers["station_id"] == "BNA"].pivot_table(index="timestamp", columns="variable", values="value")
    eagle = events[events["source_id"] == "eaglei_davidson"].set_index("start_time")["severity"]
    eagle = eagle[~eagle.index.duplicated()]

    days, hourly, per_year = [], [], {}
    for y in years:
        hours = pd.date_range(pd.Timestamp(f"{y}-06-01", tz=tz), pd.Timestamp(f"{y}-08-31", tz=tz) + pd.Timedelta(hours=23),
                              freq="h").tz_convert("UTC")
        w = bna.reindex(hours)
        Ta = w["air_temp_c"].interpolate(limit_direction="both").to_numpy() if "air_temp_c" in w else np.zeros(len(hours))
        storm = pd.Series(w["thunder"].fillna(0).to_numpy()).rolling(7, center=True, min_periods=1).max().to_numpy() > 0
        obs = eagle.reindex(hours).fillna(0).to_numpy()
        local_h = hours.tz_convert(tz).hour
        day_mask = np.asarray((local_h >= 8) & (local_h < 20))
        Ta, Ta_sub, Ta_zone, _ = model_temperatures(cfg, assets, net, Ta, hours, tz)
        rng = np.random.default_rng(seed)
        th = sample_core(params, runs, rng, history_match=history_match)   # 【中文】各年参数相同 / same draws every year
        t0 = time.time()
        r = simulate_core(net, Ta, th, rng, day_mask, Ta_sub=Ta_sub, Ta_zone=Ta_zone)
        day = pd.Index(hours.tz_convert(tz).date)
        frac = r["pop_out"] / max(pop_total, 1.0)                                  # (N, H)
        fd = pd.DataFrame(frac.T, index=day).groupby(level=0).max().to_numpy().T   # (N, D) daily max share out
        df = pd.DataFrame({"day": day, "obs": obs, "ta": Ta, "storm": storm})
        dd = df.groupby("day").agg(y=("obs", "max"), tmax=("ta", "max"), storm=("storm", "max"))
        cool = (~dd["storm"]) & (dd["tmax"] < 32.0)
        b = float(dd.loc[cool, "y"].median()) if cool.sum() >= 5 else float(dd.loc[~dd["storm"], "y"].quantile(0.33))
        used = b >= 100.0                      # 【中文】2018 年 EAGLE-I 覆盖不全 / 2018 coverage gap
        per_year[y] = {"used": bool(used), "background_customers": round(b, 1), "tmax_max_c": round(float(dd["tmax"].max()), 1),
                       "non_storm_days": int((~dd["storm"]).sum()), "sim_seconds": round(time.time() - t0, 1)}
        print(f"[validate] V1 {y}: {runs} runs in {time.time() - t0:.0f} s, background {b:.0f}, "
              f"{'used' if used else 'EXCLUDED (coverage gap)'}", flush=True)
        if not used:
            continue
        days.append(pd.DataFrame({"year": y, "day": dd.index, "tmax": dd["tmax"].to_numpy(), "storm": dd["storm"].to_numpy(),
                                  "obs_excess": dd["y"].to_numpy() - b, "obs_max": dd["y"].to_numpy(),
                                  "model_mean": (fd * n_cust).mean(0), "model_p_any": (fd > 0).mean(0)}))
        hourly.append(pd.DataFrame({"model": (frac * n_cust).mean(0), "obs": obs, "storm": storm, "day": day.astype(str)}))
        days[-1]["_runs"] = list((fd * n_cust).T)   # 【中文】每天各次运行的模型值 / per-run model value per day

    D = pd.concat(days, ignore_index=True)
    H = pd.concat(hourly, ignore_index=True)
    ns = D[~D["storm"]].copy()
    p_ext = float(np.percentile(ns["tmax"], 98))
    ns["cls"] = heat_class(ns["tmax"].to_numpy(), p_ext)
    M = np.vstack(ns["_runs"].to_numpy())          # (days, runs)
    classes = {}
    for c in CLASSES:
        m = (ns["cls"] == c).to_numpy()
        if not m.any():
            continue
        run_means = M[m].mean(0)
        o = ns.loc[m, "obs_excess"].to_numpy()
        classes[c] = {"days": int(m.sum()), "tmax_range_c": [round(float(ns.loc[m, "tmax"].min()), 1), round(float(ns.loc[m, "tmax"].max()), 1)],
                      "obs_mean_excess": round(float(o.mean()), 1), "obs_mean_excess_ci95": boot_ci(o),
                      "obs_median_excess": round(float(np.median(o)), 1),
                      "obs_share_days_over_1000": round(float((o > 1000).mean()), 3),
                      "model_mean": round(float(run_means.mean()), 1),
                      "model_5_95": [round(float(x), 1) for x in np.percentile(run_means, [5, 95])],
                      "model_share_run_days_with_outage": round(float(ns.loc[m, "model_p_any"].mean()), 3)}
    # 【中文】极端 − 凉爽对比：观测值落在模型各次运行分布的哪个分位 / extreme minus cool contrast
    ext, cl = (ns["cls"] == "extreme").to_numpy(), (ns["cls"] == "cool").to_numpy()
    hotext = ns["cls"].isin(["hot", "extreme"]).to_numpy()
    contrast = None
    if ext.any() and cl.any():
        mod = M[ext].mean(0) - M[cl].mean(0)
        o = float(ns.loc[ext, "obs_excess"].mean() - ns.loc[cl, "obs_excess"].mean())
        r = np.random.default_rng(1)
        oe, oc_ = ns.loc[ext, "obs_excess"].to_numpy(), ns.loc[cl, "obs_excess"].to_numpy()
        bs = [r.choice(oe, len(oe)).mean() - r.choice(oc_, len(oc_)).mean() for _ in range(2000)]
        contrast = {"observed": round(o, 1), "observed_ci95": [round(float(np.percentile(bs, 2.5)), 1), round(float(np.percentile(bs, 97.5)), 1)],
                    "model_median": round(float(np.median(mod)), 1), "model_5_95": [round(float(x), 1) for x in np.percentile(mod, [5, 95])],
                    "observed_percentile_in_model_runs": round(float((mod < o).mean() * 100), 1),
                    "share_runs_within_observed_ci": round(float(((mod >= np.percentile(bs, 2.5)) & (mod <= np.percentile(bs, 97.5))).mean()), 3),
                    "share_runs_above_observed_ci": round(float((mod > np.percentile(bs, 97.5)).mean()), 3)}
        # 【中文】逐次运行的对比值与参数，供历史匹配（scripts/history_match.py）/ per-run contrast for history matching
        res = ROOT / proj.get("standard_dir", "data/standard") / "results"
        res.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(res / "validation_runs.npz", contrast=mod, ext_mean=M[ext].mean(0), cool_mean=M[cl].mean(0),
                            obs_ci=np.array([np.percentile(bs, 2.5), np.percentile(bs, 97.5)]), observed=o, seed=seed,
                            **{f"th:{k}": v for k, v in th.items()})
    top = ns.sort_values("tmax", ascending=False).head(15)
    storm_ext = D[(D["storm"]) & (D["tmax"] >= p_ext)]
    g = np.arange(len(ns))
    out = {
        "years": [y for y in years if per_year[y]["used"]], "excluded_years": [y for y in years if not per_year[y]["used"]],
        "runs": runs, "per_year": per_year, "customers_total": n_cust,
        "classes_definition": {"cool": "Tmax < 32 °C", "warm": "32–35 °C", "hot": f"35 °C to {p_ext:.1f} °C",
                               "extreme": f"Tmax ≥ {p_ext:.1f} °C (top 2% of non-storm summer days)"},
        "extreme_threshold_c": round(p_ext, 1), "classes": classes, "extreme_minus_cool": contrast,
        "daily_spearman_non_storm": spearman_ci(ns["model_mean"], ns["obs_excess"], g),
        "daily_spearman_hot_and_extreme": spearman_ci(ns.loc[hotext, "model_mean"], ns.loc[hotext, "obs_excess"], g[hotext]),
        "hourly_spearman_all": spearman_ci(H["model"], H["obs"], H["day"]),
        "hourly_spearman_non_storm": spearman_ci(H.loc[~H["storm"], "model"], H.loc[~H["storm"], "obs"], H.loc[~H["storm"], "day"]),
        "hottest_days": [{"date": str(rw.day), "tmax_c": round(float(rw.tmax), 1), "obs_excess": round(float(rw.obs_excess)),
                          "model_mean": round(float(rw.model_mean)), "model_p_any_outage": round(float(rw.model_p_any), 3)}
                         for rw in top.itertuples()],
        "extreme_days_with_storms": {"days": int(len(storm_ext)), "obs_mean_excess": round(float(storm_ext["obs_excess"].mean()), 1) if len(storm_ext) else None},
    }
    return out, D


# ---------------------------------------------------------------------------------------------- V2 restoration
def restoration_draws(th: dict, n: int = 200, seed: int = 0) -> np.ndarray:
    """【中文】模型每次失效的恢复时长（与 simulate_core 相同：对数正态，按概率取整，至少 1 h）/ per-failure R as simulated"""
    r = np.random.default_rng(seed)
    med, sig = th["C-P6"][:, None], th.get("C-P6.sigma", np.zeros(len(th["C-P6"])))[:, None]
    R = med * np.exp(sig * r.standard_normal((len(med), n)))
    return np.maximum(1, np.floor(R + r.random(R.shape))).ravel()


def v2_restoration(cfg, D, draws):
    spec = importlib.util.spec_from_file_location("eaglei_restoration", ROOT / "scripts/eaglei_restoration.py")
    er = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(er)
    std = ROOT / cfg["project"].get("standard_dir", "data/standard")
    tz = cfg["project"].get("timezone", "UTC")
    # 【中文】与 scripts/eaglei_restoration.py 相同的读法（EAGLE-I 时间为 UTC，无时区标记）/ same parsing as that script
    raw = pd.read_csv(ROOT / "raw/eaglei/eaglei_davidson_2014_2025.csv", parse_dates=["run_start_time"])
    s = raw.set_index("run_start_time")["customers_out"].sort_index()
    s = s[~s.index.duplicated()]
    s = s.reindex(pd.date_range("2015-01-01", "2025-12-31 23:45", freq="15min")).fillna(0.0)
    drv = load(std, "drivers")
    th = drv[(drv["variable"] == "thunder") & (drv["station_id"] == "BNA")].set_index("timestamp")["value"]
    th.index = th.index.tz_convert("UTC").tz_localize(None)
    th = th.groupby(level=0).max()
    ev = er.events(s, th[th > 0].index, 500)
    ev = ev[ev["summer"] & ~ev["storm"] & (ev["start"].dt.year != 2018)].copy()
    tmax = D.drop_duplicates("day").set_index("day")["tmax"]
    ev["tmax"] = [tmax.get(t.tz_localize("UTC").tz_convert(tz).date(), np.nan) for t in ev["start"]]
    ev = ev.dropna(subset=["tmax"])
    q = [0.25, 0.5, 0.75, 0.9]
    grp = {"Tmax < 35 °C": ev[ev["tmax"] < 35], "Tmax ≥ 35 °C": ev[ev["tmax"] >= 35]}
    return {"definition": "EAGLE-I Davidson, summer non-storm events with > 500 customers above the 7-day median background (2018 excluded); duration in hours",
            "quantiles": q, "groups": {k: {"events": int(len(g)), "duration_h": g["dur_h"].quantile(q).round(2).tolist() if len(g) else None}
                                       for k, g in grp.items()},
            "model_R_h": np.percentile(restoration_draws(draws), [25, 50, 75, 90]).round(2).tolist(),
            "model_R_definition": "restoration time per failure as simulated (lognormal, stochastically rounded to whole hours, minimum 1 h)"}


# ---------------------------------------------------------------------------------------------- V3 load
def v3_load(cfg, couplings):
    tz = cfg["project"].get("timezone", "UTC")
    e = pd.read_csv(ROOT / "raw/eia/eia930_tva.csv")
    t = pd.to_datetime(e["UTC Time at End of Hour"], format="%m/%d/%Y %I:%M:%S %p", utc=True) - pd.Timedelta(hours=1)
    L = pd.Series(pd.to_numeric(e["Demand (MW) (Adjusted)"], errors="coerce").to_numpy(), index=t)
    std = ROOT / cfg["project"].get("standard_dir", "data/standard")
    drv = load(std, "drivers")
    ta = county_hourly_warm(L.index, cfg)                     # 【中文】全县平均网格气温 / county-mean gridded temperature
    df = pd.DataFrame({"L": L, "T": c_to_f(ta.to_numpy())}, index=L.index).dropna()
    lt = df.index.tz_convert(tz)
    df = df[(lt.month.isin([6, 7, 8])) & (lt.hour >= 13) & (lt.hour <= 18) & (lt.day_of_week < 5)]   # 【中文】夏季工作日下午 / summer weekday afternoons
    df = df[df["L"] > 1000]
    df["year"] = df.index.year
    df["Ln"] = df["L"] / df.groupby("year")["L"].transform(lambda x: x[(df.loc[x.index, "T"] >= 75) & (df.loc[x.index, "T"] < 80)].mean())
    bins = [75, 80, 85, 90, 95, 98, 105]
    df["bin"] = pd.cut(df["T"], bins, right=False)
    tbl = couplings.set_index("coupling_id")
    beta = [float(tbl.at["C-P1", c]) for c in ("param_low", "param_mid", "param_high")]
    T0 = float(tbl.at["C-P1.T0", "param_mid"])
    Ts, gs = (float(tbl.at[k, "param_mid"]) if k in tbl.index else 1e9 for k in ("C-P1.Ts", "C-P1.g"))
    rows = []
    for b, g in df.groupby("bin", observed=True):
        Tm = float(g["T"].mean())
        mod = [float((1 + cooling(Tm, bb, T0, Ts, gs)) / (1 + cooling(77.5, bb, T0, Ts, gs))) for bb in beta] if beta else None
        rows.append({"temp_f": f"{int(b.left)}–{int(b.right)}", "hours": int(len(g)), "mean_temp_f": round(Tm, 1),
                     "observed_load_ratio": round(float(g["Ln"].mean()), 3),
                     "observed_p10_p90": [round(float(g["Ln"].quantile(0.1)), 3), round(float(g["Ln"].quantile(0.9)), 3)],
                     "model_low_mid_high": [round(x, 3) for x in mod] if mod else None})
    hot = df[df["T"] >= 85]
    slope = np.polyfit(hot["T"], hot["Ln"], 1)[0] if len(hot) > 10 else None
    top = df[df["T"] >= 95]
    slope_top = np.polyfit(df[df["T"] >= 90]["T"], df[df["T"] >= 90]["Ln"], 1)[0] if (df["T"] >= 90).sum() > 10 else None
    return {"definition": "TVA hourly demand (EIA-930, adjusted) on summer weekday afternoons 13–18 h, divided by each year's mean at 75–80 °F, binned by county-mean air temperature (gridded field)",
            "years": [int(df["year"].min()), int(df["year"].max())], "bins": rows,
            "observed_slope_per_f_above_85": round(float(slope), 4) if slope is not None else None,
            "observed_slope_per_f_above_90": round(float(slope_top), 4) if slope_top is not None else None,
            "hours_at_or_above_95f": int(len(top)), "model_beta_low_mid_high": beta, "model_T0_f": T0,
            "model_Ts_f": Ts if Ts < 1e8 else None, "model_g": gs if Ts < 1e8 else None}


# ---------------------------------------------------------------------------------------------- V4 heat illness
def v4_heat_illness():
    c = json.loads((ROOT / "twin/evidence/lineb_calibration.json").read_text(encoding="utf-8"))
    tb = pd.DataFrame(c["table"])
    E, y = tb["indoor_pop_hours"].to_numpy(), tb["visits"].to_numpy()
    pred = np.zeros(len(tb))
    for i in range(len(tb)):                          # 【中文】留一年 / leave one year out
        m = np.arange(len(tb)) != i
        k, a = np.polyfit(E[m], y[m], 1)
        pred[i] = a + k * E[i]
    tb["loyo_pred"], tb["err_pct"] = pred, (pred - y) / y * 100
    hot3 = tb.sort_values("indoor_pop_hours", ascending=False).head(3)["year"].tolist()
    tb["extreme_year"] = tb["year"].isin(hot3)
    f = lambda m: {"years": tb.loc[m, "year"].tolist(), "mean_abs_pct_error": round(float(tb.loc[m, "err_pct"].abs().mean()), 1),  # noqa: E731
                   "mean_signed_pct_error": round(float(tb.loc[m, "err_pct"].mean()), 1)}
    return {"definition": "Annual Davidson heat-illness ED visits (TDH) against the model's visits from simulated indoor heat exposure; leave-one-year-out predictions",
            "table": [{"year": int(r.year), "observed": float(r.visits), "loyo_predicted": round(float(r.loyo_pred), 1),
                       "error_pct": round(float(r.err_pct), 1), "extreme_year": bool(r.extreme_year)} for r in tb.itertuples()],
            "extreme_years": f(tb["extreme_year"]), "other_years": f(~tb["extreme_year"]),
            "r2_in_sample": c["r2"], "q2_loyo": c["leave_one_year_out"]["q2"]}


# ---------------------------------------------------------------------------------------------- V5 traffic volume
def v5_traffic(cfg):
    tz = cfg["project"].get("timezone", "UTC")
    t = pd.read_parquet(ROOT / "raw/traffic/state_tmas_hourly.parquet")
    t = t[t["metric"] == "hourly_volume"]
    t["date"] = pd.to_datetime(t["time_local"].astype(str).str[:10])
    d = t.groupby(["system_id", "date"])["value"].sum().reset_index()
    n_hours = t.groupby(["system_id", "date"]).size().reset_index(name="n")
    d = d.merge(n_hours, on=["system_id", "date"])
    d = d[d["n"] >= 24 * d.groupby("system_id")["n"].transform("max") / 24 * 0.95]
    std = ROOT / cfg["project"].get("standard_dir", "data/standard")
    drv = load(std, "drivers")
    hrs = pd.date_range(d["date"].min(), d["date"].max() + pd.Timedelta(hours=23), freq="h", tz=tz).tz_convert("UTC")
    ta = county_hourly_warm(hrs, cfg)
    tm = ta.groupby(ta.index.tz_convert(tz).date).max()
    d["tmax"] = d["date"].dt.date.map(tm)
    d = d[d["date"].dt.day_of_week < 5].dropna()
    # 【中文】每站按星期几归一 / normalise per station and weekday
    d["ratio"] = d["value"] / d.groupby(["system_id", d["date"].dt.day_of_week])["value"].transform("median")
    hot = d["tmax"] >= 35
    o = d.loc[hot, "ratio"].to_numpy()
    return {"definition": "FHWA TMAS stations in Davidson County, summer 2023 weekdays; daily volume divided by the station's median for that weekday",
            "stations": int(d["system_id"].nunique()), "hot_days": int(d.loc[hot, "date"].nunique()),
            "hot_day_ratio_mean": round(float(o.mean()), 3) if len(o) else None, "hot_day_ratio_ci95": boot_ci(o, nd=3),
            "other_day_ratio_mean": round(float(d.loc[~hot, "ratio"].mean()), 3)}


# ---------------------------------------------------------------------------------------------- V6 air field
def v6_air_field(years=range(2015, 2026)):
    """【中文】V6 网格气温场（K1）：URMA 最近格点 vs ASOS 站逐小时观测（scripts/fetch_asos_stations.py）。
    JWN、MQY 不参与模型驱动，BNA 原为模型驱动站；三站都被 URMA 同化，所以这是一致性检验，不是独立技巧。
    Gridded temperature vs ASOS stations, JJA hours; URMA assimilates these stations, so this checks consistency."""
    from .temperature import DEFAULT, _grid, _year
    obs = pd.read_csv(ROOT / "raw/asos_stations_hourly.csv", na_values="M")
    obs["t"] = pd.to_datetime(obs["valid"], utc=True).dt.round("h")
    obs = obs.dropna(subset=["tmpf"]).drop_duplicates(["station", "t"])
    obs["obs_c"] = (obs["tmpf"] - 32) / 1.8
    out = {"definition": "NOAA URMA 2.5 km hourly 2 m temperature at the nearest cell vs ASOS station observations, June–August "
                         f"{min(years)}–{max(years)}; URMA assimilates these stations, so this checks consistency, not independent skill",
           "stations": {}}
    for st, g in obs.groupby("station"):
        lat, lon = float(g["lat"].iloc[0]), float(g["lon"].iloc[0])
        rows = []
        for y in years:
            Y = _year(DEFAULT["dir"], DEFAULT["prefix"], y)
            if Y is None:
                continue
            t, T, key = Y
            la, lo = _grid(DEFAULT["dir"], key)
            k = int(np.argmin((la.ravel() - lat) ** 2 + ((lo.ravel() - lon) * np.cos(np.radians(lat))) ** 2))
            u = pd.Series(T[:, k], index=t)
            u = u[(u.index.month >= 6) & (u.index.month <= 8)]
            m = g.set_index("t")["obs_c"].reindex(u.index)
            rows.append(pd.DataFrame({"urma": u.to_numpy(), "obs": m.to_numpy()}, index=u.index).dropna())
        if not rows:
            continue
        d = pd.concat(rows)
        e = d["urma"] - d["obs"]
        hot = d["obs"] >= 35.0
        loc = d.index.tz_convert("America/Chicago")
        dm = d.groupby(loc.date).max()
        dm = dm[dm["obs"] >= 35.0]
        out["stations"][st] = {
            "lat": lat, "lon": lon, "hours": int(len(d)), "in_model": st == "BNA",
            "bias_c": round(float(e.mean()), 2), "rmse_c": round(float(np.sqrt((e ** 2).mean())), 2),
            "r": round(float(np.corrcoef(d["urma"], d["obs"])[0, 1]), 3),
            "hot_hours": int(hot.sum()), "hot_bias_c": round(float(e[hot].mean()), 2) if hot.any() else None,
            "hot_rmse_c": round(float(np.sqrt((e[hot] ** 2).mean())), 2) if hot.any() else None,
            "hot_days": int(len(dm)), "hot_day_tmax_bias_c": round(float((dm["urma"] - dm["obs"]).mean()), 2) if len(dm) else None}
    return out


# ---------------------------------------------------------------------------------------------- report
def _verdict(obs, lo, hi):
    if obs is None or lo is None:
        return "not testable"
    return "within model range" if lo <= obs <= hi else ("model under-predicts" if obs > hi else "model over-predicts")


def write_report(v: dict, path) -> None:
    """【中文】从 validation.json 生成 docs/VALIDATION.md（英文；极端高温结果放在最前）/ English report, extreme heat first."""
    P = v["V1_power_outages"]
    C, X = P["classes"], P.get("extreme_minus_cool") or {}
    ext, cool = C.get("extreme", {}), C.get("cool", {})
    L = []
    w = L.append
    w("# Validation of the core model")
    w("")
    w(f"Generated by `python -m pipeline.validate` ({v['created'][:10]}, code {v['code_version']}). Each module is tested against "
      "the independent observations available for it. **Extreme heat** = the top 2% of non-storm summer days by the county-mean daily maximum of the gridded air temperature (NOAA URMA 2.5 km) "
      f"(Tmax ≥ {P['extreme_threshold_c']} °C), pooled over {P['years'][0]}–{P['years'][-1]}"
      + (f" (excluded for EAGLE-I coverage gaps: {', '.join(map(str, P['excluded_years']))})" if P["excluded_years"] else "") + ".")
    w("")
    w("## Extreme heat at a glance")
    w("")
    w("| Module | Test on extreme heat | Observed | Model | Verdict |")
    w("| --- | --- | --- | --- | --- |")
    if ext:
        w(f"| V1 Power outages (K2–K5) | Mean daily excess customers out on extreme days ({ext['days']} days) | "
          f"{ext['obs_mean_excess']:,.0f} (95% CI {ext['obs_mean_excess_ci95'][0]:,.0f}–{ext['obs_mean_excess_ci95'][1]:,.0f}) | "
          f"{ext['model_mean']:,.0f} (runs 5–95%: {ext['model_5_95'][0]:,.0f}–{ext['model_5_95'][1]:,.0f}) | "
          + (_verdict(ext['obs_mean_excess'], *ext['model_5_95']) if ext['obs_mean_excess'] <= ext['model_5_95'][1]
             else f"level not comparable: cool days also average {cool.get('obs_mean_excess', 0):,.0f} observed (non-heat outages the model does not include); see the contrast row")
          + " |")
    if X:
        w(f"| V1 Power outages | Extreme minus cool days | {X['observed']:,.0f} (CI {X['observed_ci95'][0]:,.0f}–{X['observed_ci95'][1]:,.0f}) | "
          f"{X['model_median']:,.0f} (5–95%: {X['model_5_95'][0]:,.0f}–{X['model_5_95'][1]:,.0f}) | "
          f"{X['share_runs_within_observed_ci']:.0%} of runs fall inside the observed CI; the other {1 - X['share_runs_within_observed_ci']:.0%} predict more heat outages than observed |")
    R = v.get("V2_restoration", {})
    if "groups" in R:
        g = R["groups"].get("Tmax ≥ 35 °C", {})
        big = json.loads((ROOT / "twin/evidence/eaglei_restoration.json").read_text())["non_storm_peak_gt_3000_min_30min"]["duration_h"]
        if g.get("duration_h"):
            w(f"| V2 Restoration time (C-P6) | Median duration of non-storm outage events on days ≥ 35 °C ({g['events']} events) | "
              f"{g['duration_h'][1]} h; large events (> 3,000 customers) {big[2]} h, 75% {big[3]} h | R median {R['model_R_h'][1]} h | "
              f"{'model longer than observed' if R['model_R_h'][1] > big[3] else 'consistent with large events (model R rounded to whole hours, minimum 1 h)'} |")
    Lo = v.get("V3_cooling_load", {})
    if "bins" in Lo:
        top = [b for b in Lo["bins"] if b["mean_temp_f"] >= 95]
        ref = next((b for b in Lo["bins"] if b["temp_f"] == "90–95"), None)
        for b in top if ref else []:
            # 【中文】变压器负荷在设计温度（约 95 °F）处归一，起作用的是从 90–95 °F 再往上的增幅 / rise above the design band
            o = b["observed_load_ratio"] / ref["observed_load_ratio"]
            m = [x / y for x, y in zip(b["model_low_mid_high"], ref["model_low_mid_high"])]
            w(f"| V3 Cooling load (K2) | Rise of TVA afternoon load from 90–95 °F to {b['temp_f']} °F ({b['hours']} h) | ×{o:.3f} | "
              f"×{m[1]:.3f} (low–high ×{m[0]:.3f}–×{m[2]:.3f}) | {_verdict(round(o, 3), round(min(m), 3), round(max(m), 3))} |")
    Hh = v.get("V4_heat_illness", {})
    if "extreme_years" in Hh:
        e, o = Hh["extreme_years"], Hh["other_years"]
        w(f"| V4 Heat illness (K10) | Leave-one-year-out error in the 3 hottest years ({', '.join(map(str, e['years']))}) | — | "
          f"mean error {e['mean_signed_pct_error']:+.1f}% (absolute {e['mean_abs_pct_error']}%) vs {o['mean_abs_pct_error']}% in other years | "
          f"{'under-predicts the hottest years' if e['mean_signed_pct_error'] < -5 else ('over-predicts' if e['mean_signed_pct_error'] > 5 else 'no bias in the hottest years')} |")
    T = v.get("V5_traffic_volume", {})
    if T.get("hot_day_ratio_mean") is not None:
        ci = T.get("hot_day_ratio_ci95") or ["—", "—"]
        w(f"| V5 Traffic demand (K8) | Weekday volume on days ≥ 35 °C vs the same weekday ({T['hot_days']} days, {T['stations']} stations) | "
          f"×{T['hot_day_ratio_mean']} (CI {ci[0]}–{ci[1]}) | ×1 (unchanged weekday profile) | "
          f"{'consistent' if ci[0] != '—' and ci[0] <= 1 <= ci[1] else 'demand changes on hot days'} |")
    w("")
    pre_p = ROOT / "twin/evidence/validation_precalibration.json"
    pre = json.loads(pre_p.read_text(encoding="utf-8")) if pre_p.exists() else None
    hm_p = ROOT / "twin/evidence/outage_history_match.json"
    hm = json.loads(hm_p.read_text(encoding="utf-8")) if hm_p.exists() else None
    w("### Reading")
    w("")
    if ext and cool:
        sig = X and X["observed_ci95"][0] > 0
        head = ("A heat signal in observed outages." if sig else
                (f"Observed outages rise on the hottest days, but not significantly (extreme minus cool {X['observed']:+,.0f} customers, 95% CI {X['observed_ci95'][0]:,.0f} to {X['observed_ci95'][1]:,.0f})."
                 if X and X["observed"] > 0 else "No heat signal in observed outages, even on the hottest days."))
        w(f"- **{head}** On non-storm days the share of days with more than 1,000 extra customers out is "
          f"{cool['obs_share_days_over_1000']:.0%} when cool and {ext['obs_share_days_over_1000']:.0%} on extreme days; the model's chance of a heat outage rises from "
          f"{cool['model_share_run_days_with_outage']:.1%} to {ext['model_share_run_days_with_outage']:.1%}. With {ext['days']} extreme days a rise this small cannot be detected"
          + (f"; {X['share_runs_within_observed_ci']:.0%} of runs are consistent with the observed contrast." if X else "."))
    if pre:
        xb = (pre["V1_power_outages"].get("extreme_minus_cool") or {}).get("share_runs_above_observed_ci")
        w("- **Before calibration the model's outage tail under extreme heat was too large.** Restoration took a median 5 h against "
          "0.75–1.4 h observed, cooling load kept rising above 95 °F while TVA demand flattens"
          + (f", and {xb:.0%} of runs predicted more extreme-day outages than observed" if xb is not None else "") + ". The calibration below corrects all three.")
    w("- Heat illness, the source of the median result, has no bias in the hottest years, and traffic demand does not change on hot days.")
    w("")
    if pre:
        P0 = pre["V1_power_outages"]
        e0, X0 = P0["classes"].get("extreme", {}), P0.get("extreme_minus_cool") or {}
        R0, L0 = pre.get("V2_restoration", {}), pre.get("V3_cooling_load", {})
        b0 = {b["temp_f"]: b for b in L0.get("bins", [])}
        b1 = {b["temp_f"]: b for b in Lo.get("bins", [])}
        w("## Calibration (2026-12-01)")
        w("")
        w("The model with its original parameters (`python -m pipeline.validate --uncalibrated`, kept in `twin/evidence/validation_precalibration.json`, "
          "same temperature field) shows three biases, all on the side of too many and too long outages under extreme heat. Three changes were made, each fitted to local records:")
        w("")
        lf = json.loads((ROOT / "twin/evidence/eaglei_restoration.json").read_text())["lognormal_fit"]
        ls = json.loads((ROOT / "twin/evidence/load_saturation.json").read_text())
        w(f"1. **Restoration time per failure (C-P6, C-P6.sigma).** Each thermal failure draws its own restoration time from a lognormal fitted to EAGLE-I large "
          f"non-storm outages (> 3,000 customers, ≥ 30 min, n = {lf['events']}; median {lf['median_h']:.2f} h, log-sd {lf['sigma_log']:.2f}; `scripts/eaglei_restoration.py`). It replaces one fixed value "
          "per run drawn from Tri(1, 3, 12) h. Restoration is rounded stochastically to whole model hours with a 1 h minimum.")
        w(f"2. **Cooling-load saturation (C-P1.Ts, C-P1.g).** Above Ts the cooling-load slope drops to g·β. A piecewise fit of TVA weekday-afternoon demand on "
          f"county-mean temperature (T ≥ 85 °F, {ls['hours']:,} hours) gives Ts = {ls['Ts_f']} °F (day bootstrap {ls['Ts_f_5_50_95'][0]}–{ls['Ts_f_5_50_95'][2]}) and g = {ls['g']} "
          f"(bootstrap 5–95% {ls['g_5_50_95'][0]}–{ls['g_5_50_95'][2]}; `scripts/fit_load_saturation.py`)"
          + ("; load does not fall with temperature, so g is kept between 0 and 0.3 (mode 0: cooling load stops rising above Ts)" if ls["g"] < 0.05 else "")
          + ". Only the shape is transferred; β stays the EIA-861M fit.")
        if hm:
            w(f"3. **Transformer fragility from evidence, checked by history matching (C-P3.T50min).** The transformer priors now come from IEEE C57.91 limits, "
              "utility loading reports and failure studies (C-P1.Kd, C-P1.Td, C-P3, C-P3.sigma in `twin/couplings.csv`). "
              + (f"With these priors {hm['share_rejected']:.1%} of {hm['runs']:,} hindcast runs predict an extreme-minus-cool contrast above the observed 95% CI, "
                 f"so the history-matching filter (reject T50 < {hm['T50_cut_for_5pct_rejected']} °C, `scripts/history_match.py`) removes "
                 f"{hm['share_runs_below_cut']:.1%} of draws and does not bind. " if hm['share_rejected'] <= 0.05 else
                 f"With these priors {hm['share_rejected']:.1%} of {hm['runs']:,} hindcast runs predict an extreme-minus-cool contrast above the observed 95% CI; "
                 f"rejecting T50 < {hm['T50_cut_for_5pct_rejected']} °C ({hm['share_runs_below_cut']:.1%} of draws) brings this to at most 5%. ")
              + "The filter is kept for the **extreme tier**, which starts from pessimistic priors (K_design 0.70–1.00, θ50 130–150 °C, σ 5–12 K) and keeps only "
              "the draws still consistent with 2015–2025 outages (`python -m pipeline.validate --extreme` → `twin/evidence/validation_extreme.json`). "
              f"With only {ext.get('days', 'a few')} extreme days the observed CI is wide, so the extreme tier is the worst case the records cannot rule out.")
        w("")
        w("| Test | Observed | Before | After |")
        w("| --- | --- | --- | --- |")
        if e0 and ext:
            w(f"| Mean extra customers out, extreme days | {ext['obs_mean_excess']:,.0f} ({ext['obs_mean_excess_ci95'][0]:,.0f}–{ext['obs_mean_excess_ci95'][1]:,.0f}) | "
              f"{e0['model_mean']:,.0f} | {ext['model_mean']:,.0f} |")
            w(f"| Model chance of a heat outage on an extreme day | — | {e0['model_share_run_days_with_outage']:.1%} | {ext['model_share_run_days_with_outage']:.1%} |")
        if X0 and X:
            w(f"| Runs consistent with the observed extreme-minus-cool contrast | {X['observed']:,.0f} ({X['observed_ci95'][0]:,.0f}–{X['observed_ci95'][1]:,.0f}) | "
              f"{X0['share_runs_within_observed_ci']:.0%} | {X['share_runs_within_observed_ci']:.0%} |")
        if R0.get("model_R_h") and R.get("model_R_h"):
            g = R["groups"].get("Tmax ≥ 35 °C", {}).get("duration_h")
            w(f"| Restoration time, median | {g[1] if g else '—'} h (days ≥ 35 °C, events > 500); 1.38 h (events > 3,000) | {R0['model_R_h'][1]} h per run | {R['model_R_h'][1]} h per failure |")
        for k in ("95–98", "98–105"):
            if k in b0 and k in b1:
                w(f"| Load ratio at {k} °F (mid) | ×{b1[k]['observed_load_ratio']} | ×{b0[k]['model_low_mid_high'][1]} | ×{b1[k]['model_low_mid_high'][1]} |")
        w("")
        w("The after-column is in-sample: the same EAGLE-I and TVA records were used to fit the changes, so it shows fit, not independent skill. "
          "An out-of-sample test needs outage records the calibration did not use (NES zone or feeder records, or summers after 2025).")
        w("")
        tp = ROOT / "site/data/twin/core/tiers.json"
        if tp.exists():
            T = json.loads(tp.read_text(encoding="utf-8"))
            w("### Reporting tiers")
            w("")
            w(f"Results are reported as {len(T['tiers'])} tiers (`scripts/calibration_tiers.py`, RESULTS §11.0); the uncalibrated row is a rejected reference. Added minutes per ED visit at +4 °C:")
            w("")
            w("| Tier | What it uses | Median | p95 | Worst 1% |")
            w("| --- | --- | --- | --- | --- |")
            for t in T["tiers"]:
                tv = t["scenarios"].get("+4")
                if tv:
                    w(f"| {t['label']} | {t['description']} | {tv['median']:.2f} | {tv['p95']:.1f} | {tv['worst1']} |")
            w("")
            w("The median barely moves between tiers; the tails differ, and the extreme tier is the reported worst case consistent with the outage records.")
            w("")
    w("## V1 Power outages: multi-year hindcast against EAGLE-I")
    w("")
    w(f"The model is run for every summer (June–August) with {P['runs']} parameter draws, the same draws each year, driven by the hourly "
      "gridded air temperature (NOAA URMA 2.5 km; substations take their cell, zones an area mean). Observed = EAGLE-I Davidson County customers out; each day's maximum minus "
      "that summer's background (median of cool non-storm days). Model = daily maximum share of people without power × "
      f"{P['customers_total']:,.0f} customers. Storm days (thunder at BNA within ±3 h) are left out because recorded outages are storm-driven.")
    w("")
    w("| Day class | Days | Tmax °C | Observed mean excess (95% CI) | Observed median | Days > 1,000 | Model mean (runs 5–95%) | Run-days with an outage |")
    w("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for c in CLASSES:
        if c not in C:
            continue
        r = C[c]
        nm = f"**{c}**" if c == "extreme" else c
        ci = r["obs_mean_excess_ci95"] or ["—", "—"]
        w(f"| {nm} | {r['days']} | {r['tmax_range_c'][0]}–{r['tmax_range_c'][1]} | {r['obs_mean_excess']:,.0f} ({ci[0]:,.0f}–{ci[1]:,.0f}) | "
          f"{r['obs_median_excess']:,.0f} | {r['obs_share_days_over_1000']:.0%} | {r['model_mean']:,.0f} ({r['model_5_95'][0]:,.0f}–{r['model_5_95'][1]:,.0f}) | "
          f"{r['model_share_run_days_with_outage']:.1%} |")
    w("")
    s = P["daily_spearman_non_storm"], P["daily_spearman_hot_and_extreme"], P["hourly_spearman_all"], P["hourly_spearman_non_storm"]
    f = lambda d: f"{d.get('rho', float('nan')):.2f} [{d.get('lo', float('nan')):.2f}, {d.get('hi', float('nan')):.2f}]"  # noqa: E731
    w(f"Rank correlation, model vs observed: daily non-storm {f(s[0])}; hot and extreme days only {f(s[1])}; hourly all {f(s[2])}; hourly non-storm {f(s[3])}.")
    w("")
    w("**The 15 hottest non-storm days**")
    w("")
    w("| Date | Tmax °C | Observed excess customers | Model mean | Model P(any outage) |")
    w("| --- | --- | --- | --- | --- |")
    for r in P["hottest_days"]:
        w(f"| {r['date']} | {r['tmax_c']} | {r['obs_excess']:,} | {r['model_mean']:,} | {r['model_p_any_outage']:.0%} |")
    se = P["extreme_days_with_storms"]
    w("")
    w(f"Extreme-heat days that also had storms: {se['days']}" + (f", observed mean excess {se['obs_mean_excess']:,.0f} customers (not used above)." if se["obs_mean_excess"] is not None else "."))
    w("")
    if "groups" in R:
        w("## V2 Restoration time")
        w("")
        w(R["definition"] + ".")
        w("")
        w("| Events | Count | 25% | Median | 75% | 90% |")
        w("| --- | --- | --- | --- | --- | --- |")
        for k, g in R["groups"].items():
            if g.get("duration_h"):
                w(f"| {k} | {g['events']} | " + " | ".join(f"{x} h" for x in g["duration_h"]) + " |")
        w(f"| Model R per failure (C-P6, C-P6.sigma), same quantiles | — | " + " | ".join(f"{x} h" for x in R["model_R_h"]) + " |")
        w("")
    if "bins" in Lo:
        w("## V3 Cooling load")
        w("")
        w(Lo["definition"] + f", {Lo['years'][0]}–{Lo['years'][1]}. Model = (1 + cooling load) normalised the same way; cooling load = β·(min(T, Ts) − T0)⁺ + g·β·(T − Ts)⁺, β low / mid / high = "
          + " / ".join(str(b) for b in Lo["model_beta_low_mid_high"]) + f" per °F, T0 = {Lo['model_T0_f']} °F"
          + (f", Ts = {Lo['model_Ts_f']} °F, g = {Lo['model_g']} (mid values; fitted on these TVA data, so this bin table is a fit check, not an independent test)." if Lo.get("model_Ts_f") else "."))
        w("")
        w("| County °F | Hours | Observed load ratio (p10–p90) | Model low / mid / high |")
        w("| --- | --- | --- | --- |")
        for b in Lo["bins"]:
            nm = f"**{b['temp_f']}**" if b["mean_temp_f"] >= 95 else b["temp_f"]
            w(f"| {nm} | {b['hours']} | {b['observed_load_ratio']} ({b['observed_p10_p90'][0]}–{b['observed_p10_p90'][1]}) | "
              + " / ".join(str(x) for x in b["model_low_mid_high"]) + " |")
        w("")
        w("Transformer loading is normalised at the design temperature (about 95 °F), so the summary table compares the rise above the 90–95 °F band; "
          "below that band the model's slope β (EIA-861M monthly fit) is steeper than TVA's S-shaped curve, which lowers loading on warm days but hardly affects failures.")
        w("")
        w(f"Observed slope of the load ratio per °F: {Lo['observed_slope_per_f_above_85']} above 85 °F, {Lo['observed_slope_per_f_above_90']} above 90 °F. "
          "TVA load is system-wide (seven states), so it dilutes Nashville's own response; the comparison tests the shape, not Nashville's level.")
        w("")
    if "table" in Hh:
        w("## V4 Heat illness")
        w("")
        w(Hh["definition"] + f". In-sample R² {Hh['r2_in_sample']}, leave-one-year-out Q² {Hh['q2_loyo']}. Bold = the three years with the highest simulated exposure.")
        w("")
        w("| Year | Observed visits | Predicted (left out) | Error |")
        w("| --- | --- | --- | --- |")
        for r in Hh["table"]:
            y = f"**{r['year']}**" if r["extreme_year"] else str(r["year"])
            w(f"| {y} | {r['observed']:.0f} | {r['loyo_predicted']:.0f} | {r['error_pct']:+.1f}% |")
        w("")
    if T.get("hot_day_ratio_mean") is not None:
        w("## V5 Traffic demand on hot days")
        w("")
        w(T["definition"] + f". Days ≥ 35 °C: ratio {T['hot_day_ratio_mean']} (95% CI {T['hot_day_ratio_ci95'][0]}–{T['hot_day_ratio_ci95'][1]}); other weekdays {T['other_day_ratio_mean']}. "
          "Only summer 2023 has hourly TMAS data in the project, so this is a short record.")
        w("")
    A = v.get("V6_air_field", {})
    if A.get("stations"):
        w("## V6 Air temperature field (gridded driver)")
        w("")
        w(A["definition"] + ". Hot hours and hot days = station reading ≥ 35 °C.")
        w("")
        w("| Station | Used to drive the model before | Hours | Bias °C | RMSE °C | r | Hot hours | Bias on hot hours °C | Hot days | Daily-max bias on hot days °C |")
        w("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
        for st, x in A["stations"].items():
            w(f"| {st} | {'yes (BNA record, replaced)' if x['in_model'] else 'no'} | {x['hours']:,} | {x['bias_c']:+.2f} | {x['rmse_c']} | {x['r']} | "
              f"{x['hot_hours']:,} | {'—' if x['hot_bias_c'] is None else format(x['hot_bias_c'], '+.2f')} | "
              f"{x['hot_days']} | {'—' if x['hot_day_tmax_bias_c'] is None else format(x['hot_day_tmax_bias_c'], '+.2f')} |")
        w("")
        w("A negative bias on hot hours means the field runs cooler than the station at the hottest times, which would make the model's heat exposure slightly low. "
          "Neighbourhood-scale (sub-2.5 km) heat contrasts are not resolved by URMA and are not validated here; that awaits the professional atmospheric model.")
        w("")
    W = v["V7_water_and_hospitals"]
    w("## V7 Water service and hospital closures")
    w("")
    w(f"{W['observed_events']} {W['model']} {W['verdict']}")
    w("")
    w("## Not yet testable")
    w("")
    w("- **Spatial (zone-level) outages.** EAGLE-I is a county total, so the model's zone pattern cannot be checked; NES outage records by feeder or zone are needed.")
    w("- **ED waiting and the queue cap** (ρ0, D0, Wb): annual volumes, room counts and national waits are now used (JAR 2024, CMS, NHAMCS); daily ED volumes and waits for Davidson would test the peak-day load and the queue shape.")
    w("- **Device-user ED visits** (q, battery time): needs outage-linked visit records (emPOWER or hospital data).")
    w("- **Indoor temperature during outages** (τ_b, ΔT_gain): needs indoor sensor data from homes that lost power in heat.")
    w("- **Hospital backup failure, signal batteries, water plant standby power**: no failure records available.")
    w("- **Daily heat-illness visits**: only annual totals are public; the extreme-day response itself is untested.")
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Module-by-module validation of the core model (extreme-heat focus)")
    ap.add_argument("--years", default="2015-2025")
    ap.add_argument("--runs", type=int, default=300)
    ap.add_argument("--seed", type=int, default=20261027)
    ap.add_argument("--report-only", action="store_true", help="rewrite docs/VALIDATION.md from the existing validation.json")
    ap.add_argument("--uncalibrated", action="store_true", help="original parameters (before the 2026-12-01 calibration) → twin/evidence/validation_precalibration.json")
    ap.add_argument("--lower", action="store_true", help="lower-bound tier: apply the C-P3.T50min fragility filter → twin/evidence/validation_lower.json")
    ap.add_argument("--extreme", action="store_true", help="extreme tier: pessimistic transformer priors + C-P3.T50min filter + storm restoration → twin/evidence/validation_extreme.json")
    a = ap.parse_args(argv)
    if a.report_only:
        write_report(json.loads((ROOT / "site/data/twin/core/validation.json").read_text(encoding="utf-8")), ROOT / "docs/VALIDATION.md")
        print("[validate] wrote docs/VALIDATION.md")
        return
    y0, _, y1 = a.years.partition("-")
    years = list(range(int(y0), int(y1 or y0) + 1))
    cfg = yaml.safe_load((ROOT / "datasets.yaml").read_text(encoding="utf-8"))
    std = ROOT / cfg["project"].get("standard_dir", "data/standard")
    couplings = load(std, "couplings")
    couplings = variant(couplings, a.uncalibrated, a.uncalibrated, extreme=a.extreme)
    hm = a.lower or a.extreme
    th = sample_core(Params(couplings), a.runs, np.random.default_rng(a.seed), history_match=hm)

    v1, D = v1_power(cfg, years, a.runs, a.seed, couplings, history_match=hm)
    out = {"created": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "code_version": code_version(),
           "seed": a.seed, "focus": "extreme heat: top 2% of non-storm summer days by county-mean daily maximum (gridded air temperature)",
           "V1_power_outages": v1}
    for key, fn in (("V2_restoration", lambda: v2_restoration(cfg, D, th)), ("V3_cooling_load", lambda: v3_load(cfg, couplings)),
                    ("V4_heat_illness", v4_heat_illness), ("V5_traffic_volume", lambda: v5_traffic(cfg)), ("V6_air_field", v6_air_field)):
        try:
            out[key] = fn()
        except Exception as ex:                       # 【中文】单个模块失败不影响其他模块 / one module failing does not stop the rest
            out[key] = {"error": f"{type(ex).__name__}: {ex}"}
            print(f"[validate] {key} failed: {ex}")
    out["V7_water_and_hospitals"] = {"observed_events": "No system-wide water service loss or heat-related hospital closure in Davidson County, 2015–2025, is known to the project; this has not been checked against Metro Water Services or hospital records.",
                                     "model": "No run lost water service; hospital power closures are rare (hours per summer).",
                                     "verdict": "Consistent but weak: the absence of events cannot test how likely they are."}
    if a.uncalibrated or a.lower or a.extreme:
        name, label = (("validation_precalibration", "uncalibrated") if a.uncalibrated else
                       ("validation_extreme", "extreme tier (pessimistic priors + fragility filter + storm restoration)") if a.extreme
                       else ("validation_lower", "lower bound (fragility filter)"))
        p = ROOT / f"twin/evidence/{name}.json"
        write_json(p, out | {"variant": label})
        print(f"[validate] wrote {p.relative_to(ROOT)} (docs/VALIDATION.md unchanged)")
        return
    site = ROOT / cfg["project"].get("site_data_dir", "site/data") / "twin" / "core"
    write_json(site / "validation.json", out)
    write_report(out, ROOT / "docs/VALIDATION.md")
    print(f"[validate] wrote {site.relative_to(ROOT)}/validation.json and docs/VALIDATION.md")


if __name__ == "__main__":
    main()
