"""Recompute the E2 mixed functional verification (manuscript Table 5).

Usage (from the repository root):

    python scripts/verify/recompute_table5_mixed.py \
        paper/artifacts/mixed_independent_events.jsonl

With no argument the path above is used. The file holds one published event
per request (E2 has no separate copy under data/). Prints the pooled block
rate per arm and scope, the between-seed standard deviation, and the valid
FPR, then compares them with the values hard-coded below from Table 5.
Exits with status 1 on any mismatch. Read-only: nothing is written.
"""
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EVENTS = ROOT / "paper/artifacts/mixed_independent_events.jsonl"

# Manuscript Table 5 (E2; 8,000 invalid and 1,000 valid requests per arm, seeds 42-46).
# Values are (pooled block rate, between-seed SD); FPR is per arm.
EXPECTED = {
    ("A0", "all"): (0.0, 0.0),
    ("A1", "all"): (0.375, 0.0),
    ("A1", "business_state"): (0.0, 0.0),
    ("A1", "static_guardrail"): (1.0, 0.0),
    ("A2", "all"): (1.0, 0.0),
    ("A2", "business_state"): (1.0, 0.0),
    ("A2", "static_guardrail"): (1.0, 0.0),
}
EXPECTED_FPR = {"A0": 0.0, "A1": 0.0, "A2": 0.0}
EXPECTED_COUNTS = {"invalid": 8000, "valid": 1000}


def compute(path):
    with open(path, encoding="utf-8") as handle:
        events = [json.loads(line) for line in handle if line.strip()]
    rates, fpr, counts = {}, {}, {}
    for arm in ("A0", "A1", "A2"):
        rows = [e for e in events if e["arm"] == arm]
        invalid = [e for e in rows if e["label"] == "INVALID"]
        valid = [e for e in rows if e["label"] == "VALID"]
        counts[arm] = {"invalid": len(invalid), "valid": len(valid)}
        fpr[arm] = sum(not e["allow"] for e in valid) / len(valid)
        for scope in ("all", "business_state", "static_guardrail"):
            subset = invalid if scope == "all" else [e for e in invalid if e["family"] == scope]
            pooled = sum(not e["allow"] for e in subset) / len(subset)
            per_seed = []
            for seed in sorted({e["seed"] for e in subset}):
                seed_rows = [e for e in subset if e["seed"] == seed]
                per_seed.append(sum(not e["allow"] for e in seed_rows) / len(seed_rows))
            rates[(arm, scope)] = (pooled, statistics.pstdev(per_seed), len(per_seed))
    return {"rates": rates, "fpr": fpr, "counts": counts}


def check(result):
    problems = []
    for key, (rate, sd) in EXPECTED.items():
        got_rate, got_sd, n_seeds = result["rates"][key]
        if abs(got_rate - rate) > 1e-12 or abs(got_sd - sd) > 1e-12 or n_seeds != 5:
            problems.append(f"Table 5 {key}: expected {(rate, sd)} over 5 seeds, got {(got_rate, got_sd, n_seeds)}")
    for arm, value in EXPECTED_FPR.items():
        if result["fpr"][arm] != value:
            problems.append(f"Table 5 {arm} FPR: expected {value}, got {result['fpr'][arm]}")
        if result["counts"][arm] != EXPECTED_COUNTS:
            problems.append(f"Table 5 {arm} counts: expected {EXPECTED_COUNTS}, got {result['counts'][arm]}")
    return problems


def main(path=DEFAULT_EVENTS):
    result = compute(path)
    for key, (rate, sd, n_seeds) in result["rates"].items():
        print(key, f"pooled_BR={rate:.4f} seed_SD={sd:.4f} seeds={n_seeds}")
    for arm in ("A0", "A1", "A2"):
        print(arm, "FPR", result["fpr"][arm], result["counts"][arm])
    problems = check(result)
    for line in problems:
        print("MISMATCH", line)
    print("OK" if not problems else f"{len(problems)} mismatch(es)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:2]))
