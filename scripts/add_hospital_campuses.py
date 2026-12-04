"""
【中文】CMS 医院名单按 CCN（认证号）一条记录。Ascension Saint Thomas 的 West（4220 Harding Rd）和 Midtown（2000 Church St）
两个院区自 2020 年起共用 CCN 440082，名单里只有 West 的位置。本脚本把 Midtown 院区作为单独一条加入
raw/health/hospitals.geojson（ID 440082-MT），可重复运行。之后需要重跑 pipeline.build。
来源：Midtown 原 CCN 440133（2019 年前单独上报，NBER 存档的 CMS 文件）；TN 卫生部 CON 申请 CN2602-004 Table 1B2
（JAR 2024：Midtown 急诊 58,656 人次、32 间诊室；West 37,452、27 间）；地址经美国人口普查局地理编码。

CMS lists hospitals by CCN. Saint Thomas West and Saint Thomas Midtown have reported under one CCN (440082) since
2020, so the list only has the West location. This adds the Midtown campus as its own record (ID 440082-MT); rerun
pipeline.build afterwards.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "raw/health/hospitals.geojson"
MIDTOWN = {"Facility ID": "440082-MT", "Facility Name": "ASCENSION SAINT THOMAS HOSPITAL MIDTOWN",
           "Address": "2000 CHURCH ST", "City/Town": "NASHVILLE", "State": "TN", "ZIP Code": 37203,
           "County/Parish": "DAVIDSON", "Hospital Type": "Acute Care Hospitals",
           "Hospital Ownership": "Voluntary non-profit - Church", "Emergency Services": "Yes", "zcta5": "37203",
           "lat": 36.153418411603, "lon": -86.800932476432,
           "note": "Campus of CCN 440082 (former CCN 440133); location geocoded with the US Census geocoder"}


def main():
    d = json.loads(F.read_text())
    d["features"] = [f for f in d["features"] if f["properties"].get("Facility ID") != MIDTOWN["Facility ID"]]
    d["features"].append({"type": "Feature", "properties": MIDTOWN,
                          "geometry": {"type": "Point", "coordinates": [MIDTOWN["lon"], MIDTOWN["lat"]]}})
    F.write_text(json.dumps(d), encoding="utf-8")
    print(f"{len(d['features'])} hospitals → {F.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
