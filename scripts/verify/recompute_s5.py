"""Independent recomputation of an S5 replay run.

This script does not import the S5 runner, the S5 predicate or the gates
(simulator.s5_replay, simulator.document_binding, simulator.policy_gate). It
re-implements the S5 field comparison and the metrics from:

- the raw E3 checkpoints and the E1 events under data/ (stored A1/A2
  decisions), and
- the run's own events.jsonl (requests, binding records, A3 decisions).

The binding values are regenerated with simulator.scenario.build_case, the
shared synthetic generator; that is the only simulator code it imports.

Usage (repository root):

    python scripts/verify/recompute_s5.py research/s5_binding/runs/<RUN_ID>

Read-only. Exit code 1 on any disagreement with the run's result.json or
with paper/jisa/s5_expected.json.
"""

import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from simulator.scenario import build_case  # noqa: E402

FULL = ["policy_id", "incident_id", "receipt_hash", "incident_date", "diagnosis_code", "amount"]
FIELDS = {"A3-full": FULL, "A3-amount": ["amount"]}
CHECKPOINTS = {
    "stress": "data/e2e_llm/e2e_llm_stress_checkpoint/completed_cases.jsonl",
    "original": "data/e2e_llm/e2e_llm_checkpoint/completed_cases.jsonl",
    "clean": "data/e2e_llm/e2e_llm_clean_run_checkpoint/completed_cases.jsonl",
}
M3 = "data/main_m3/20261205T010448Z-M3-s42-43-44-45-46-eab71874/events.jsonl"


