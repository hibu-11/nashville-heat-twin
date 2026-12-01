"""
【中文】停电模块的历史匹配（2026-12-01）。读 pipeline.validate 存下的逐次运行结果（data/standard/results/validation_runs.npz）：
每次运行的「极端日 − 凉爽日」停电增量对比，与观测的 95% 置信区间比较；高于上限的运行判为与观测不符。
再看哪些参数决定一次运行是否被排除：各参数与对比值的 Spearman 相关，以及由参数换算出的
等效气温脆弱性 T50（fragility_from_ieee：失效概率达 50% 的本地气温）。输出 twin/evidence/outage_history_match.json。
    .venv/bin/python scripts/history_match.py

History matching of the outage module: runs whose extreme-minus-cool contrast lies above the observed 95% CI are
implausible. Reports which parameters (and the implied air-temperature fragility T50) separate them.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline.twin.core import fragility_from_ieee  # noqa: E402

FAILURE_PARAMS = ["C-P1", "C-P1.Ts", "C-P1.g", "C-P1.Kd", "C-P1.Td", "C-P2.dTOR", "C-P2.dHR", "C-P2.R", "C-P2.tau",
                  "C-P3", "C-P3.sigma", "C-P6", "C-P6.sigma"]


def main():
    z = np.load(ROOT / "data/standard/results/validation_runs.npz")
    th = {k[3:]: z[k] for k in z.files if k.startswith("th:")}
    c, lo, hi = z["contrast"], *z["obs_ci"]
    bad = c > hi
    T50, sigT, w = (a[:, 0] for a in fragility_from_ieee(th))
    rows = []
    for k in FAILURE_PARAMS + ["T50"]:
        v = T50 if k == "T50" else th.get(k)
        if v is None or np.ptp(v) == 0:
            continue
        rows.append({"param": k, "spearman_with_contrast": round(float(spearmanr(v, c).statistic), 3),
                     "accepted_5_50_95": [round(float(x), 3) for x in np.percentile(v[~bad], [5, 50, 95])],
                     "rejected_5_50_95": [round(float(x), 3) for x in np.percentile(v[bad], [5, 50, 95])] if bad.any() else None})
    rows.sort(key=lambda r: -abs(r["spearman_with_contrast"]))
    # 【中文】按 T50 分档的排除比例 / rejection share by T50 band
    edges = np.percentile(T50, np.linspace(0, 100, 11))
    bands = [{"T50_c": [round(float(a), 2), round(float(b), 2)],
              "share_rejected": round(float(bad[(T50 >= a) & (T50 <= b)].mean()), 3)} for a, b in zip(edges[:-1], edges[1:])]
    # 【中文】使排除比例 ≤ 5% 的最低 T50 门槛 / lowest T50 cut that leaves at most 5% of remaining runs rejected
    cut = None
    for t in np.sort(T50):
        m = T50 >= t
        if bad[m].mean() <= 0.05:
            cut = float(t)
            break
    out = {"runs": int(len(c)), "observed_contrast": round(float(z["observed"]), 1), "observed_ci95": [round(float(lo), 1), round(float(hi), 1)],
           "share_rejected": round(float(bad.mean()), 3), "params": rows, "T50_bands": bands,
           "T50_cut_for_5pct_rejected": round(cut, 2) if cut is not None else None,
           "share_runs_below_cut": round(float((T50 < cut).mean()), 3) if cut is not None else None,
           "note": "Contrast = mean model excess customers out on extreme days minus cool days, per run, 2015–2025 hindcast (2018 excluded)."}
    path = ROOT / "twin/evidence/outage_history_match.json"
    path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("runs", "observed_ci95", "share_rejected", "T50_cut_for_5pct_rejected", "share_runs_below_cut")}))
    for r in rows[:8]:
        print(r)
    for b in bands:
        print(b)


if __name__ == "__main__":
    main()
