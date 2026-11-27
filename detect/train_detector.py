"""Leave-one-flight-out fault detector on real ALFA telemetry, scored against injected-fault ground truth.

Why a learned score and not fixed thresholds: in normal flight the roll tracking error already reaches
~31 degrees in turns (99th percentile), and after an engine failure the autopilot flies an emergency
descent, so no single signal leaves its normal range for several seconds. Faults show up as several
signals drifting together, which a weighted combination picks up and a single threshold does not.

What the detector may NOT use: throttle, the failure_status topic, or the pitot airspeed. In ALFA the
engine fault is injected by zeroing throttle, so throttle would read the answer; and the pitot reads 0
for the whole flight on most logs.

Protocol, per flight F:
  1. fit a class-weighted logistic regression on every other flight (features from fct_flight_telemetry)
  2. set the alarm threshold at the 99.95th percentile of the model's scores on those flights' healthy bins
  3. score F; alarm at the first moment two consecutive half-second bins exceed the threshold
So F's own data never shapes its model or its threshold.
Writes RAW.DETECTOR_ALARMS (one row per flight) and RAW.DETECTOR_SCORES (one row per half second).
"""
from __future__ import annotations

import os

import numpy as np
import pandas as pd
import snowflake.connector
from snowflake.connector.pandas_tools import write_pandas

THRESHOLD_QUANTILE = 0.9995
CONSECUTIVE_BINS = 2


def fit(X, y, l2=1.0, iters=400, lr=0.1):
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Z = (X - mu) / sd
    w, b = np.zeros(Z.shape[1]), 0.0
    pos = y.mean()
    sw = np.where(y == 1, 0.5 / pos, 0.5 / (1 - pos))      # balance the rare fault bins
    for _ in range(iters):
        p = 1 / (1 + np.exp(-(Z @ w + b)))
        g = sw * (p - y)
        w -= lr * (Z.T @ g / len(y) + l2 * w / len(y))
        b -= lr * g.mean()
    return mu, sd, w, b


def score(model, X):
    mu, sd, w, b = model
    return 1 / (1 + np.exp(-(((X - mu) / sd) @ w + b)))


def main() -> None:
    con = snowflake.connector.connect(connection_name=os.environ.get("SNOWFLAKE_CONNECTION", "finops"))
    cur = con.cursor()
    cur.execute("use warehouse FLIGHT_WH")
    df = cur.execute("select * from FLIGHT_RELIABILITY.ANALYTICS_MARTS.FCT_FLIGHT_TELEMETRY "
                     "order by flight_id, bin_s").fetch_pandas_all()
    df.columns = [c.lower() for c in df.columns]
    feats = [c for c in df.columns if (c.endswith("_m2s") or c.endswith("_d2s"))]
    feats += ["roll_err_abs", "pitch_err_abs", "yaw_err_abs", "climb"]
    X = df[feats].astype(float).fillna(0).to_numpy()
    y = df.fault_active.astype(int).to_numpy()

    alarms, scores = [], []
    for fid in df.flight_id.unique():
        held = (df.flight_id == fid).to_numpy()
        model = fit(X[~held], y[~held])
        train_scores = score(model, X[~held])
        thr = float(np.quantile(train_scores[y[~held] == 0], THRESHOLD_QUANTILE))
        s = score(model, X[held])
        part = df.loc[held, ["flight_id", "bin_s"]].copy()
        part["risk_score"] = s
        part["above_threshold"] = s > thr
        run = part.above_threshold.astype(int).rolling(CONSECUTIVE_BINS, min_periods=1).sum()
        first = part.loc[run >= CONSECUTIVE_BINS, "bin_s"]
        alarms.append({"FLIGHT_ID": fid, "ALARM_S": float(first.min()) if len(first) else None, "THRESHOLD": thr})
        scores.append(part)

    a = pd.DataFrame(alarms)
    sc = pd.concat(scores)
    sc.columns = [c.upper() for c in sc.columns]
    cur.execute("use schema FLIGHT_RELIABILITY.RAW")
    write_pandas(con, a, "DETECTOR_ALARMS", auto_create_table=True, overwrite=True, quote_identifiers=False)
    write_pandas(con, sc, "DETECTOR_SCORES", auto_create_table=True, overwrite=True, quote_identifiers=False)
    cur.execute("alter warehouse FLIGHT_WH suspend")
    con.close()
    print(f"{len(a)} flights scored, {a.ALARM_S.notna().sum()} with an alarm; features used: {len(feats)}")


if __name__ == "__main__":
    main()
