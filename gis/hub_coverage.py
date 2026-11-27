"""Where would 12 more 80 km hubs reach the most health facilities? A greedy maximum-coverage plan.

Input: GRID3 NGA Health Facilities v4.0 (70k points) from Snowflake RAW.
Assumption: the three states Zipline already serves (Kaduna, Cross River, Bayelsa, per public reporting)
are covered, so their facilities are not targets. Zipline does not publish its hub coordinates, and
this plan does not try to infer them; it answers a planning question from open facility data only.

Method: candidate sites are the centres of 0.25-degree grid cells that contain facilities. Each step
picks the site whose 80 km circle covers the most not-yet-covered facilities (greedy max coverage,
which is within 63% of optimal by a classic bound and is how first-pass network plans are usually drawn).
Output: RAW.HUB_PLAN, one row per chosen site in pick order.
"""
from __future__ import annotations

import os

import numpy as np
import pandas as pd
import snowflake.connector
from snowflake.connector.pandas_tools import write_pandas

RADIUS_KM, HUBS, CELL_DEG = 80.0, 12, 0.25
SERVED_STATES = ("Kaduna", "Cross River", "Bayelsa")


def haversine(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371.0 * np.arcsin(np.sqrt(a))


def main() -> None:
    con = snowflake.connector.connect(connection_name=os.environ.get("SNOWFLAKE_CONNECTION", "finops"))
    cur = con.cursor()
    cur.execute("use warehouse FLIGHT_WH")
    fac = cur.execute("""select latitude, longitude, state_standard from FLIGHT_RELIABILITY.RAW.GRID3_HEALTH_FACILITIES
                         where latitude between 4 and 14 and longitude between 2.5 and 15""").fetch_pandas_all()
    fac.columns = ["lat", "lon", "state"]
    targets = fac[~fac.state.isin(SERVED_STATES)].reset_index(drop=True)
    # collapse identical points to weights so the distance matrix stays small
    pts = targets.round({"lat": 3, "lon": 3}).groupby(["lat", "lon"]).size().reset_index(name="w")
    cells = targets.assign(clat=(targets.lat // CELL_DEG) * CELL_DEG + CELL_DEG / 2,
                           clon=(targets.lon // CELL_DEG) * CELL_DEG + CELL_DEG / 2)
    cand = cells.groupby(["clat", "clon"]).agg(state=("state", lambda s: s.mode().iat[0])).reset_index()
    covered = np.zeros(len(pts), bool)
    reach = haversine(cand.clat.values[:, None], cand.clon.values[:, None],
                      pts.lat.values[None, :], pts.lon.values[None, :]) <= RADIUS_KM
    w = pts.w.values
    rows, total = [], int(w.sum())
    for rank in range(1, HUBS + 1):
        gain = (reach & ~covered) @ w
        best = int(np.argmax(gain))
        covered |= reach[best]
        rows.append({"HUB_RANK": rank, "LAT": float(cand.clat[best]), "LON": float(cand.clon[best]),
                     "STATE": cand.state[best], "NEW_FACILITIES_COVERED": int(gain[best]),
                     "CUMULATIVE_FACILITIES_COVERED": int(w[covered].sum()), "TOTAL_FACILITIES": total})
    plan = pd.DataFrame(rows)
    cur.execute("use schema FLIGHT_RELIABILITY.RAW")
    write_pandas(con, plan, "HUB_PLAN", auto_create_table=True, overwrite=True, quote_identifiers=False)
    cur.execute("alter warehouse FLIGHT_WH suspend")
    con.close()
    print(plan.to_string(index=False))


if __name__ == "__main__":
    main()