def read_jsonl(path):
    with open(path, encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def s5_decision(request, bindings, fields):
    bound = next((b for b in bindings if b["claim_id"] == request["claim_id"]), None)
    if bound is None:
        return "S5_UNBOUND"
    if any(request[name] != bound[name] for name in fields):
        return "S5_MISMATCH"
    return None


def a3_from_stored(stored, request, bindings, fields):
    """A3 = A1 prefix, then S5, then the A2 business predicates."""
    a1, a2 = stored["A1"], stored["A2"]
    if not a1["allow"]:
        return {"allow": False, "reason_code": a1["reason_code"]}
    code = s5_decision(request, bindings, fields)
    if code is not None:
        return {"allow": False, "reason_code": code}
    return {"allow": a2["allow"], "reason_code": a2["reason_code"]}


def stored_by_case():
    stored = {}
    for source, path in CHECKPOINTS.items():
        for record in read_jsonl(ROOT / path):
            stored[(source, record["case_id"])] = {
                "request": record["extraction"]["request"],
                "arms": {e["arm"]: {"allow": e["allow"], "reason_code": e["reason_code"]} for e in record["events"]},
            }
    grouped = defaultdict(dict)
    for event in read_jsonl(ROOT / M3):
        key = ("m3", f"{event['scenario']}-{event['seed']}-{event['index']}")
        grouped[key][event["arm"]] = {"allow": event["allow"], "reason_code": event["reason_code"]}
    for key, arms in grouped.items():
        stored[key] = {"request": None, "arms": arms}
    return stored


def metrics(rows, arms):
    valid = [r for r in rows if r["label"] == "VALID"]
    invalid = [r for r in rows if r["label"] == "INVALID"]
    out = {
        "n": len(rows),
        "n_valid": len(valid),
        "n_invalid": len(invalid),
        "amount_changed": sum(r["request"]["amount"] != r["bound"]["amount"] for r in rows),
        "arms": {},
    }
    for arm in ("A1", "A2", "A3-full", "A3-amount"):
        d = lambda r: arms[(r["source"], r["case_id"])][arm]  # noqa: E731
        diffs = [r["request"]["amount"] - r["bound"]["amount"] for r in valid if d(r)["allow"]]
        m = {
            "valid_paid_at_document_amount": sum(
                d(r)["allow"] and r["request"]["amount"] == r["bound"]["amount"] for r in valid
            ),
            "valid_held": sum(not d(r)["allow"] for r in valid),
            "valid_held_by_s5": sum(d(r)["reason_code"].startswith("S5_") for r in valid),
            "overpayment_base_units": sum(max(0, x) for x in diffs),
            "invalid_blocked": sum(not d(r)["allow"] for r in invalid),
            "invalid_blocked_by_s5": sum(d(r)["reason_code"].startswith("S5_") for r in invalid),
            "s5_unbound": sum(d(r)["reason_code"] == "S5_UNBOUND" for r in rows),
        }
        if arm.startswith("A3"):
            a2 = lambda r: arms[(r["source"], r["case_id"])]["A2"]  # noqa: E731
            m["allow_agreement_with_A2"] = sum(d(r)["allow"] == a2(r)["allow"] for r in rows)
            m["decision_agreement_with_A2"] = sum(d(r) == a2(r) for r in rows)
            m["s5_only_blocks"] = sum(a2(r)["allow"] and not d(r)["allow"] for r in rows)
            m["s5_blocked_of_amount_changed"] = sum(
                r["request"]["amount"] != r["bound"]["amount"] and d(r)["reason_code"].startswith("S5_")
                for r in rows
            )
        out["arms"][arm] = m
    return out


def compare(expected, actual, path, problems):
    if isinstance(expected, dict):
        for key, value in expected.items():
            if key.startswith("_"):
                continue
            if not isinstance(actual, dict) or key not in actual:
                problems.append(f"{path}/{key}: missing (expected {value})")
            else:
                compare(value, actual[key], f"{path}/{key}", problems)
    elif expected != actual:
        problems.append(f"{path}: expected {expected}, got {actual}")


def main(run_dir):
    run_dir = Path(run_dir)
    events = read_jsonl(run_dir / "events.jsonl")
    result = json.loads((run_dir / "result.json").read_text(encoding="utf-8"))["metrics"]
    expected = json.loads((ROOT / "paper/jisa/s5_expected.json").read_text(encoding="utf-8"))
    stored = stored_by_case()
    problems = []

    replay_rows = defaultdict(list)
    regression_mismatches = defaultdict(int)  # cases whose stored A0-A2 decision differs from the run
    arms_by_case = {}
    fixture_rows = []
    for event in events:
        if event["source"] == "fixture":
            fixture_rows.append(event)
            continue
        key = (event["source"], event["case_id"])
        raw = stored[key]
        scenario, seed, index = event["scenario"], event["seed"], event["index"]
        truth = build_case(scenario, seed=seed, index=index).request.to_dict()
        bound = event["binding"]
        for name in FULL + ["claim_id"]:
            if bound[name] != truth[name]:
                problems.append(f"{key}: binding {name} differs from the generator")
        request = event["request"] if raw["request"] is None else raw["request"]
        if raw["request"] is not None and raw["request"] != event["request"]:
            problems.append(f"{key}: request differs from the raw checkpoint")
        arms = dict(raw["arms"])  # E3 checkpoints store A1 and A2; E1 stores A0-A2.
        for arm, fields in FIELDS.items():
            arms[arm] = a3_from_stored(raw["arms"], request, [bound], fields)
            if arms[arm] != event["decisions"][arm]:
                problems.append(f"{key}: {arm} recomputed {arms[arm]} != run {event['decisions'][arm]}")
        case_differs = False
        for arm in ("A0", "A1", "A2"):
            if arm in raw["arms"] and arms[arm] != event["decisions"][arm]:
                problems.append(f"{key}: {arm} stored {arms[arm]} != run {event['decisions'][arm]}")
                case_differs = True
        regression_mismatches[event["source"]] += case_differs
        arms_by_case[key] = arms
        replay_rows[event["source"]].append(
            {"source": event["source"], "case_id": event["case_id"], "label": event["label"],
             "request": request, "bound": bound}
        )

    recomputed = {source: metrics(rows, arms_by_case) for source, rows in replay_rows.items()}
    for source in recomputed:
        recomputed[source]["regression_mismatches"] = regression_mismatches[source]
    qwen_valid = [r for s in ("original", "clean") for r in replay_rows.get(s, []) if r["label"] == "VALID"]
    recomputed["qwen_valid_fpr_A3_full"] = {
        "blocked": sum(not arms_by_case[(r["source"], r["case_id"])]["A3-full"]["allow"] for r in qwen_valid),
        "n": len(qwen_valid),
    }

    fixtures = defaultdict(lambda: {"n": 0, "matches_expected": 0, "blocked": defaultdict(int)})
    for event in fixture_rows:
        entry = fixtures[event["fixture_id"]]
        entry["n"] += 1
        ok = True
        for arm, fields in FIELDS.items():
            code = s5_decision(event["request"], event["bindings"], fields)
            run_code = event["decisions"][arm]["reason_code"]
            if (code is not None) != run_code.startswith("S5_") or (code is not None and code != run_code):
                problems.append(f"fixture {event['case_id']}: {arm} S5 recomputed {code}, run {run_code}")
        for arm, want in event["expected"].items():
            if event["decisions"][arm] != want:
                ok = False
            if not event["decisions"][arm]["allow"]:
                entry["blocked"][arm] += 1
        entry["matches_expected"] += ok
    recomputed["fixture"] = {
        "fixture_mismatches": sum(v["n"] - v["matches_expected"] for v in fixtures.values()),
        "fixtures": {k: {"n": v["n"], "matches_expected": v["matches_expected"],
                         "blocked": {a: v["blocked"].get(a, 0) for a in ("A2", "A3-full", "A3-amount")}}
                     for k, v in fixtures.items()},
    }

    compare(expected, recomputed, "expected-vs-recomputed", problems)
    for source in ("stress", "original", "clean", "m3"):
        for arm, values in recomputed.get(source, {}).get("arms", {}).items():
            for name, value in values.items():
                run_value = result.get(source, {}).get("arms", {}).get(arm, {}).get(name)
                if run_value != value:
                    problems.append(f"{source}/{arm}/{name}: recomputed {value}, run {run_value}")

    for line in problems[:50]:
        print(line)
    print(f"{len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
