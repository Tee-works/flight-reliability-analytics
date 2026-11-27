# Flight reliability analytics on real flight logs

Fault detection, energy margins and hub coverage for drone delivery, built on three public datasets in Snowflake and dbt.

**[Tableau dashboard](https://public.tableau.com/app/profile/iyanujesu.akinyefa/viz/FlightReliabilityAnalytics/Flightreliabilityonrealflightlogs)** | [Analysis notebook (HTML)](https://tee-works.github.io/flight-reliability-analytics/flight_reliability.html) | [dbt models](dbt/models) | [Detector](detect/train_detector.py) | [Hub plan](gis/hub_coverage.py)

## The questions

1. Can a monitor spot a failing aircraft from its raw flight logs, and how fast, without false alarms on healthy flights?
2. How much battery margin do payload and cruise speed cost on a real delivery drone?
3. If a network adds 12 hubs in Nigeria, where would they reach the most health facilities?

## Data

| Dataset | What it is | Used for |
|---|---|---|
| [ALFA](https://doi.org/10.1184/R1/12707963) (CMU AirLab, CC BY 4.0) | 47 autonomous flights of a Carbon Z T-28 fixed-wing UAV. 36 have an engine, elevator, aileron or rudder fault injected mid-flight, with the exact onset time | fault detection, sensor health |
| [CMU package delivery](https://doi.org/10.1184/R1/12683453) (Rodrigues et al., *Scientific Data* 2021, CC BY 4.0) | 209 flights of a DJI Matrice 100 at 0, 250 and 500 g payloads and 4 to 12 m/s, with battery current, voltage and an anemometer at ~10 Hz | energy per km |
| [GRID3 NGA Health Facilities v4.0](https://data.humdata.org/dataset/grid3-nga-health-facilities-v4-0) (Nov 2026, CC BY) | 70,235 health facility points across Nigeria, with quality flags | hub coverage |

None of this is Zipline data, which is not public. These datasets are the closest public stand-ins for the questions a fleet reliability team works on: fixed-wing fault telemetry, delivery energy use, and the facilities a Nigerian network serves.

## Pipeline

```
raw CSV / GeoPackage --ingest/*.py--> Parquet --load/snowflake_load.py--> Snowflake RAW
    --dbt (staging -> intermediate -> marts, 36 models and tests)--> ANALYTICS_*
    --detect/train_detector.py, gis/hub_coverage.py--> RAW.DETECTOR_*, RAW.HUB_PLAN --dbt--> scorecard and coverage marts
    --notebooks/, tableau/--> charts and the Tableau Public dashboard
```

The main shared model is `fct_flight_telemetry`: one row per flight per half second, with roll, pitch and yaw tracking error (commanded minus measured), altitude and cross-track error, climb and groundspeed aligned from topics logged at different rates (the 2.5 Hz HUD is joined to the 20 Hz attitude stream with an ASOF join), plus 2-second rolling means and changes. The detector and the dashboards both read it.

## 1. Fault detection

**Result: 16 of 36 faults caught, including 12 of 23 engine failures, with no false alarms on the 10 fault-free flights.** The fastest engine failure was flagged 3.3 seconds after onset; the median was 10.6 seconds.

| Fault | Flights | Caught | Alarm before the fault | Median delay |
|---|---|---|---|---|
| Engine | 23 | 12 | 0 | 10.6 s |
| Elevator | 2 | 2 | 0 | 8.8 s |
| Rudder | 3 | 1 | 0 | 1.5 s |
| Aileron | 7 | 1 | 1 | 12.7 s |
| Rudder and aileron | 1 | 0 | 0 | |
| None (healthy) | 10 | 0 false alarms | | |

How it is scored. Each flight is scored by a model trained on the other 45. Its alarm threshold is the 99.95th percentile of that model's scores on the other flights' healthy data. An alarm needs two half-second bins in a row above the threshold, and counts as a detection only if it fires at or after the fault onset and within 30 seconds. A flight never helps set its own model or threshold.

What the detector is not allowed to see:
- **Throttle.** ALFA injects an engine failure by zeroing the throttle, so a rule on throttle would read the answer. A real failed motor still shows throttle commanded.
- **The failure-status topic**, which is the ground truth.
- **Pitot airspeed**, which is dead on most flights (next section).

Why fixed thresholds were not enough. My first version alarmed when any single signal left its healthy range. It caught 8 of 36. In normal flight, roll tracking error already reaches about 31 degrees during turns (its 99th percentile). After an engine failure, the autopilot flies an emergency descent, so for the first seconds the sink rate (median peak 3.6 m/s) stays inside the healthy range too. The fault shows up as several signals drifting together: pitch lagging its command while sink builds and the aircraft falls below its target altitude. A class-weighted logistic regression over the shared features picks that up; a single threshold does not.

What limits the numbers:
- Many logs stop soon after the fault (median 15.8 s after onset), so a slow detection has little time to happen.
- Aileron faults are the hardest. The autopilot compensates with the remaining surfaces, and the tracking error looks like an ordinary turn.

![Engine failure trace](docs/figures/engine_failure_trace.png)

### Sensor health comes first

The pitot airspeed sensor reads 0 for the whole log on **33 of the 46 labelled flights (72%)**. Any airspeed-based alert would have been silent or wrong on most of the fleet. A check like `dim_flight.pitot_dead` is the first monitor I would ship, before any fault model.

## 2. Energy margin

Median energy per km on the CMU delivery flights:

| Cruise speed | Empty | 250 g | 500 g | 500 g vs empty |
|---|---|---|---|---|
| 4 m/s | 48.9 Wh | 55.7 Wh | 62.4 Wh | +27% |
| 6 m/s | 41.7 Wh | 47.4 Wh | 49.2 Wh | +18% |
| 8 m/s | 37.7 Wh | 42.4 Wh | 46.2 Wh | +23% |
| 10 m/s | 33.4 Wh | 37.5 Wh | 40.4 Wh | +21% |
| 12 m/s | 37.4 Wh | 39.0 Wh | 39.2 Wh | +5% |

Two practical points:
- **Every extra 500 g costs about a fifth more energy per km.** That is range a dispatcher gives away before the aircraft leaves.
- **Flying faster cuts energy per km by about a third between 4 and 10 m/s**, because a multirotor spends less time holding itself up. The gain stops at 12 m/s.

This is a quadcopter. A fixed wing gets its lift from forward speed, so the curve has a different shape there, but the method carries over: energy per km by payload and speed band, from the battery's own current and voltage.

![Energy by payload and speed](docs/figures/energy_payload_speed.png)

## 3. Where 12 more hubs would reach the most facilities

Public reporting says Zipline serves over 1,300 facilities in Kaduna, Cross River and Bayelsa and plans 12 more distribution centres in Nigeria. Hub coordinates are not published, for security reasons, and this project does not try to infer them. Instead it asks a planning question of the open facility data:

- Treat the three served states as covered.
- Pick, one at a time, the site whose 80 km circle reaches the most facilities not yet covered (greedy maximum coverage over a 0.25-degree candidate grid).

**12 well-placed hubs would reach 33,442 of the 54,542 facilities outside the served states (61%).** The first two picks, in the south-east (Abia) and in Ogun (which also reaches Lagos), cover about 6,900 and 5,900 facilities each. By the twelfth pick a hub adds about 1,300.

![Hub plan](docs/figures/hub_plan_map.png)

Not included: terrain, airspace, demand per facility, road access, and facility quality flags beyond GRID3's own, which are kept in `fct_facility_coverage` for filtering.

## Run it

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt
# download the three datasets into raw/ (links above), then:
.venv/bin/python ingest/alfa.py && .venv/bin/python ingest/cmu_energy.py && .venv/bin/python ingest/grid3.py
.venv/bin/python load/snowflake_load.py          # needs a named connection in ~/.snowflake/connections.toml
.venv/bin/python gis/hub_coverage.py
./scripts/dbt.sh build --exclude fct_fault_detection+
.venv/bin/python detect/train_detector.py
./scripts/dbt.sh build
.venv/bin/python notebooks/build_notebook.py && .venv/bin/jupyter nbconvert --execute --to html notebooks/flight_reliability.ipynb
```

The whole build ran on an X-Small Snowflake warehouse with a 60-second auto-suspend.

## Citations

- A. Keipour, M. Mousaei, S. Scherer, "ALFA: A Dataset for UAV Fault and Anomaly Detection", *International Journal of Robotics Research* 40(2-3), 2021.
- T. A. Rodrigues et al., "In-flight positional and energy use data set of a DJI Matrice 100 quadcopter for small package delivery", *Scientific Data* 8, 155, 2021.
- GRID3, "GRID3 NGA - Health Facilities v4.0", Humanitarian Data Exchange, 2026.
