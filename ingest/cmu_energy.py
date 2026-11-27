"""Stage the CMU package-delivery energy dataset (Rodrigues et al., Scientific Data 2021, CC BY 4.0).

209 real flights of a DJI Matrice 100 with 0, 250 or 500 g payloads at set speeds and altitudes,
with an onboard anemometer and battery current/voltage at ~10 Hz. Ground tests (routes A1-A3) are
kept in the parameters table and filtered out downstream.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "raw" / "cmu_energy"
OUT = ROOT / "staged" / "cmu"


def run() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    params = pd.read_csv(SRC / "parameters.csv")
    params.to_parquet(OUT / "flight_parameters.parquet", index=False)
    parts = []
    for f in sorted((SRC / "flights").glob("*.csv"), key=lambda p: int(p.stem)):
        df = pd.read_csv(f)
        df.insert(0, "flight", int(f.stem))
        parts.append(df)
    samples = pd.concat(parts, ignore_index=True)
    samples.to_parquet(OUT / "flight_samples.parquet", index=False)
    return {"flights": len(params), "samples": len(samples)}


if __name__ == "__main__":
    print(run())
