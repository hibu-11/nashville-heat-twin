"""Download Metro Nashville police-reported traffic crashes (public ArcGIS feature service of
data.nashville.gov, item 1df26ca05f3f407e95ab5a4fc013eab7) into data/crashes_raw.parquet.

Only the fields needed for aggregate analysis are requested (no officer name). The raw file stays in
data/ and is never published; the report and JSON contain aggregates only.

    ~/Downloads/nashville-heat-twin/.venv/bin/python validation/heat_crashes/fetch_crashes.py
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

HERE = Path(__file__).resolve().parent
OUT = HERE / "data"
URL = "https://services2.arcgis.com/HdTo6HJqh92wn4D8/arcgis/rest/services/Traffic_Accidents_2/FeatureServer/0/query"
UA = {"User-Agent": "nashville-heat-twin research contact@example.org"}
FIELDS = ["ObjectId", "Accident_Number", "Date_and_Time", "Number_of_Motor_Vehicles", "Number_of_Injuries",
          "Number_of_Fatalities", "Property_Damage", "Hit_and_Run", "Collision_Type_Description",
          "Weather_Description", "Illumination_Description", "HarmfulDescriptions", "Precinct", "Lat", "Long"]


def main():
    OUT.mkdir(exist_ok=True)
    rows, last = [], -1
    while True:
        p = {"where": f"ObjectId > {last}", "outFields": ",".join(FIELDS), "orderByFields": "ObjectId ASC",
             "resultRecordCount": 2000, "returnGeometry": "false", "f": "json"}
        for attempt in range(5):
            try:
                r = requests.get(URL, params=p, headers=UA, timeout=120)
                r.raise_for_status()
                d = r.json()
                break
            except Exception as e:  # noqa: BLE001
                print("retry", attempt, e)
                time.sleep(5 * (attempt + 1))
        feats = d.get("features", [])
        if not feats:
            break
        rows += [f["attributes"] for f in feats]
        last = feats[-1]["attributes"]["ObjectId"]
        print(len(rows), end="\r", flush=True)
    df = pd.DataFrame(rows)
    df["Date_and_Time"] = pd.to_datetime(df["Date_and_Time"], unit="ms", utc=True)
    df.to_parquet(OUT / "crashes_raw.parquet", index=False)
    meta = {"source": "Metro Nashville Open Data, Traffic Accidents (MNPD), ArcGIS item 1df26ca05f3f407e95ab5a4fc013eab7",
            "url": URL, "retrieved_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "records": len(df), "fields": FIELDS,
            "date_min_utc": str(df["Date_and_Time"].min()), "date_max_utc": str(df["Date_and_Time"].max())}
    (OUT / "crashes_manifest.json").write_text(json.dumps(meta, indent=1))
    print("\n", meta)


if __name__ == "__main__":
    main()
