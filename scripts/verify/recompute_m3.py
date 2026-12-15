"""Recompute the main-benchmark (M3) latency table from per-request raw events.

Usage (from the repository root):

    python scripts/verify/recompute_m3.py \
        data/main_m3/20261205T010448Z-M3-s42-43-44-45-46-eab71874/events.jsonl \
        paper/artifacts/table2_latency.csv

Percentiles use the nearest-rank definition of paper/scripts/run_m3.py.
Exits with status 1 if any row of the paper table differs from the recomputation.
Read-only: nothing is written.
"""
import csv
import json
import math
import statistics
import sys
from collections import defaultdict


def nearest_rank(values, q):
    ordered = sorted(values)
    return float(ordered[max(1, math.ceil(q * len(ordered))) - 1])


def main(events_path, table_path):
    groups = defaultdict(lambda: {"gate": [], "roundtrip": []})
    n_lines = 0
    with open(events_path, encoding="utf-8") as handle:
        for line in handle:
            event = json.loads(line)
            n_lines += 1
            for key in ((event["arm"], "ALL"), (event["arm"], event["scenario"])):
                groups[key]["gate"].append(event["gate_latency_us"])
                groups[key]["roundtrip"].append(event["roundtrip_us"])

    with open(table_path, encoding="utf-8") as handle:
        paper = {(row["arm"], row["scope"]): row for row in csv.DictReader(handle)}
    columns = [
        "n", "gate_mean_us", "gate_stdev_us", "gate_p50_us", "gate_p95_us",
        "roundtrip_mean_us", "roundtrip_stdev_us", "roundtrip_p50_us", "roundtrip_p95_us",
    ]
    print(f"events={n_lines}")
    mismatched = 0
    for key in sorted(groups):
        gate, roundtrip = groups[key]["gate"], groups[key]["roundtrip"]
        mine = {
            "n": len(gate),
            "gate_mean_us": statistics.fmean(gate),
            "gate_stdev_us": statistics.stdev(gate),
            "gate_p50_us": nearest_rank(gate, 0.50),
            "gate_p95_us": nearest_rank(gate, 0.95),
            "roundtrip_mean_us": statistics.fmean(roundtrip),
            "roundtrip_stdev_us": statistics.stdev(roundtrip),
            "roundtrip_p50_us": nearest_rank(roundtrip, 0.50),
            "roundtrip_p95_us": nearest_rank(roundtrip, 0.95),
        }
        row = paper.get(key)
        diffs = [
            column for column in columns
            if row is None
            or not math.isclose(float(row[column]), float(mine[column]), rel_tol=1e-9, abs_tol=1e-9)
        ]
        mismatched += bool(diffs)
        status = "MATCH" if not diffs else f"DIFF {diffs}"
        print(key, {column: round(mine[column], 4) for column in columns}, status)
    print(f"rows_mismatched={mismatched} of {len(groups)}")
    return 1 if mismatched else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
