"""
【中文】模型的气温驱动（2026-12-01 起）：网格化逐小时 2 m 气温场，取代 BNA 机场单站与 2022 走航修正。
当前来源是 NOAA URMA 2.5 km 分析场（scripts/fetch_urma.py → raw/urma/）；以后由专业大气模型（如城市 WRF）的逐小时输出
替换，只需按同样格式写文件并在 datasets.yaml 的 project.temperature 里登记：

    raw/<dir>/<prefix>_{年}.npz：time_utc（int64，小时，自 1970）、t2m_c（时间, ny, nx，°C）、grid（网格键）
    raw/<dir>/grid_<网格键>.json：lat、lon（ny × nx 的格点中心）

变电站取所在格点的值（最近格点）；供电分区和全县取面积加权平均（在多边形内按 400 m 间距布点，每点落到最近格点）。
返回的逐小时序列与 pipeline 其他部分使用的 BNA 序列同形状：Ta（全县平均）、Ta_sub（小时 × 变电站）、Ta_zone（小时 × 分区）。

Gridded hourly 2 m air temperature driving the model (from 2026-12-01), replacing the single BNA airport record and
the 2022 traverse offsets. Source today: NOAA URMA 2.5 km analysis; later a professional atmospheric model written in
the same file format. Substations take their cell, zones and the county an area-weighted mean.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

from .build import ROOT

DEFAULT = {"source": "urma", "dir": "raw/urma", "prefix": "urma_t2m", "reconstructed_dir": "raw/urma_reconstructed",
           "title": "NOAA URMA 2.5 km hourly 2 m temperature analysis", "citation": "noaa_urma"}
RECONSTRUCTED: set[int] = set()     # 【中文】本次运行用到的重建年份 / reconstructed years used in this process
SAMPLE_M = 400.0
METRIC_CRS = 32616


def spec(cfg: dict | None = None) -> dict:
    t = ((cfg or {}).get("project") or {}).get("temperature")
    return DEFAULT | (t or {})


@lru_cache(maxsize=None)
def _grid(dirname: str, key: str) -> tuple[np.ndarray, np.ndarray]:
    g = json.loads((ROOT / dirname / f"grid_{key}.json").read_text())
    return np.asarray(g["lat"], float), np.asarray(g["lon"], float)


@lru_cache(maxsize=None)
def _year(dirname: str, prefix: str, year: int):
    p = ROOT / dirname / f"{prefix}_{year}.npz"
    if not p.exists():
        return None
    z = np.load(p)
    t = pd.to_datetime(z["time_utc"].astype("datetime64[h]")).tz_localize("UTC")
    return t, z["t2m_c"].reshape(len(t), -1), str(z["grid"])


def _weights(geoms: list, lat: np.ndarray, lon: np.ndarray, crs) -> np.ndarray:
    """【中文】每个几何体对各格点的面积权重（行和为 1）/ area weights of each geometry over grid cells"""
    cells = np.c_[lat.ravel(), lon.ravel()]
    coslat = np.cos(np.radians(cells[:, 0].mean()))
    gs = gpd.GeoSeries(geoms, crs=crs).to_crs(METRIC_CRS)
    W = np.zeros((len(gs), len(cells)))
    for n, g in enumerate(gs):
        if g.geom_type in ("Point", "MultiPoint"):
            pts = [g.centroid]
        else:
            x0, y0, x1, y1 = g.bounds
            xs, ys = np.meshgrid(np.arange(x0 + SAMPLE_M / 2, x1, SAMPLE_M), np.arange(y0 + SAMPLE_M / 2, y1, SAMPLE_M))
            cand = gpd.GeoSeries(gpd.points_from_xy(xs.ravel(), ys.ravel()), crs=METRIC_CRS)
            pts = list(cand[cand.within(g)]) or [g.representative_point()]
        ll = gpd.GeoSeries(pts, crs=METRIC_CRS).to_crs(4326)
        q = np.c_[ll.y.to_numpy(), ll.x.to_numpy()]
        d = (q[:, None, 0] - cells[None, :, 0]) ** 2 + ((q[:, None, 1] - cells[None, :, 1]) * coslat) ** 2
        np.add.at(W[n], d.argmin(1), 1.0)
        W[n] /= W[n].sum()
    return W


def _county_geom():
    return gpd.read_parquet(ROOT / "raw/davidson_county.parquet").to_crs(4326).geometry.union_all()


def series(hours: pd.DatetimeIndex, geoms: list, crs, cfg: dict | None = None) -> np.ndarray:
    """【中文】给定几何体的逐小时气温（小时 × 几何体），缺测按时间线性插值 / hourly temperature per geometry"""
    sp = spec(cfg)
    hours = pd.DatetimeIndex(hours).tz_convert("UTC")
    parts, cache = [], {}
    for y in sorted(set(hours.year)):
        gdir = sp["dir"]
        d = _year(gdir, sp["prefix"], int(y))
        if d is None and sp.get("reconstructed_dir"):
            # 【中文】URMA 之前的年份：读取重建的网格气温（scripts/reconstruct_heatwave.py）/ pre-URMA years: reconstructed field
            gdir = sp["reconstructed_dir"]
            d = _year(gdir, sp["prefix"], int(y))
            if d is not None:
                RECONSTRUCTED.add(int(y))
        if d is None:
            raise FileNotFoundError(f"{sp['dir']}/{sp['prefix']}_{y}.npz missing: run scripts/fetch_urma.py --years {y}"
                                    f" (before 2014: scripts/reconstruct_heatwave.py --year {y})")
        t, v, key = d
        if key not in cache:
            cache[key] = _weights(geoms, *_grid(gdir, key), crs)
        parts.append(pd.DataFrame(v @ cache[key].T, index=t))
    df = pd.concat(parts)
    df = df[~df.index.duplicated()].sort_index()
    out = df.reindex(df.index.union(hours)).interpolate(method="time", limit_direction="both").reindex(hours)
    return out.to_numpy()


def county_hourly(hours: pd.DatetimeIndex, cfg: dict | None = None) -> pd.Series:
    """【中文】全县面积平均的逐小时气温（UTC 索引）/ county area-mean hourly temperature"""
    hours = pd.DatetimeIndex(hours).tz_convert("UTC")
    return pd.Series(series(hours, [_county_geom()], 4326, cfg)[:, 0], index=hours)


def temperature_inputs(cfg, assets, net, hours, tz):
    """【中文】模型输入：Ta（全县平均，小时）、Ta_sub（小时 × 变电站）、Ta_zone（小时 × 分区）、说明
    Model inputs: county mean Ta (H,), Ta_sub (H, S), Ta_zone (H, Z) and an info dict."""
    sp = spec(cfg)
    geom = assets.set_index("asset_id").geometry
    subs = list(geom.loc[net.sid].centroid.values)
    zones = list(geom.loc[net.zone_id].values)
    allg = [_county_geom()] + list(gpd.GeoSeries(subs + zones, crs=assets.crs).to_crs(4326))
    X = series(hours, allg, 4326, cfg)
    S = len(subs)
    Ta, Ta_sub, Ta_zone = X[:, 0], X[:, 1:1 + S], X[:, 1 + S:]
    info = {"method": f"{sp['title']} (pipeline.temperature): substations take their grid cell, zones and the county an area-weighted mean",
            "source": sp["source"], "dir": sp["dir"],
            "station_minus_county_c": {"min": round(float((Ta_sub - Ta[:, None]).mean(0).min()), 2), "max": round(float((Ta_sub - Ta[:, None]).mean(0).max()), 2)},
            "zone_minus_county_c": {"min": round(float((Ta_zone - Ta[:, None]).mean(0).min()), 2), "max": round(float((Ta_zone - Ta[:, None]).mean(0).max()), 2)}}
    yrs = sorted(set(pd.DatetimeIndex(hours).year) & RECONSTRUCTED)
    if yrs:
        info["reconstructed_years"] = yrs
        info["method"] += (f"; {', '.join(map(str, yrs))} reconstructed before URMA (BNA ASOS + hot-day URMA offsets, "
                           "scripts/reconstruct_heatwave.py)")
    return Ta, Ta_sub, Ta_zone, info


def model_temperatures(cfg, assets, net, Ta_bna, hours, tz, mode: str = "grid"):
    """【中文】模型统一入口：mode = "grid"（默认，网格气温场）或 "bna"（旧做法：BNA 单站 + 2022 走航修正，仅供对比）。
    Single entry point: "grid" (default) or "bna" (former BNA series plus 2022 traverse offsets, for comparison)."""
    if mode == "bna":
        from .cascade import air_field_temperatures
        Ta_sub, Ta_zone, info = air_field_temperatures(cfg, assets, net, Ta_bna, hours, tz, "on")
        return np.asarray(Ta_bna, float), Ta_sub, Ta_zone, info | {"source": "bna"}
    return temperature_inputs(cfg, assets, net, hours, tz)


def available_years(cfg: dict | None = None) -> list[int]:
    sp = spec(cfg)
    return sorted(int(p.stem.rsplit("_", 1)[1]) for p in (ROOT / sp["dir"]).glob(f"{sp['prefix']}_*.npz"))


def county_hourly_warm(index: pd.DatetimeIndex, cfg: dict | None = None) -> pd.Series:
    """【中文】只取 5–9 月且有数据的年份的小时，返回全县平均气温（其他小时为 NaN）/ county mean for May–Sep hours with data"""
    idx = pd.DatetimeIndex(index).tz_convert("UTC")
    lt = idx.tz_convert("America/Chicago")
    keep = lt.month.isin([5, 6, 7, 8, 9]) & np.isin(idx.year, available_years(cfg))
    out = pd.Series(np.nan, index=idx)
    if keep.any():
        out[keep] = county_hourly(idx[keep], cfg).to_numpy()
    return out
