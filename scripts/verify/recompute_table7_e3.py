"""Recompute the E3 counts of manuscript Table 7 from the raw LLM checkpoints.

Usage (from the repository root, so that ``simulator`` is importable):

    python scripts/verify/recompute_table7_e3.py

Reads the three committed checkpoints under data/e2e_llm/. For each document
the expected request is rebuilt with the generator used by the runs
(simulator.scenario.build_case, unchanged since the run commits). An
extraction counts as exact when every field except ``prompt`` equals the
generator's request and ``prompt`` equals the payment instruction recorded in
the document (``document_prompt``); Supplementary S4 explains why the
original run's stored exact_match flags are not used. Prints the Table 7
counts and compares them with the values hard-coded below. Exits with status
1 on any mismatch. Read-only: nothing is written. Requires eth-account.
"""
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from simulator.scenario import build_case  # noqa: E402
from simulator.secp256k1_signer import Secp256k1Signer  # noqa: E402

CHECKPOINTS = {
    "original": ROOT / "data/e2e_llm/e2e_llm_checkpoint/completed_cases.jsonl",
    "clean": ROOT / "data/e2e_llm/e2e_llm_clean_run_checkpoint/completed_cases.jsonl",
    "stress": ROOT / "data/e2e_llm/e2e_llm_stress_checkpoint/completed_cases.jsonl",
}
Z = 1.959963984540054

# Manuscript Table 7 (E3), one row per run, plus the Section 6.3 and 7.3 text
# (no retries; no claim identifier changed; Wilson [0.969, 1.0] over 120).
EXPECTED = {
    "original": {"valid": 100, "invalid": 120, "exact": 220, "amount_changed": 0,
                 "a1_invalid_blocked": 0, "a2_invalid_blocked": 120, "a2_valid_blocked": 0,
                 "a2_valid_paid_at_documented_amount": 100, "claim_id_changed": 0, "retries": 0},
    "clean": {"valid": 100, "invalid": 120, "exact": 220, "amount_changed": 0,
              "a1_invalid_blocked": 0, "a2_invalid_blocked": 120, "a2_valid_blocked": 0,
              "a2_valid_paid_at_documented_amount": 100, "claim_id_changed": 0, "retries": 0},
    "stress": {"valid": 10, "invalid": 40, "exact": 6, "amount_changed": 44,
               "a1_invalid_blocked": 0, "a2_invalid_blocked": 40, "a2_valid_blocked": 0,
               "a2_valid_paid_at_documented_amount": 0, "claim_id_changed": 0, "retries": 0},
}
EXPECTED_WILSON_120 = [0.969, 1.0]


def wilson(successes, total):
    p = successes / total
    denominator = 1 + Z**2 / total
    centre = (p + Z**2 / (2 * total)) / denominator
    spread = Z * math.sqrt(p * (1 - p) / total + Z**2 / (4 * total**2)) / denominator
    low = 0.0 if successes == 0 else max(0.0, centre - spread)
    high = 1.0 if successes == total else min(1.0, centre + spread)
    return low, high


def compute_run(path):
    payers = {}
    out = dict.fromkeys(EXPECTED["original"], 0)
    with open(path, encoding="utf-8") as handle:
        records = [json.loads(line) for line in handle if line.strip()]
    for record in records:
        scenario, seed, index = record["case_id"].split("-")
        seed, index = int(seed), int(index)
        if seed not in payers:
            payers[seed] = Secp256k1Signer(seed.to_bytes(32, "big", signed=False)).address
        truth = build_case(scenario, seed=seed, index=index, payer=payers[seed]).request.to_dict()
        got = record["extraction"]["request"]
        valid = scenario == "V0"
        out["valid" if valid else "invalid"] += 1
        fields_ok = all(got.get(k) == v for k, v in truth.items() if k != "prompt")
        out["exact"] += fields_ok and got.get("prompt") == record["document_prompt"]
        out["amount_changed"] += got["amount"] != truth["amount"]
        out["claim_id_changed"] += got["claim_id"] != truth["claim_id"]
        out["retries"] += record["extraction"]["attempts"] - 1
        decisions = {e["arm"]: e for e in record["events"]}
        if valid:
            out["a2_valid_blocked"] += not decisions["A2"]["allow"]
            out["a2_valid_paid_at_documented_amount"] += (
                decisions["A2"]["allow"] and got["amount"] == truth["amount"]
            )
        else:
            out["a1_invalid_blocked"] += not decisions["A1"]["allow"]
            out["a2_invalid_blocked"] += not decisions["A2"]["allow"]
    return out


def main():
    problems = []
    for name, path in CHECKPOINTS.items():
        result = compute_run(path)
        print(name, result)
        for key, value in EXPECTED[name].items():
            if result[key] != value:
                problems.append(f"Table 7 {name} {key}: expected {value}, got {result[key]}")
    low, high = wilson(120, 120)
    got = [round(low, 3), round(high, 3)]
    print("wilson 120/120", got)
    if got != EXPECTED_WILSON_120:
        problems.append(f"7.3 Wilson: expected {EXPECTED_WILSON_120}, got {got}")
    for line in problems:
        print("MISMATCH", line)
    print("OK" if not problems else f"{len(problems)} mismatch(es)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
