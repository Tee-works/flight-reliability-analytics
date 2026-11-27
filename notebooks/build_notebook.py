"""Write notebooks/flight_reliability.ipynb (cells below), then execute it and export HTML."""
import nbformat as nbf

cells = []
md = lambda s: cells.append(nbf.v4.new_markdown_cell(s))
code = lambda s: cells.append(nbf.v4.new_code_cell(s))

md("""# Flight reliability analysis on real flight logs

Three public datasets, loaded into Snowflake and modelled with dbt (see `dbt/`). This notebook reads only the marts.

| Data | What it is |
|---|---|
| ALFA (CMU AirLab, CC BY 4.0) | 47 autonomous flights of a Carbon Z T-28 fixed-wing UAV; 36 with an engine or control-surface fault injected mid-flight, and the exact onset time |
| CMU package-delivery energy (Rodrigues et al. 2021, CC BY 4.0) | 209 flights of a delivery quadcopter at set payloads and speeds, with battery current and voltage and an anemometer |
| GRID3 NGA Health Facilities v4.0 (Nov 2026, CC BY) | 70,235 health facility points across Nigeria |""")
code("""import os
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import snowflake.connector

con = snowflake.connector.connect(connection_name=os.environ.get("SNOWFLAKE_CONNECTION", "finops"))
cur = con.cursor()
cur.execute("use warehouse FLIGHT_WH")
cur.execute("use database FLIGHT_RELIABILITY")

def q(sql):
    df = cur.execute(sql).fetch_pandas_all()
    df.columns = [c.lower() for c in df.columns]
    return df

FIG = "../docs/figures"
plt.rcParams.update({"figure.dpi": 110, "axes.spines.top": False, "axes.spines.right": False})""")

md("## 1. Can the flight logs be trusted?\n\nBefore any alert rule: which sensors are actually working.")
code("""flights = q("select * from analytics_marts.dim_flight where fault_type <> 'unlabelled'")
print(f"pitot airspeed dead for the whole log: {flights.pitot_dead.sum()} of {len(flights)} flights")
print(f"median seconds logged after a fault starts: {flights.seconds_logged_after_onset.median():.1f}")
flights.groupby("fault_type").agg(flights=("flight_id", "count"), pitot_dead=("pitot_dead", "sum"),
                                  median_s_after_onset=("seconds_logged_after_onset", "median"))""")

md("""## 2. Detecting faults from telemetry

The detector sees attitude tracking error (commanded minus measured roll, pitch, yaw), altitude and cross-track
error, climb rate and groundspeed. It never sees throttle (the engine fault is injected by zeroing it), the
failure-status topic, or the pitot airspeed. Each flight is scored by a model trained on the other flights,
with its alarm threshold set from those flights' healthy data only.""")
code("""card = q("select * from analytics_marts.mart_detection_scorecard order by flights desc")
card""")
code("""det = q("select * from analytics_marts.fct_fault_detection")
faulty = det[det.fault_type != "none"]
fig, ax = plt.subplots(figsize=(7, 3.2))
d = faulty.dropna(subset=["detection_delay_s"])
d = d[d.detected]
ax.scatter(d.detection_delay_s, d.fault_type, s=40, color="#2563eb", label="detected (delay after onset)")
missed = faulty[~faulty.detected & ~faulty.early_alarm]
ax.scatter(np.full(len(missed), -1.5), missed.fault_type, marker="x", color="#9ca3af", label="missed")
ax.set_xlabel("seconds from fault onset to alarm"); ax.legend(frameon=False, fontsize=8, loc="lower right")
ax.set_title("When the alarm fired, per faulty flight")
plt.tight_layout(); plt.savefig(f"{FIG}/detection_delay.png"); plt.show()""")
code("""# One engine failure, end to end: what the aircraft did and what the detector saw
fid = q(\"\"\"select flight_id from analytics_marts.fct_fault_detection
            where fault_type = 'engine' and detected order by detection_delay_s limit 1\"\"\").flight_id[0]
t = q(f\"\"\"select t.bin_s, t.climb, t.pitch_err, s.risk_score, a.threshold, t.onset_s, a.alarm_s
          from analytics_marts.fct_flight_telemetry t
          join raw.detector_scores s on s.flight_id = t.flight_id and s.bin_s = t.bin_s
          join raw.detector_alarms a on a.flight_id = t.flight_id
          where t.flight_id = '{fid}' order by t.bin_s\"\"\")
fig, axes = plt.subplots(3, 1, figsize=(8, 6), sharex=True)
axes[0].plot(t.bin_s, t.climb, color="#0f766e"); axes[0].set_ylabel("climb m/s")
axes[1].plot(t.bin_s, t.pitch_err, color="#7c3aed"); axes[1].set_ylabel("pitch error deg")
axes[2].plot(t.bin_s, t.risk_score, color="#2563eb"); axes[2].axhline(t.threshold[0], ls="--", color="#dc2626", lw=1)
axes[2].set_ylabel("risk score"); axes[2].set_xlabel("seconds into log")
for ax in axes:
    ax.axvline(t.onset_s[0], color="#111827", lw=1)
    ax.axvline(t.alarm_s[0], color="#dc2626", lw=1)
axes[0].set_title(f"Engine failure {fid[:19]}: onset (black) and alarm (red)")
plt.tight_layout(); plt.savefig(f"{FIG}/engine_failure_trace.png"); plt.show()""")

