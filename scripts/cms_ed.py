"""
【中文】CMS Timely and Effective Care（医院）中的急诊指标：每家模型医院的年急诊人次（OP-22 的分母 = 全部急诊就诊者）、
急诊停留时间中位数（OP-18b：到达→离开，出院回家的病人，分钟）、精神科病人停留时间（OP-18c）、未就诊离开比例（OP-22）、
急诊量档次（EDV）。全美和田纳西的分布作为对照。
    .venv/bin/python scripts/cms_ed.py [--csv raw/cms_ed/tec_2026-10.csv]
输出 twin/evidence/cms_ed.json。

ED measures from CMS Timely and Effective Care - Hospital for the model's hospitals: annual ED patients (OP-22
denominator), median ED arrival-to-departure time for discharged patients (OP-18b), OP-18c, left without being seen
(OP-22), volume category (EDV); national and Tennessee distributions for context.
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics as st
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
URL = ("https://data.cms.gov/provider-data/sites/default/files/resources/"
       "0437b5494ac61507ad90f2af6b8085a7_1792599910/Timely_and_Effective_Care-Hospital.csv")
UA = "nashville-heat-twin research (contact@example.org)"
MEASURES = ("EDV", "OP_18a", "OP_18b", "OP_18c", "OP_22", "OP_23")


def num(x):
    try:
        return float(x.replace(",", ""))
    except (AttributeError, ValueError):
        return None


def model_hospitals() -> dict:
    import pandas as pd
    a = pd.read_parquet(ROOT / "data/standard/assets.parquet")
    h = a[a.asset_type == "hospital"]
    return {r.asset_id.split(":", 1)[1]: json.loads(r.attributes) for r in h.itertuples()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default="raw/cms_ed/tec_2026-10.csv")
    a = ap.parse_args()
    path = ROOT / a.csv
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(URL, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=600) as r:
            path.write_bytes(r.read())
    hosp = model_hospitals()
    per, nat, tn = {}, {m: [] for m in ("OP_18b", "OP_22")}, {m: [] for m in ("OP_18b", "OP_22")}
    period = {}
    for r in csv.DictReader(open(path, encoding="utf-8-sig")):
        m = r["Measure ID"]
        if m not in MEASURES:
            continue
        period[m] = f'{r["Start Date"]}–{r["End Date"]}'
        if m in nat and num(r["Score"]) is not None:
            nat[m].append(num(r["Score"]))
            if r["State"] == "TN":
                tn[m].append(num(r["Score"]))
        fid = r["Facility ID"]
        if fid in hosp:
            d = per.setdefault(fid, {"name": r["Facility Name"], "emergency_services": hosp[fid].get("Emergency Services")})
            d[m] = r["Score"] if m == "EDV" else num(r["Score"])
            if m == "OP_22":
                d["ed_patients"] = num(r["Sample"])     # 【中文】OP-22 分母 = 全年急诊就诊人数 / denominator = all ED patients
            if m.startswith("OP_18"):
                d[m + "_n"] = num(r["Sample"])
    for fid in hosp:
        per.setdefault(fid, {"name": hosp[fid].get("Facility Name"), "emergency_services": hosp[fid].get("Emergency Services"),
                             "note": "not in the CMS file"})
    q = lambda v: {"n": len(v), "p25": st.quantiles(v, n=4)[0], "median": st.median(v), "p75": st.quantiles(v, n=4)[2]}  # noqa: E731
    ed = {k: v for k, v in per.items() if v.get("ed_patients")}
    tot = sum(v["ed_patients"] for v in ed.values())
    w18 = sum(v["ed_patients"] * v["OP_18b"] for v in ed.values() if v.get("OP_18b")) / sum(
        v["ed_patients"] for v in ed.values() if v.get("OP_18b"))
    out = {"source": "CMS Provider Data, Timely and Effective Care - Hospital (dataset yv7e-xc69), file of 2026-10-19",
           "url": URL, "period": period, "hospitals": per,
           "summary": {"ed_patients_reported": tot, "ed_patients_per_day_reported": tot / 366,
                       "hospitals_with_volume": sorted(ed), "op18b_volume_weighted_min": w18},
           "national": {m: q(v) for m, v in nat.items()}, "tennessee": {m: q(v) for m, v in tn.items()}}
    dst = ROOT / "twin/evidence/cms_ed.json"
    dst.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out["summary"], indent=1), json.dumps(out["national"]), json.dumps(out["tennessee"]), sep="\n")
    for k, v in per.items():
        print(k, v.get("name"), v.get("EDV"), v.get("ed_patients"), v.get("OP_18b"), v.get("OP_22"), v.get("note", ""))


if __name__ == "__main__":
    main()
