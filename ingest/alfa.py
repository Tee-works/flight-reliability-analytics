"""Flatten the ALFA flight logs (CMU AirLab, CC BY 4.0) into one Parquet file per topic.

Each processed flight folder holds one CSV per ROS topic. We keep the topics a reliability analyst
needs and tag every row with its flight and seconds since the log started:

  nav_info-roll / -pitch / -yaw / -airspeed   commanded vs measured, ~20 Hz (control tracking)
  nav_info-errors                             altitude, airspeed and cross-track error, ~20 Hz
  mavros-vfr_hud                              throttle, climb rate, groundspeed, altitude
  mavros-wind_estimation                      autopilot's wind estimate
  failure_status-*                            ground truth: when a fault was injected, and which

Flight-level labels (fault type, onset, whether an emergency trajectory was flown) go to flights.parquet.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "raw" / "alfa" / "processed"
OUT = ROOT / "staged" / "alfa"

TOPICS = {
    "roll": ("nav_info-roll", {"field.commanded": "commanded", "field.measured": "measured"}),
    "pitch": ("nav_info-pitch", {"field.commanded": "commanded", "field.measured": "measured"}),
    "yaw": ("nav_info-yaw", {"field.commanded": "commanded", "field.measured": "measured"}),
    "airspeed": ("nav_info-airspeed", {"field.commanded": "commanded", "field.measured": "measured"}),
    "nav_errors": ("mavros-nav_info-errors", {"field.alt_error": "alt_error", "field.aspd_error": "aspd_error",
                                              "field.xtrack_error": "xtrack_error", "field.wp_dist": "wp_dist"}),
    "vfr_hud": ("mavros-vfr_hud", {"field.airspeed": "airspeed", "field.groundspeed": "groundspeed",
                                   "field.heading": "heading", "field.throttle": "throttle",
                                   "field.altitude": "altitude", "field.climb": "climb"}),
    "wind": ("mavros-wind_estimation", {"field.twist.linear.x": "wind_x", "field.twist.linear.y": "wind_y",
                                        "field.twist.linear.z": "wind_z"}),
}


def flight_label(folder: str) -> dict:
    name = folder.removeprefix("carbonZ_")
    m = re.match(r"(\d{4}-\d{2}-\d{2}-\d{2}-\d{2}-\d{2})(?:_(\d))?_(.*)", name)
    stamp, part, label = m.group(1), m.group(2), m.group(3)
    return {"flight_id": name, "recorded_at": pd.to_datetime(stamp, format="%Y-%m-%d-%H-%M-%S"),
            "segment": int(part) if part else 1, "label": label,
            "emergency_trajectory": label.endswith("_with_emr_traj"),
            "has_ground_truth": label != "no_ground_truth"}


def topic_file(folder: Path, topic: str) -> Path | None:
    hits = sorted(folder.glob(f"*-{topic}.csv"))
    return hits[0] if hits else None


def run() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    flights, faults = [], []
    frames = {k: [] for k in TOPICS}
    for folder in sorted(p for p in SRC.iterdir() if p.is_dir() and p.name.startswith("carbonZ_")):
        info = flight_label(folder.name)
        t0 = pd.read_csv(topic_file(folder, "mavros-nav_info-errors"), usecols=["%time"])["%time"].min()
        info["log_start_ns"] = int(t0)
        for key, (topic, cols) in TOPICS.items():
            f = topic_file(folder, topic)
            if f is None:
                continue
            df = pd.read_csv(f, usecols=["%time", *cols]).rename(columns=cols)
            df.insert(0, "t_s", (df.pop("%time") - t0) / 1e9)
            df.insert(0, "flight_id", info["flight_id"])
            frames[key].append(df)
        for f in sorted(folder.glob("*-failure_status-*.csv")):
            kind = f.stem.split("failure_status-")[1]
            df = pd.read_csv(f)
            df = pd.DataFrame({"flight_id": info["flight_id"], "fault_channel": kind,
                               "t_s": (df["%time"] - t0) / 1e9, "status": df["field.data"]})
            faults.append(df)
        flights.append(info)

    counts = {}
    for key, parts in frames.items():
        df = pd.concat(parts, ignore_index=True)
        df.to_parquet(OUT / f"{key}.parquet", index=False)
        counts[key] = len(df)
    pd.concat(faults, ignore_index=True).to_parquet(OUT / "fault_status.parquet", index=False)
    pd.DataFrame(flights).to_parquet(OUT / "flights.parquet", index=False)
    counts["flights"] = len(flights)
    return counts


if __name__ == "__main__":
    print(run(), file=sys.stdout)