md("## 3. Energy margin: what payload and speed cost\n\nReal battery draw on a delivery quadcopter, per km flown.")
code("""e = q("select * from analytics_marts.mart_energy_by_payload_speed where flights >= 5")
fig, ax = plt.subplots(figsize=(7, 3.5))
for p, g in e.groupby("payload_g"):
    ax.plot(g.programmed_speed_ms, g.median_wh_per_km, marker="o", label=f"{int(p)} g payload")
ax.set_xlabel("cruise speed (m/s)"); ax.set_ylabel("median Wh per km"); ax.legend(frameon=False)
ax.set_title("Heavier is costlier; faster is cheaper per km up to ~10 m/s")
plt.tight_layout(); plt.savefig(f"{FIG}/energy_payload_speed.png"); plt.show()
w = e.pivot(index="programmed_speed_ms", columns="payload_g", values="median_wh_per_km")
(w[500] / w[0] - 1).round(3).rename("extra energy per km, 500 g vs empty")""")

md("""## 4. Where 12 more hubs would reach the most facilities

Facilities in Kaduna, Cross River and Bayelsa (states Zipline already serves) are treated as covered. Hub
coordinates are not public and are not inferred; this is a planning model on open facility data.""")
code("""plan = q("select * from analytics_marts.mart_hub_plan order by hub_rank")
fac = q("select latitude, longitude, state from analytics_marts.fct_facility_coverage")
served = fac.state.isin(["Kaduna", "Cross River", "Bayelsa"])
fig, ax = plt.subplots(figsize=(7, 6))
ax.scatter(fac.longitude[~served], fac.latitude[~served], s=0.3, color="#9ca3af", alpha=0.5, label="health facility")
ax.scatter(fac.longitude[served], fac.latitude[served], s=0.3, color="#0f766e", alpha=0.6, label="state already served")
for r in plan.itertuples():
    c = plt.Circle((r.lon, r.lat), 80 / 111, fill=False, color="#2563eb", lw=1)
    ax.add_patch(c); ax.annotate(str(r.hub_rank), (r.lon, r.lat), ha="center", va="center", fontsize=8, color="#1d4ed8")
ax.set_aspect("equal"); ax.set_xlabel("longitude"); ax.set_ylabel("latitude")
ax.set_title("12-hub plan, 80 km reach, numbered in pick order")
ax.legend(frameon=False, markerscale=15, fontsize=8, loc="lower right")
plt.tight_layout(); plt.savefig(f"{FIG}/hub_plan_map.png"); plt.show()
plan[["hub_rank", "state", "new_facilities_covered", "cumulative_facilities_covered", "cumulative_share"]]""")
code("""cur.execute("alter warehouse FLIGHT_WH suspend"); con.close()""")

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
nbf.write(nb, "notebooks/flight_reliability.ipynb")
print("written")
