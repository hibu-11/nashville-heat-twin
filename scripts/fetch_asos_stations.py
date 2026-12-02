"""
【中文】下载 Nashville 周边 ASOS 站逐小时气温（Iowa Environmental Mesonet），用于检验网格气温场（V6）：
JWN（John C. Tune 机场，县内西北）、MQY（Smyrna，县东南外约 20 km）、BNA（县内东南，URMA 同化站）。
    .venv/bin/python scripts/fetch_asos_stations.py [--start 2015-06-01 --end 2025-08-31]
输出 raw/asos_stations_hourly.csv（不进 git）。

Hourly air temperature at nearby ASOS stations (IEM) for checking the gridded temperature field (V6).
"""
from __future__ import annotations

import argparse
import datetime as dt
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UA = "nashville-heat-twin research (contact@example.org)"
STATIONS = ["JWN", "MQY", "BNA"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2014-06-01")
    ap.add_argument("--end", default="2025-08-31")
    a = ap.parse_args()
    s, e = dt.date.fromisoformat(a.start), dt.date.fromisoformat(a.end) + dt.timedelta(days=1)
    params = {"station": STATIONS, "data": ["tmpf"], "tz": "Etc/UTC", "format": "onlycomma", "latlon": "yes", "missing": "M",
              "report_type": "3", "year1": s.year, "month1": s.month, "day1": s.day, "year2": e.year, "month2": e.month, "day2": e.day}
    url = "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?" + urllib.parse.urlencode(params, doseq=True)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=900) as r:
        text = r.read().decode()
    out = ROOT / "raw/asos_stations_hourly.csv"
    out.write_text(text, encoding="utf-8")
    print(f"{text.count(chr(10)) - 1} rows → {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
