"""
【中文】尾部统计及其不确定性（2026-12-04）。研究重点是极端值，而最坏 0.1% 在 2,000 次运行里只有 2 次，数字本身不稳，
所以每个尾部统计都给自助法（bootstrap，对运行重抽样）95% 区间，并给出落在尾部的运行次数。
- p95 / p99 / p99.9：分位数；
- 最坏 5% / 1% / 0.1%：分位数以上运行的平均（条件尾部期望，CVaR）。

Tail statistics with bootstrap intervals: quantiles and conditional tail means (worst 5% / 1% / 0.1%), each with a
95% interval from resampling runs, and the number of runs in each tail.
"""
from __future__ import annotations

import numpy as np

QUANTS = {"p95": 95, "p99": 99, "p999": 99.9}
WORST = {"worst5": 95, "worst1": 99, "worst01": 99.9}


def _stats(x: np.ndarray) -> dict:
    out = {k: float(np.percentile(x, p)) for k, p in QUANTS.items()}
    for k, p in WORST.items():
        out[k] = float(x[x >= np.percentile(x, p)].mean())
    return out


def tail_stats(t, boot: int = 1000, seed: int = 0, nd: int = 2) -> dict:
    """【中文】尾部统计 + 自助法 95% 区间 + 尾部运行次数 / tail statistics, bootstrap 95% intervals and tail run counts"""
    t = np.asarray(t, float)
    t = t[np.isfinite(t)]
    n = len(t)
    est = _stats(t)
    rng = np.random.default_rng(seed)
    B = np.array([list(_stats(t[rng.integers(0, n, n)]).values()) for _ in range(boot)])
    lo, hi = np.percentile(B, [2.5, 97.5], axis=0)
    out = {}
    for i, k in enumerate(est):
        out[k] = round(est[k], nd)
        out[k + "_ci"] = [round(float(lo[i]), nd), round(float(hi[i]), nd)]
    out["tail_runs"] = {k: int(round(n * (100 - p) / 100)) for k, p in WORST.items()}
    out["runs"] = n
    return out
