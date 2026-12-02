"""
【中文】下载 NOAA URMA 2.5 km 逐小时 2 m 气温分析场（AWS 公开数据 noaa-urma-pds，无需账号），只取覆盖 Davidson 县的
网格块，作为模型的气温驱动（2026-12-01 起取代 BNA 机场单站，见 docs/CORE_MODEL.md §0.0b）。

做法：每个小时的分析文件约 85 MB、没有索引；按 GRIB2 记录头逐条跳到 2 m 气温那一条（disc 0, cat 0, num 0,
地面以上 2 m），该记录是简单打包（grid_simple，无位图），所以只按字节范围下载覆盖县域的那几十行，自己解码
（Y = (R + X·2^E) / 10^D）。每种网格第一次出现时下载整条记录，用 eccodes 取经纬度并核对解码结果。
输出 raw/urma/urma_t2m_{年}.npz（逐小时 °C，UTC）与 raw/urma/grid_{网格}.json。
    .venv/bin/python scripts/fetch_urma.py [--years 2014-2025] [--jobs 32]

Fetches NOAA URMA 2.5 km hourly 2 m temperature analyses (public AWS bucket, no account) for a block covering
Davidson County, by byte-range reads of only the needed rows of the simple-packed 2 m temperature message.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import struct
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "raw/urma"
BUCKET = "https://noaa-urma-pds.s3.amazonaws.com"
UA = {"User-Agent": "nashville-heat-twin research contact@example.org"}
# 【中文】Davidson 县外扩的经纬度范围（取网格块用）/ lat-lon box around Davidson County, padded
BOX = (35.90, 36.47, -87.11, -86.45)


def get(url: str, a: int | None = None, b: int | None = None, tries: int = 6) -> bytes:
    h = dict(UA) | ({"Range": f"bytes={a}-{b}"} if a is not None else {})
    for k in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=90).read()
        except urllib.error.HTTPError as e:
            if e.code in (403, 404, 416):
                raise
            time.sleep(1.5 * (k + 1))
        except Exception:
            time.sleep(1.5 * (k + 1))
    raise RuntimeError(f"failed: {url} {a}-{b}")


def sm(b: bytes) -> int:
    """【中文】GRIB 的符号-数值整数 / GRIB sign-magnitude integer"""
    v = int.from_bytes(b, "big")
    top = 1 << (8 * len(b) - 1)
    return -(v & (top - 1)) if v & top else v


def find_t2m(url: str) -> dict:
    """【中文】逐条读记录头，找到 2 m 气温并解析第 3、5、6 段 / walk message headers to the 2 m temperature"""
    off = 0
    for _ in range(40):
        h = get(url, off, off + 1499)
        if h[:4] != b"GRIB":
            break
        L = struct.unpack(">Q", h[8:16])[0]
        p, secs = 16, {}
        while p < len(h) - 5:
            sl, sn = struct.unpack(">I", h[p:p + 4])[0], h[p + 4]
            secs[sn] = (p, sl)
            if sn == 7:
                break
            p += sl
        s4 = h[secs[4][0]:] if 4 in secs else b""
        if h[6] == 0 and s4 and (s4[9], s4[10], s4[22], struct.unpack(">I", s4[24:28])[0]) == (0, 0, 103, 2):
            if 7 not in secs:
                raise RuntimeError("header too long")
            s3, s5, s6 = (h[secs[k][0]:secs[k][0] + secs[k][1]] for k in (3, 5, 6))
            assert struct.unpack(">H", s3[12:14])[0] == 30, "expected Lambert grid (3.30)"
            assert struct.unpack(">H", s5[9:11])[0] == 0, "expected simple packing (5.0)"
            assert s6[5] == 255, "bitmap present"
            return {"Nx": struct.unpack(">I", s3[30:34])[0], "Ny": struct.unpack(">I", s3[34:38])[0],
                    "La1": sm(s3[38:42]), "Lo1": struct.unpack(">I", s3[42:46])[0], "scan": s3[64],
                    "R": struct.unpack(">f", s5[11:15])[0], "E": sm(s5[15:17]), "D": sm(s5[17:19]), "nb": s5[19],
                    "data": off + secs[7][0] + 5, "msg": (off, off + L - 1)}
        off += L
    raise RuntimeError(f"2 m temperature not found in {url}")


def decode_rows(raw: bytes, first_bit: int, n: int, nb: int) -> np.ndarray:
    bits = np.unpackbits(np.frombuffer(raw, np.uint8))[first_bit:first_bit + n * nb].reshape(n, nb)
    return bits.astype(np.int64) @ (1 << np.arange(nb - 1, -1, -1, dtype=np.int64))


GRIDS: dict = {}
LOCK = threading.Lock()


def grid_for(url: str, m: dict) -> dict:
    """【中文】每种网格只做一次：下载整条记录，eccodes 取经纬度，定出县域网格块 / once per grid"""
    key = f"{m['Nx']}x{m['Ny']}_{m['La1']}_{m['Lo1']}"
    with LOCK:
        if key in GRIDS:
            return GRIDS[key]
        import eccodes
        full = get(url, *m["msg"])
        g = eccodes.codes_new_from_message(full)
        lat = eccodes.codes_get_array(g, "latitudes").reshape(m["Ny"], m["Nx"])
        lon = eccodes.codes_get_array(g, "longitudes").reshape(m["Ny"], m["Nx"])
        lon = np.where(lon > 180, lon - 360, lon)
        vals = eccodes.codes_get_values(g).reshape(m["Ny"], m["Nx"])
        assert eccodes.codes_get(g, "jScansPositively") == 1 and eccodes.codes_get(g, "iScansNegatively") == 0
        inb = (lat >= BOX[0]) & (lat <= BOX[1]) & (lon >= BOX[2]) & (lon <= BOX[3])
        j, i = np.where(inb)
        blk = {"key": key, "j0": int(j.min()), "j1": int(j.max()), "i0": int(i.min()), "i1": int(i.max())}
        sl = (slice(blk["j0"], blk["j1"] + 1), slice(blk["i0"], blk["i1"] + 1))
        blk["lat"], blk["lon"] = lat[sl].round(5).tolist(), lon[sl].round(5).tolist()
        # 【中文】核对：按字节范围解码的结果与 eccodes 一致 / check the byte-range decoder against eccodes
        mine = fetch_block(url, m, blk)
        err = float(np.abs(mine - (vals[sl] - 273.15)).max())
        assert err < 0.02, f"decoder mismatch {err}"
        blk["check_max_abs_err_c"] = round(err, 4)
        GRIDS[key] = blk
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / f"grid_{key}.json").write_text(json.dumps(blk))
        print(f"[urma] new grid {key}: block rows {blk['j0']}–{blk['j1']}, cols {blk['i0']}–{blk['i1']}, decoder check {err:.4f} °C", flush=True)
        return blk


def fetch_block(url: str, m: dict, blk: dict) -> np.ndarray:
    Nx, nb = m["Nx"], m["nb"]
    k0, k1 = blk["j0"] * Nx, (blk["j1"] + 1) * Nx          # 【中文】整行下载 / whole rows
    b0, b1 = (k0 * nb) // 8, -(-(k1 * nb) // 8)
    raw = get(url, m["data"] + b0, m["data"] + b1 - 1)
    X = decode_rows(raw, k0 * nb - b0 * 8, k1 - k0, nb).reshape(-1, Nx)[:, blk["i0"]:blk["i1"] + 1]
    return ((m["R"] + X * 2.0 ** m["E"]) / 10.0 ** m["D"] - 273.15).astype(np.float32)


def keys_for_day(day: dt.date) -> dict:
    s = get(f"{BUCKET}/?list-type=2&prefix=urma2p5.{day:%Y%m%d}/&max-keys=1000").decode()
    import re
    out = {}
    for k in re.findall(r"<Key>(urma2p5\.\d{8}/urma2p5\.t(\d\d)z\.2dvaranl_ndfd\.grb2[^<]*)</Key>", s):
        if not k[0].endswith(".idx"):
            out[int(k[1])] = k[0]
    return out


def one_hour(t: dt.datetime, key: str | None):
    if key is None:
        return t, None, None
    url = f"{BUCKET}/{key}"
    try:
        m = find_t2m(url)
        blk = grid_for(url, m)
        return t, blk["key"], fetch_block(url, m, blk)
    except Exception as e:
        print(f"[urma] {t:%Y-%m-%d %H}Z failed: {e}", flush=True)
        return t, None, None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", default="2014-2025")
    ap.add_argument("--jobs", type=int, default=32)
    a = ap.parse_args(argv)
    y0, _, y1 = a.years.partition("-")
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("grid_*.json"):
        g = json.loads(f.read_text())
        GRIDS[g["key"]] = g
    for y in range(int(y0), int(y1 or y0) + 1):
        path = OUT / f"urma_t2m_{y}.npz"
        if path.exists():
            print(f"[urma] {y}: exists, skipped")
            continue
        t0 = time.time()
        # 【中文】UTC 4 月 30 日至 10 月 1 日，覆盖当地 5–9 月（B 线校准用 5–9 月）/ UTC 30 Apr – 1 Oct covers local May–September
        days = [dt.date(y, 4, 30) + dt.timedelta(d) for d in range(155)]
        with ThreadPoolExecutor(8) as ex:
            dk = dict(zip(days, ex.map(keys_for_day, days)))
        hours = [(dt.datetime(d.year, d.month, d.day, h), dk[d].get(h)) for d in days for h in range(24)]
        with ThreadPoolExecutor(a.jobs) as ex:
            res = list(ex.map(lambda x: one_hour(*x), hours))
        keys = {k for _, k, _ in res if k}
        if len(keys) > 1:
            # 【中文】同一年出现两种网格时按经纬度最近格点对齐到第一种 / two grids in one year: align by nearest cell
            print(f"[urma] {y}: grids {keys}; aligning to the most common one")
        main_key = max(keys, key=lambda k: sum(1 for _, kk, _ in res if kk == k))
        g = GRIDS[main_key]
        shape = (len(g["lat"]), len(g["lat"][0]))
        arr = np.full((len(res),) + shape, np.nan, np.float32)
        for n, (t, k, v) in enumerate(res):
            if v is None:
                continue
            if k == main_key:
                arr[n] = v
            else:
                o = GRIDS[k]
                la, lo = np.array(o["lat"]).ravel(), np.array(o["lon"]).ravel()
                tl, tn = np.array(g["lat"]), np.array(g["lon"])
                idx = np.argmin((la[None, :] - tl.ravel()[:, None]) ** 2 + (lo[None, :] - tn.ravel()[:, None]) ** 2, axis=1)
                arr[n] = v.ravel()[idx].reshape(shape)
        times = np.array([np.datetime64(t, "h") for t, _, _ in res])
        np.savez_compressed(path, time_utc=times.astype("datetime64[h]").astype(np.int64), t2m_c=arr, grid=main_key)
        miss = int(np.isnan(arr[:, 0, 0]).sum())
        print(f"[urma] {y}: {len(res)} hours, {miss} missing, {time.time() - t0:.0f} s → {path.relative_to(ROOT)}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
