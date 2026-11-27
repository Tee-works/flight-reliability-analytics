"""Stage GRID3 NGA Health Facilities v4.0 (Nov 2026, CC BY) from its GeoPackage.

The GeoPackage is SQLite underneath; latitude and longitude are already columns, so the geometry
blob is dropped. Quality flags are kept so the models can decide which points to trust.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "raw" / "grid3" / "GRID3_NGA_health_facility_v4.gpkg"
OUT = ROOT / "staged" / "grid3"
COLS = ["unique_id", "latitude", "longitude", "state_standard", "lga_standard", "ward_standard", "facility_name",
        "facility_level", "facility_type", "facility_ownership", "functional", "gps_accuracy", "issues", "flag_count"]


def run() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(SRC)
    df = pd.read_sql(f"select {', '.join(COLS)} from GRID3_NGA_health_facility_v4", con)
    df.to_parquet(OUT / "health_facilities.parquet", index=False)
    return {"facilities": len(df)}


if __name__ == "__main__":
    print(run())
