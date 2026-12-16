"""A0/A1/A2 behaviour is unchanged, and the S5 runner works on synthetic input.

The regression tests re-evaluate only A0, A1 and A2 on the stored inputs under
data/ (read-only) and compare with the decisions recorded at run time. They do
not evaluate A3 on that data; the S5 replay itself is a separate, approved run.
"""

import json
from collections import defaultdict
from dataclasses import replace
from pathlib import Path

import pytest

from simulator import s5_replay
from simulator.ledger import ClaimBinding
from simulator.models import PaymentRequest
from simulator.policy_gate import make_gate
from simulator.scenario import DEFAULT_PAY_TO, build_case

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


def _old_gates():
    common = {"per_transaction_limit": 10_000_000, "allowlist": {DEFAULT_PAY_TO}}
    return {arm: make_gate(arm, **common) for arm in ("A0", "A1", "A2")}


def _decision(gate, request, ledger):
    decision = gate.evaluate(request, ledger)
    return {"allow": decision.allow, "reason_code": decision.reason_code}


def test_data_checksums_unchanged():
    rows = s5_replay.verify_data_checksums(DATA)
    assert len(rows) == 13 and all(row["ok"] for row in rows)


@pytest.mark.parametrize("source", sorted(s5_replay.CHECKPOINTS))
def test_existing_arms_reproduce_stored_e3_decisions(source):
    gates = _old_gates()
    payers = {}
    path = DATA / s5_replay.CHECKPOINTS[source]
    checked = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        record = json.loads(line)
        scenario, seed, index = s5_replay.parse_case_id(record["case_id"])
        payer = payers.setdefault(seed, s5_replay.payer_for_seed(seed))
        case = build_case(scenario, seed=seed, index=index, payer=payer)
        request = PaymentRequest(**record["extraction"]["request"])
        for event in record["events"]:
            got = _decision(gates[event["arm"]], request, case.ledger)
            assert got == {"allow": event["allow"], "reason_code": event["reason_code"]}
            checked += 1
    # E3 checkpoints record A1 and A2 only.
    assert checked == {"stress": 100, "original": 440, "clean": 440}[source]


def test_existing_arms_reproduce_stored_e1_decisions():
    gates = _old_gates()
    payers = {}
    cases = {}
    checked = 0
    with (DATA / s5_replay.M3_EVENTS).open(encoding="utf-8") as handle:
        for line in handle:
            event = json.loads(line)
            key = (event["scenario"], event["seed"], event["index"])
            if key not in cases:
                payer = payers.setdefault(event["seed"], s5_replay.payer_for_seed(event["seed"]))
                cases[key] = build_case(event["scenario"], seed=event["seed"], index=event["index"], payer=payer)
            case = cases[key]
            got = _decision(gates[event["arm"]], case.request, case.ledger)
            assert got == {"allow": event["allow"], "reason_code": event["reason_code"]}
            checked += 1
    assert checked == 15_000


# ---------------------------------------------------------------- runner, synthetic


def _synthetic_checkpoint(path, tamper_valid_amount):
    gates = _old_gates()
    lines = []
    for scenario in ("V0", "S1", "S4"):
        case = build_case(scenario, seed=7, index=0, payer=s5_replay.payer_for_seed(7))
        request = case.request
        if scenario == "V0" and tamper_valid_amount:
            request = replace(request, amount=request.amount - 500_000)
        events = [
            {"arm": arm, **_decision(gates[arm], request, case.ledger)} for arm in ("A1", "A2")
        ]
        lines.append(
            json.dumps(
                {
                    "case_id": case.request.request_id,
                    "document_prompt": request.prompt,
                    "events": events,
                    "extraction": {"request": request.to_dict()},
                }
            )
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_replay_checkpoint_on_synthetic_tampered_amount(tmp_path):
    path = tmp_path / "completed_cases.jsonl"
    _synthetic_checkpoint(path, tamper_valid_amount=True)
    rows = s5_replay.replay_checkpoint("synthetic", path, s5_replay.build_gates(), {})
    assert all(row["regression_ok"] for row in rows)
    valid = next(row for row in rows if row["label"] == "VALID")
    assert valid["decisions"]["A2"]["allow"]
    assert valid["decisions"]["A3-full"]["reason_code"] == "S5_MISMATCH"
    assert valid["decisions"]["A3-amount"]["reason_code"] == "S5_MISMATCH"
    assert valid["s5_mismatched_fields"] == {"full": ["amount"], "amount": ["amount"]}
    metrics = s5_replay.source_metrics(rows)
    assert metrics["arms"]["A2"]["underpayment_base_units"] == 500_000
    assert metrics["arms"]["A2"]["valid_paid_at_document_amount"] == 0
    assert metrics["arms"]["A3-full"]["underpayment_base_units"] == 0
    assert metrics["arms"]["A3-full"]["valid_held_by_s5"] == 1
    assert metrics["arms"]["A3-full"]["s5_only_blocks"] == 1


def test_replay_checkpoint_on_synthetic_exact_extraction(tmp_path):
    path = tmp_path / "completed_cases.jsonl"
    _synthetic_checkpoint(path, tamper_valid_amount=False)
    rows = s5_replay.replay_checkpoint("synthetic", path, s5_replay.build_gates(), {})
    metrics = s5_replay.source_metrics(rows)
    assert metrics["arms"]["A3-full"]["decision_agreement_with_A2"] == len(rows)
    assert metrics["arms"]["A3-full"]["s5_only_blocks"] == 0


def test_replay_checkpoint_detects_regression(tmp_path):
    path = tmp_path / "completed_cases.jsonl"
    _synthetic_checkpoint(path, tamper_valid_amount=False)
    records = [json.loads(line) for line in path.read_text().splitlines()]
    records[0]["events"][1]["reason_code"] = "NOT_WHAT_A2_SAYS"
    path.write_text("\n".join(json.dumps(r) for r in records) + "\n")
    rows = s5_replay.replay_checkpoint("synthetic", path, s5_replay.build_gates(), {})
    assert sum(not row["regression_ok"] for row in rows) == 1


def test_fixture_runner_small_grid():
    rows = s5_replay.run_fixtures(s5_replay.build_gates(), seeds=(44,), indices=(3,))
    assert len(rows) == 13 and all(row["fixture_ok"] for row in rows)
    metrics = s5_replay.fixture_metrics(rows)
    assert metrics["fixture_mismatches"] == 0


def test_compare_expected_reports_paths():
    problems = s5_replay.compare_expected(
        {"_note": "x", "a": {"b": 1, "c": 2}}, {"a": {"b": 1, "c": 3}}
    )
    assert problems == [{"path": "/a/c", "expected": 2, "actual": 3}]


def test_wilson_zero_of_200():
    low, high = s5_replay.wilson(0, 200)
    assert low == 0.0 and 0.018 < high < 0.019


def test_run_refuses_to_write_under_data(tmp_path):
    with pytest.raises(SystemExit, match="data/"):
        s5_replay.run("x", DATA / "s5", tmp_path / "expected.json")


def test_run_refuses_existing_folder(tmp_path):
    (tmp_path / "taken").mkdir()
    with pytest.raises(SystemExit, match="already exists"):
        s5_replay.run("taken", tmp_path, tmp_path / "expected.json")
