"""
【中文】极端风暴停电的证据（2026-12-04）：2020 年 5 月 3 日 Nashville 强风暴（derecho）是 2014–2025 年 EAGLE-I 中
Davidson 县最大的停电事件之一。从 EAGLE-I 15 分钟停电户数（减去 7 天滚动中位数背景）得到：
- 峰值停电户数及占 NES 用户总数的比例；
- 恢复曲线：从停电超过峰值一半的时刻起，每小时仍停电的户数 / 峰值，取累计最小值（去掉之后其他小事件造成的回升）。
  这条曲线就是"每户停电时长"的经验生存函数 S(t)，供 pipeline.core --compound --storm derecho2020 抽样停电时长。
    .venv/bin/python scripts/derecho_outage.py
输出 twin/evidence/derecho_2020.json（只含汇总值）。

Evidence for a derecho-scale storm outage: peak share of customers out and the empirical restoration (survival) curve
of the 3 May 2020 Nashville derecho from EAGLE-I, used by pipeline.core --compound --storm derecho2020.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
EVENT = ("2020-05-03", "2020-05-13")


def main():
    cfg = yaml.safe_load((ROOT / "datasets.yaml").read_text(encoding="utf-8"))
    oc = next(d for d in cfg["datasets"] if d["id"] == "eaglei_davidson")
    n_cust = float(oc["customers_total"])
    e = pd.read_csv(ROOT / "raw/eaglei/eaglei_davidson_2014_2025.csv", parse_dates=["run_start_time"])
    s = e.set_index(pd.DatetimeIndex(e["run_start_time"]).tz_localize("UTC").tz_convert("America/Chicago"))["customers_out"]
    s = s.resample("15min").max()
    bg = s.ffill().rolling("7D", min_periods=96).median().shift(96 * 7).fillna(0)   # 【中文】事件前一周的背景 / background before the event
    w = (s - bg).clip(lower=0)[EVENT[0]:EVENT[1]].ffill()
    t0 = w.index[np.argmax(w.to_numpy() >= 0.5 * float(w.max()))]
    # 【中文】峰值取开始后 24 小时内的最大值；5 月 5 日的回升是另一轮事件或上报变化，不计入 / peak within 24 h of the start
    peak = float(w[t0:t0 + pd.Timedelta(hours=24)].max())
    h = w[t0:].resample("1h").mean()
    surv = np.minimum.accumulate(np.clip(h.to_numpy() / peak, 0, 1))
    surv = surv[: int(np.argmax(surv < 0.005)) + 1] if (surv < 0.005).any() else surv
    q = lambda p: int(np.argmax(surv <= p)) if (surv <= p).any() else len(surv)  # noqa: E731
    out = {"source": "EAGLE-I county customers out (eaglei2023), Davidson FIPS 47037, minus the median of the week before; "
                     "3 May 2020 Nashville derecho",
           "customers_total": n_cust, "peak_customers": int(peak), "peak_share": round(peak / n_cust, 4),
           "start_local": str(t0), "hours_to_half": q(0.5), "hours_to_10pct": q(0.1), "hours_to_1pct": q(0.01),
           "survival_hourly": [round(float(x), 4) for x in surv],
           "note": "Peak = maximum within 24 h of the start (a second rise on 5 May is left out). Survival = share of peak customers "
                   "still out each hour after the outage first exceeded half its peak, "
                   "running minimum. Used as the per-station outage duration distribution in the derecho stress test."}
    (ROOT / "twin/evidence/derecho_2020.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "survival_hourly"}, indent=1))


if __name__ == "__main__":
    main()
