"""
【中文】重建 URMA 之前（2014 年以前）热浪的网格气温（2026-12-04）：URMA 2.5 km 分析场从 2014 年才开始，而 Nashville 有记录以来
最热的热浪在 2012 年 6 月底至 7 月初（BNA 日最高 109 °F）。做法（"差值法"）：
1. BNA 机场逐小时观测（Iowa Environmental Mesonet ASOS，raw/asos/）；
2. 2014–2025 年 5–9 月中 BNA 日最高 ≥ 95 °F 的高温日里，每个 URMA 格点相对 BNA 观测的逐时差值（按当地钟点取平均）；
3. 目标年每个格点 = BNA 观测 + 该钟点的高温日差值。
保留了高温日城市热岛、地形的空间格局和日变化，但没有目标年当天的空间变化（风、云）。输出与 URMA 同格式，
写到 raw/urma_reconstructed/，pipeline.temperature 在 URMA 缺年份时读取，并在运行信息里标明"重建"。
    .venv/bin/python scripts/reconstruct_heatwave.py [--year 2012]
输出 raw/urma_reconstructed/urma_t2m_2012.npz、grid 文件，以及 twin/evidence/reconstructed_2012.json（方法与留一年检验）。

Reconstructs a pre-URMA heat wave on the URMA grid: BNA hourly observations plus each cell's mean hot-day offset
from BNA by local hour (2014–2025 days with BNA Tmax >= 95 F). Leave-one-year-out check against URMA itself.
"""
from __future__ import annotations

import argparse
import json
import shutil
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
URMA, OUT = ROOT / "raw/urma", ROOT / "raw/urma_reconstructed"
TZ = "America/Chicago"
HOT_F = 95.0
IEM = ("https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?station=BNA&data=tmpf&year1={y}&month1=5&day1=25"
       "&year2={y}&month2=10&day2=1&tz=Etc/UTC&format=onlycomma&latlon=no&missing=M&trace=T&direct=no&report_type=3")


def asos(path: Path) -> pd.Series:
    """【中文】ASOS 逐小时（:53 观测归到下一个整点，UTC）/ hourly ASOS, the :53 report assigned to the next hour"""
    d = pd.read_csv(path, usecols=["valid", "tmpf"], na_values="M").dropna()
    t = (pd.to_datetime(d["valid"]) + pd.Timedelta(minutes=7)).dt.floor("h").dt.tz_localize("UTC")
    return pd.Series(((d["tmpf"] - 32) / 1.8).to_numpy(), index=t).groupby(level=0).mean()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", type=int, default=2012)
    a = ap.parse_args()
    src = ROOT / f"raw/asos/asos_bna_{a.year}_jun_sep.csv"
    if not src.exists():
        src.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(IEM.format(y=a.year), headers={"User-Agent": "research-client"})
        src.write_bytes(urllib.request.urlopen(req, timeout=300).read())
    obs = asos(ROOT / "raw/asos_bna_hourly.csv")
    target = asos(src)
    # 【中文】高温日格点 − BNA 的逐时差值（只用最新网格的年份，格点一致）/ hot-day offsets on the current grid
    files = sorted(URMA.glob("urma_t2m_*.npz"))
    key = str(np.load(files[-1])["grid"])
    yrs = [f for f in files if str(np.load(f)["grid"]) == key]
    rows = []
    for f in yrs:
        z = np.load(f)
        t = pd.to_datetime(z["time_utc"].astype("datetime64[h]")).tz_localize("UTC")
        v = z["t2m_c"].reshape(len(t), -1)
        b = obs.reindex(t)
        loc = t.tz_convert(TZ)
        tmax = b.groupby(loc.date).transform("max")
        keep = (tmax.to_numpy() >= (HOT_F - 32) / 1.8) & b.notna().to_numpy()
        rows.append(pd.DataFrame(v[keep] - b.to_numpy()[keep, None], index=pd.MultiIndex.from_arrays(
            [np.full(keep.sum(), int(f.stem[-4:])), loc.hour[keep]], names=["year", "hour"])))
    D = pd.concat(rows)
    off = D.groupby(level="hour").mean()                                   # 【中文】24 × 格点 / 24 hours × cells
    # 【中文】留一年检验：用其他年份的差值重建每个高温年，与 URMA 比较 / leave-one-year-out check against URMA
    loyo = []
    for y in sorted(set(D.index.get_level_values("year"))):
        o = D.drop(index=y, level="year").groupby(level="hour").mean()
        d = D.xs(y, level="year")
        err = d.to_numpy() - o.loc[d.index].to_numpy()                     # 【中文】实际差值 − 预测差值 = 重建误差
        loyo.append({"year": int(y), "hours": int(len(d)), "rmse_c": round(float(np.sqrt((err ** 2).mean())), 3),
                     "county_mean_bias_c": round(float(err.mean()), 3)})
    hrs = pd.date_range(f"{a.year}-05-01", f"{a.year}-10-01", freq="h", tz="UTC", inclusive="left")
    tb = target.reindex(hrs).interpolate(limit=6)
    lh = hrs.tz_convert(TZ).hour
    field = tb.to_numpy()[:, None] + off.loc[lh].to_numpy()
    ok = np.isfinite(field).all(1)
    OUT.mkdir(parents=True, exist_ok=True)
    ny, nx = np.load(yrs[-1])["t2m_c"].shape[1:]
    np.savez_compressed(OUT / f"urma_t2m_{a.year}.npz", time_utc=(hrs[ok].tz_convert(None).values.astype("datetime64[h]").astype(np.int64)),
                        t2m_c=field[ok].reshape(-1, ny, nx).astype(np.float32), grid=key,
                        note=f"Reconstructed: BNA ASOS + mean hot-day URMA offset by local hour ({len(yrs)} URMA years)")
    shutil.copy(URMA / f"grid_{key}.json", OUT / f"grid_{key}.json")
    loc = hrs[ok].tz_convert(TZ)
    dmax = pd.Series(field[ok].mean(1), index=loc).groupby(loc.date).max()
    ev = {"method": "BNA ASOS hourly (Iowa Environmental Mesonet) plus each URMA cell's mean offset from BNA by local hour on "
                    f"days with BNA Tmax >= {HOT_F:.0f} F, URMA years {yrs[0].stem[-4:]}–{yrs[-1].stem[-4:]} on grid {key}",
          "source": "https://mesonet.agron.iastate.edu/request/download.phtml (ASOS BNA)", "year": a.year,
          "hot_hours_used": int(len(D)), "hours_written": int(ok.sum()),
          "leave_one_year_out": loyo,
          "loyo_rmse_c_median": round(float(np.median([r["rmse_c"] for r in loyo])), 3),
          "grid_mean_daily_max_top5_c": {str(k): round(float(v), 2) for k, v in dmax.sort_values(ascending=False).head(5).items()},
          "limits": "No same-day spatial variation (wind, cloud, storms); the urban pattern is the 2014–2025 hot-day mean."}
    (ROOT / f"twin/evidence/reconstructed_{a.year}.json").write_text(json.dumps(ev, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in ev.items() if k != "leave_one_year_out"}, indent=1))


if __name__ == "__main__":
    main()
