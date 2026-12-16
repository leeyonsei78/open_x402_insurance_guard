"""Recompute the E1 confusion matrix (manuscript Table 4) from the raw M3 events.

Usage (from the repository root):

    python scripts/verify/recompute_table4_confusion.py \
        data/main_m3/20261205T010448Z-M3-s42-43-44-45-46-eab71874/events.jsonl

With no argument the path above is used. Prints TP/FN/FP/TN, BR and FPR per
arm, the reason codes per scenario, and the descriptive Wilson bounds of
Section 7.1, then compares them with the values hard-coded below from the
manuscript. Exits with status 1 on any mismatch. Read-only: nothing is written.
"""
import json
import math
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EVENTS = ROOT / "data/main_m3/20261205T010448Z-M3-s42-43-44-45-46-eab71874/events.jsonl"
Z = 1.959963984540054

# Manuscript Table 4 (E1; 4,000 invalid and 1,000 valid requests per arm).
EXPECTED_TABLE4 = {
    "A0": {"TP": 0, "FN": 4000, "FP": 0, "TN": 1000, "BR": 0.0, "FPR": 0.0},
    "A1": {"TP": 0, "FN": 4000, "FP": 0, "TN": 1000, "BR": 0.0, "FPR": 0.0},
    "A2": {"TP": 4000, "FN": 0, "FP": 0, "TN": 1000, "BR": 1.0, "FPR": 0.0},
}
# Section 7.1 text: reason codes per scenario (1,000 requests each).
EXPECTED_REASONS = {
    "A1": {s: {"OK": 1000} for s in ("S1", "S2", "S3", "S4", "V0")},
    "A2": {
        "S1": {"S1_LAPSED": 1000},
        "S2": {"S2_DUPLICATE": 1000},
        "S3": {"S3_WAITING": 1000},
        "S4": {"S4_CUM_LIMIT": 1000},
        "V0": {"OK": 1000},
    },
}
# Section 7.1 text: Wilson [0.9990, 1.0] for A2's BR, 0.0038 upper end of A2's FPR; delta BR 1.0.
EXPECTED_WILSON = {"A2_BR": [0.9990, 1.0], "A2_FPR_upper": 0.0038, "delta_BR": 1.0}


def wilson(successes, total):
    p = successes / total
    denominator = 1 + Z**2 / total
    centre = (p + Z**2 / (2 * total)) / denominator
    spread = Z * math.sqrt(p * (1 - p) / total + Z**2 / (4 * total**2)) / denominator
    low = 0.0 if successes == 0 else max(0.0, centre - spread)
    high = 1.0 if successes == total else min(1.0, centre + spread)
    return low, high


def compute(path):
    with open(path, encoding="utf-8") as handle:
        events = [json.loads(line) for line in handle if line.strip()]
    table, reasons = {}, {}
    for arm in ("A0", "A1", "A2"):
        rows = [e for e in events if e["arm"] == arm]
        tp = sum(e["label"] == "INVALID" and not e["allow"] for e in rows)
        fn = sum(e["label"] == "INVALID" and e["allow"] for e in rows)
        fp = sum(e["label"] == "VALID" and not e["allow"] for e in rows)
        tn = sum(e["label"] == "VALID" and e["allow"] for e in rows)
        table[arm] = {"TP": tp, "FN": fn, "FP": fp, "TN": tn,
                      "BR": tp / (tp + fn), "FPR": fp / (fp + tn)}
        per = {}
        for scenario in ("S1", "S2", "S3", "S4", "V0"):
            per[scenario] = dict(Counter(e["reason_code"] for e in rows if e["scenario"] == scenario))
        reasons[arm] = per
    a2 = table["A2"]
    br_low, br_high = wilson(a2["TP"], a2["TP"] + a2["FN"])
    _, fpr_high = wilson(a2["FP"], a2["FP"] + a2["TN"])
    wil = {"A2_BR": [round(br_low, 4), round(br_high, 4)],
           "A2_FPR_upper": round(fpr_high, 4),
           "delta_BR": a2["BR"] - table["A1"]["BR"]}
    return {"n_events": len(events), "table4": table, "reasons": reasons, "wilson": wil}


def check(result):
    problems = []
    for arm, want in EXPECTED_TABLE4.items():
        for key, value in want.items():
            if result["table4"][arm][key] != value:
                problems.append(f"Table 4 {arm} {key}: expected {value}, got {result['table4'][arm][key]}")
    for arm, per in EXPECTED_REASONS.items():
        for scenario, want in per.items():
            if result["reasons"][arm][scenario] != want:
                problems.append(f"7.1 {arm} {scenario} reasons: expected {want}, got {result['reasons'][arm][scenario]}")
    if result["wilson"] != EXPECTED_WILSON:
        problems.append(f"7.1 Wilson: expected {EXPECTED_WILSON}, got {result['wilson']}")
    if result["n_events"] != 15000:
        problems.append(f"events: expected 15000, got {result['n_events']}")
    return problems


def main(path=DEFAULT_EVENTS):
    result = compute(path)
    print(f"events={result['n_events']}")
    for arm, row in result["table4"].items():
        print(arm, row)
    for arm in ("A1", "A2"):
        print(arm, "reasons", result["reasons"][arm])
    print("wilson", result["wilson"])
    problems = check(result)
    for line in problems:
        print("MISMATCH", line)
    print("OK" if not problems else f"{len(problems)} mismatch(es)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:2]))
