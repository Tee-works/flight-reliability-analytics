"""Create the Snowflake objects and load the staged Parquet files into RAW.

Connection: a named connection in ~/.snowflake/connections.toml (SNOWFLAKE_CONNECTION, default "finops").
No credentials live in this repo. The warehouse is X-Small with a 60-second auto-suspend.
"""
from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
import snowflake.connector
from snowflake.connector.pandas_tools import write_pandas

ROOT = Path(__file__).resolve().parents[1]
STAGED = ROOT / "staged"
DATABASE, WAREHOUSE = "FLIGHT_RELIABILITY", "FLIGHT_WH"

TABLES = {
    "ALFA_FLIGHTS": "alfa/flights.parquet",
    "ALFA_FAULT_STATUS": "alfa/fault_status.parquet",
    "ALFA_ROLL": "alfa/roll.parquet",
    "ALFA_PITCH": "alfa/pitch.parquet",
    "ALFA_YAW": "alfa/yaw.parquet",
    "ALFA_AIRSPEED": "alfa/airspeed.parquet",
    "ALFA_NAV_ERRORS": "alfa/nav_errors.parquet",
    "ALFA_VFR_HUD": "alfa/vfr_hud.parquet",
    "ALFA_WIND": "alfa/wind.parquet",
    "CMU_FLIGHT_PARAMETERS": "cmu/flight_parameters.parquet",
    "CMU_FLIGHT_SAMPLES": "cmu/flight_samples.parquet",
    "GRID3_HEALTH_FACILITIES": "grid3/health_facilities.parquet",
}


def main() -> None:
    con = snowflake.connector.connect(connection_name=os.environ.get("SNOWFLAKE_CONNECTION", "finops"))
    cur = con.cursor()
    for sql in [
        f"create warehouse if not exists {WAREHOUSE} warehouse_size = xsmall auto_suspend = 60 "
        "auto_resume = true initially_suspended = true",
        f"use warehouse {WAREHOUSE}",
        f"create database if not exists {DATABASE}",
        f"create schema if not exists {DATABASE}.RAW",
        f"use schema {DATABASE}.RAW",
    ]:
        cur.execute(sql)
    for table, rel in TABLES.items():
        df = pd.read_parquet(STAGED / rel)
        df.columns = [c.upper() for c in df.columns]
        for c in df.select_dtypes("datetime64[ns]").columns:
            df[c] = df[c].dt.strftime("%Y-%m-%d %H:%M:%S")
        ok, _, rows, _ = write_pandas(con, df, table, auto_create_table=True, overwrite=True,
                                      use_logical_type=True, quote_identifiers=False)
        print(f"{table:28s} {rows:>9,} rows {'ok' if ok else 'FAILED'}")
    cur.execute(f"alter warehouse {WAREHOUSE} suspend")
    con.close()


if __name__ == "__main__":
    main()
