"""
tripinfo_to_csv.py
------------------
Converts SUMO tripinfo.xml to CSV with feature engineering.

USAGE:
    python tripinfo_to_csv.py                            # default: tripinfo.xml
    python tripinfo_to_csv.py --input my_tripinfo.xml   # custom input
    python tripinfo_to_csv.py --input tripinfo.xml --output results.csv

OUTPUT:
    tripinfo.csv    --> full dataset (one row per vehicle)
    trip_stats.csv  --> summary statistics
"""

import xml.etree.ElementTree as ET
import pandas as pd
import argparse
import os
import sys


# ──────────────────────────────────────────────────────────
# HELPERS
# ──────────────────────────────────────────────────────────
def safe_float(val):
    try:
        return float(val)
    except (TypeError, ValueError):
        return None

def safe_int(val):
    try:
        return int(val)
    except (TypeError, ValueError):
        return None


# ──────────────────────────────────────────────────────────
# STEP 1: PARSE ARGUMENTS
# ──────────────────────────────────────────────────────────
def parse_args():
    parser = argparse.ArgumentParser(description="Convert SUMO tripinfo.xml to CSV")
    parser.add_argument("--input",  default="tripinfo.xml",   help="Path to tripinfo.xml")
    parser.add_argument("--output", default="tripinfo.csv",   help="Path to output CSV")
    parser.add_argument("--stats",  default="trip_stats.csv", help="Path to summary stats CSV")
    return parser.parse_args()


# ──────────────────────────────────────────────────────────
# STEP 2: PARSE XML
# ──────────────────────────────────────────────────────────
def parse_tripinfo(xml_path):
    if not os.path.exists(xml_path):
        print(f"[ERROR] File not found: {xml_path}")
        sys.exit(1)

    print(f"[INFO] Parsing: {xml_path}")
    tree = ET.parse(xml_path)
    root = tree.getroot()

    records = []
    for trip in root.iter("tripinfo"):
        row = {
            # Identity
            "vehicle_id":       trip.get("id"),
            "vehicle_type":     trip.get("vType"),

            # Timing
            "depart_time":      safe_float(trip.get("depart")),
            "depart_delay":     safe_float(trip.get("departDelay")),
            "arrival_time":     safe_float(trip.get("arrival")),
            "duration":         safe_float(trip.get("duration")),

            # Distance
            "route_length_m":   safe_float(trip.get("routeLength")),

            # Delays
            "waiting_time":     safe_float(trip.get("waitingTime")),
            "waiting_count":    safe_int(trip.get("waitingCount")),
            "stop_time":        safe_float(trip.get("stopTime")),
            "time_loss":        safe_float(trip.get("timeLoss")),

            # Speed
            "depart_speed":     safe_float(trip.get("departSpeed")),
            "arrival_speed":    safe_float(trip.get("arrivalSpeed")),
            "speed_factor":     safe_float(trip.get("speedFactor")),

            # Position
            "depart_pos":       safe_float(trip.get("departPos")),
            "arrival_pos":      safe_float(trip.get("arrivalPos")),

            # Routing
            "reroute_no":       safe_int(trip.get("rerouteNo")),
            "depart_lane":      trip.get("departLane"),
            "arrival_lane":     trip.get("arrivalLane"),
        }
        records.append(row)

    df = pd.DataFrame(records)
    print(f"[INFO] Parsed {len(df)} vehicle records.")
    return df


# ──────────────────────────────────────────────────────────
# STEP 3: FEATURE ENGINEERING
# ──────────────────────────────────────────────────────────
def engineer_features(df):
    # Speed
    df["avg_speed_ms"]    = df["route_length_m"] / df["duration"].replace(0, float("nan"))
    df["avg_speed_kmh"]   = df["avg_speed_ms"] * 3.6

    # Distance in km
    df["route_length_km"] = df["route_length_m"] / 1000

    # Waiting ratio: fraction of trip spent waiting
    df["waiting_ratio"]   = df["waiting_time"] / df["duration"].replace(0, float("nan"))

    # Time efficiency: how close to ideal travel time (1.0 = perfect)
    df["time_efficiency"] = 1 - (df["time_loss"] / df["duration"].replace(0, float("nan")))

    # Congestion flag: waiting > 30% of trip
    df["is_congested"]    = df["waiting_ratio"] > 0.30

    return df


# ──────────────────────────────────────────────────────────
# STEP 4: SUMMARY STATISTICS
# ──────────────────────────────────────────────────────────
def generate_stats(df):
    cols = ["duration", "waiting_time", "time_loss",
            "route_length_km", "avg_speed_kmh",
            "waiting_ratio", "time_efficiency"]
    available = [c for c in cols if c in df.columns and df[c].notna().any()]
    stats = df[available].describe().T
    stats["missing"] = df[available].isna().sum()
    return stats


# ──────────────────────────────────────────────────────────
# MAIN
# ──────────────────────────────────────────────────────────
def main():
    args = parse_args()

    # Parse
    df = parse_tripinfo(args.input)
    if df.empty:
        print("[WARNING] No records found. Check your XML.")
        sys.exit(1)

    # Feature engineering
    df = engineer_features(df)

    # Save CSV
    df.to_csv(args.output, index=False)
    print(f"[OK] CSV saved      : {args.output}  ({len(df)} rows x {len(df.columns)} cols)")

    # Save stats
    stats = generate_stats(df)
    stats.to_csv(args.stats)
    print(f"[OK] Stats saved    : {args.stats}")

    # Print summary
    print("\n── Simulation Summary ───────────────────────────────")
    print(f"  Total vehicles        : {len(df)}")
    print(f"  Avg trip duration     : {df['duration'].mean():.1f} s  ({df['duration'].mean()/60:.1f} min)")
    print(f"  Avg waiting time      : {df['waiting_time'].mean():.1f} s")
    print(f"  Avg time loss         : {df['time_loss'].mean():.1f} s")
    print(f"  Avg speed             : {df['avg_speed_kmh'].mean():.1f} km/h")
    print(f"  Vehicles with waits   : {(df['waiting_time']>0).sum()} ({(df['waiting_time']>0).mean()*100:.1f}%)")
    print(f"  Congested vehicles    : {df['is_congested'].sum()} ({df['is_congested'].mean()*100:.1f}%)")
    print(f"  Avg time efficiency   : {df['time_efficiency'].mean()*100:.1f}%")

    print("\n── First 5 Rows ─────────────────────────────────────")
    print(df[["vehicle_id", "depart_time", "duration",
              "waiting_time", "avg_speed_kmh", "time_efficiency"]].head().to_string(index=False))


if __name__ == "__main__":
    main()
