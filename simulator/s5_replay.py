"""S5 replay runner (paper/jisa/s5_experiment_plan.md).

Replays the stored E3 extractions and the E1 requests through A0, A1, A2 and
A3 (S5 ``full`` and ``amount`` variants), evaluates the deterministic S5
fixtures, and compares the outcome with the pre-registered expected values.
No language model is called and nothing under ``data/`` is written.

Usage (repository root, clean working tree):

    python -m simulator.s5_replay --run-id <RUN_ID>

Output: ``research/s5_binding/runs/<RUN_ID>/`` with run.json, events.jsonl,
result.json and SHA256SUMS. The folder must not exist yet.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from .ledger import ClaimBinding, Ledger
from .models import PaymentRequest
from .policy_gate import make_gate
from .s5_fixtures import FIXTURE_IDS, iter_fixtures
from .scenario import DEFAULT_PAY_TO, build_case

REPO_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = REPO_ROOT / "data"
DEFAULT_OUT_ROOT = REPO_ROOT / "research" / "s5_binding" / "runs"
DEFAULT_EXPECTED = REPO_ROOT / "paper" / "jisa" / "s5_expected.json"
DEFAULT_LIMIT = 10_000_000

CHECKPOINTS: dict[str, str] = {
    "stress": "e2e_llm/e2e_llm_stress_checkpoint/completed_cases.jsonl",
    "original": "e2e_llm/e2e_llm_checkpoint/completed_cases.jsonl",
    "clean": "e2e_llm/e2e_llm_clean_run_checkpoint/completed_cases.jsonl",
}
M3_EVENTS = "main_m3/20261205T010448Z-M3-s42-43-44-45-46-eab71874/events.jsonl"
STORED_ARMS = ("A0", "A1", "A2")
ARMS = ("A0", "A1", "A2", "A3-full", "A3-amount")
COMPARED_ARMS = ("A1", "A2", "A3-full", "A3-amount")
S5_VARIANT_FIELDS = {
    "full": (
        "policy_id",
        "incident_id",
        "receipt_hash",
        "incident_date",
        "diagnosis_code",
        "amount",
    ),
    "amount": ("amount",),
}


# --------------------------------------------------------------------------
# Inputs


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_data_checksums(data_dir: Path = DATA_DIR) -> list[dict[str, Any]]:
    """Check every entry of data/SHA256SUMS; return one row per file."""

    rows = []
    for line in (data_dir / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        expected, name = line.split(maxsplit=1)
        name = name.lstrip("*")
        path = data_dir / name
        actual = sha256_file(path) if path.exists() else None
        rows.append({"file": name, "expected": expected, "actual": actual, "ok": actual == expected})
    return rows


def payer_for_seed(seed: int) -> str:
    """The synthetic agent address the original runs used for this seed."""

    from .secp256k1_signer import Secp256k1Signer

    return Secp256k1Signer(seed.to_bytes(32, "big", signed=False)).address


def parse_case_id(case_id: str) -> tuple[str, int, int]:
    scenario, seed, index = case_id.split("-")
    return scenario, int(seed), int(index)


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


# --------------------------------------------------------------------------
# Gates


def build_gates() -> dict[str, Any]:
    common = {"per_transaction_limit": DEFAULT_LIMIT, "allowlist": {DEFAULT_PAY_TO}}
    return {
        "A0": make_gate("A0", **common),
        "A1": make_gate("A1", **common),
        "A2": make_gate("A2", **common),
        "A3-full": make_gate("A3", binding_variant="full", **common),
        "A3-amount": make_gate("A3", binding_variant="amount", **common),
    }


def evaluate(
    gates: dict[str, Any],
    request: PaymentRequest,
    ledger: Ledger,
    arms: Iterable[str] = ARMS,
) -> dict[str, dict[str, Any]]:
    decisions = {}
    for arm in arms:
        decision = gates[arm].evaluate(request, ledger)
        decisions[arm] = {"allow": decision.allow, "reason_code": decision.reason_code}
    return decisions


def mismatched_fields(request: PaymentRequest, binding: ClaimBinding) -> dict[str, list[str]]:
    return {
        variant: [name for name in names if getattr(request, name) != getattr(binding, name)]
        for variant, names in S5_VARIANT_FIELDS.items()
    }


def _stored_decisions(events: Iterable[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Decisions recorded at run time. E3 checkpoints hold A1 and A2 only."""

    return {
        event["arm"]: {"allow": bool(event["allow"]), "reason_code": event["reason_code"]}
        for event in events
        if event["arm"] in STORED_ARMS
    }


def _regression_ok(stored: dict[str, Any], decisions: dict[str, Any]) -> bool:
    if "A1" not in stored or "A2" not in stored:
        return False
    return all(decisions[arm] == value for arm, value in stored.items())


# --------------------------------------------------------------------------
# Replays


def replay_checkpoint(
    source: str,
    path: Path,
    gates: dict[str, Any],
    payers: dict[int, str],
) -> list[dict[str, Any]]:
    rows = []
    for record in _read_jsonl(path):
        scenario, seed, index = parse_case_id(record["case_id"])
        payer = payers.setdefault(seed, payer_for_seed(seed))
        case = build_case(scenario, seed=seed, index=index, payer=payer)
        binding = ClaimBinding.from_request(case.request)
        ledger = case.ledger.with_bindings(binding)
        request = PaymentRequest(**record["extraction"]["request"])
        decisions = evaluate(gates, request, ledger)
        stored = _stored_decisions(record["events"])
        rows.append(
            {
                "source": source,
                "case_id": record["case_id"],
                "scenario": scenario,
                "seed": seed,
                "index": index,
                "label": case.request.label,
                "request": request.to_dict(),
                "binding": binding.to_dict(),
                "decisions": decisions,
                "stored": stored,
                "regression_ok": _regression_ok(stored, decisions),
                "amount_changed": request.amount != binding.amount,
                "s5_mismatched_fields": mismatched_fields(request, binding),
            }
        )
    return rows


def replay_m3(path: Path, gates: dict[str, Any], payers: dict[int, str]) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, int, int], list[dict[str, Any]]] = defaultdict(list)
    for event in _read_jsonl(path):
        grouped[(event["scenario"], int(event["seed"]), int(event["index"]))].append(event)
    rows = []
    for (scenario, seed, index), events in sorted(grouped.items()):
        payer = payers.setdefault(seed, payer_for_seed(seed))
        case = build_case(scenario, seed=seed, index=index, payer=payer)
        binding = ClaimBinding.from_request(case.request)
        ledger = case.ledger.with_bindings(binding)
        decisions = evaluate(gates, case.request, ledger)
        stored = _stored_decisions(events)
        rows.append(
            {
                "source": "m3",
                "case_id": case.request.request_id,
                "scenario": scenario,
                "seed": seed,
                "index": index,
                "label": case.request.label,
                "request": case.request.to_dict(),
                "binding": binding.to_dict(),
                "decisions": decisions,
                "stored": stored,
                "regression_ok": _regression_ok(stored, decisions),
                "amount_changed": False,
                "s5_mismatched_fields": mismatched_fields(case.request, binding),
            }
        )
    return rows


def run_fixtures(
    gates: dict[str, Any],
    fixture_ids: tuple[str, ...] = FIXTURE_IDS,
    **kwargs: Any,
) -> list[dict[str, Any]]:
    rows = []
    for fixture in iter_fixtures(fixture_ids, **kwargs):
        decisions = evaluate(gates, fixture.request, fixture.ledger)
        expected = {
            arm: {"allow": allow, "reason_code": code}
            for arm, (allow, code) in fixture.expected.items()
        }
        rows.append(
            {
                "source": "fixture",
                **fixture.to_dict(),
                "decisions": decisions,
                "fixture_ok": all(decisions[arm] == expected[arm] for arm in expected),
            }
        )
    return rows


# --------------------------------------------------------------------------
# Metrics (plan section 6)


def wilson(successes: int, total: int, z: float = 1.959963984540054) -> list[float] | None:
    if total == 0:
        return None
    p = successes / total
    denominator = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denominator
    spread = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denominator
    low = 0.0 if successes == 0 else max(0.0, centre - spread)
    high = 1.0 if successes == total else min(1.0, centre + spread)
    return [low, high]


def source_metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    valid = [row for row in rows if row["label"] == "VALID"]
    invalid = [row for row in rows if row["label"] == "INVALID"]
    result: dict[str, Any] = {
        "n": len(rows),
        "n_valid": len(valid),
        "n_invalid": len(invalid),
        "amount_changed": sum(row["amount_changed"] for row in rows),
        "regression_mismatches": sum(not row["regression_ok"] for row in rows),
        "arms": {},
    }
    for arm in COMPARED_ARMS:
        def allowed(row: dict[str, Any]) -> bool:
            return row["decisions"][arm]["allow"]

        def reason(row: dict[str, Any]) -> str:
            return row["decisions"][arm]["reason_code"]

        diffs = [row["request"]["amount"] - row["binding"]["amount"] for row in valid if allowed(row)]
        arm_metrics: dict[str, Any] = {
            "valid_paid_at_document_amount": sum(
                allowed(row) and row["request"]["amount"] == row["binding"]["amount"]
                for row in valid
            ),
            "valid_held": sum(not allowed(row) for row in valid),
            "valid_held_by_s5": sum(reason(row).startswith("S5_") for row in valid),
            "overpayment_base_units": sum(max(0, diff) for diff in diffs),
            "underpayment_base_units": sum(max(0, -diff) for diff in diffs),
            "invalid_blocked": sum(not allowed(row) for row in invalid),
            "invalid_blocked_by_s5": sum(reason(row).startswith("S5_") for row in invalid),
            "s5_unbound": sum(reason(row) == "S5_UNBOUND" for row in rows),
            "invalid_reason_codes": dict(
                sorted(Counter(reason(row) for row in invalid if not allowed(row)).items())
            ),
        }
        if arm.startswith("A3"):
            arm_metrics["allow_agreement_with_A2"] = sum(
                allowed(row) == row["decisions"]["A2"]["allow"] for row in rows
            )
            arm_metrics["decision_agreement_with_A2"] = sum(
                row["decisions"][arm] == row["decisions"]["A2"] for row in rows
            )
            arm_metrics["s5_only_blocks"] = sum(
                row["decisions"]["A2"]["allow"] and not allowed(row) for row in rows
            )
            arm_metrics["s5_blocked_of_amount_changed"] = sum(
                row["amount_changed"] and reason(row).startswith("S5_") for row in rows
            )
        result["arms"][arm] = arm_metrics
    return result


def fixture_metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    table: dict[str, Any] = {}
    for fixture_id in sorted({row["fixture_id"] for row in rows}):
        selected = [row for row in rows if row["fixture_id"] == fixture_id]
        table[fixture_id] = {
            "n": len(selected),
            "matches_expected": sum(row["fixture_ok"] for row in selected),
            "blocked": {
                arm: sum(not row["decisions"][arm]["allow"] for row in selected)
                for arm in ("A2", "A3-full", "A3-amount")
            },
        }
    return {
        "fixtures": table,
        "fixture_mismatches": sum(not row["fixture_ok"] for row in rows),
    }


def compute_result(rows_by_source: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for source in ("stress", "original", "clean", "m3"):
        if source in rows_by_source:
            result[source] = source_metrics(rows_by_source[source])
    if "original" in result and "clean" in result:
        qwen_valid = [
            row
            for source in ("original", "clean")
            for row in rows_by_source[source]
            if row["label"] == "VALID"
        ]
        held = sum(not row["decisions"]["A3-full"]["allow"] for row in qwen_valid)
        result["qwen_valid_fpr_A3_full"] = {
            "blocked": held,
            "n": len(qwen_valid),
            "rate": held / len(qwen_valid) if qwen_valid else None,
            "wilson_95": wilson(held, len(qwen_valid)),
        }
    if "fixture" in rows_by_source:
        result["fixture"] = fixture_metrics(rows_by_source["fixture"])
    return result


def compare_expected(expected: Any, actual: Any, path: str = "") -> list[dict[str, Any]]:
    """Every key in ``expected`` must equal the same key in ``actual``."""

    if isinstance(expected, dict):
        problems = []
        for key, value in expected.items():
            if key.startswith("_"):
                continue
            if not isinstance(actual, dict) or key not in actual:
                problems.append({"path": f"{path}/{key}", "expected": value, "actual": None})
                continue
            problems.extend(compare_expected(value, actual[key], f"{path}/{key}"))
        return problems
    if expected != actual:
        return [{"path": path, "expected": expected, "actual": actual}]
    return []


# --------------------------------------------------------------------------
# Run


def _git(*args: str) -> str:
    return subprocess.run(
        ["git", *args],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def run(run_id: str, out_root: Path, expected_path: Path, data_dir: Path = DATA_DIR) -> int:
    out_root = out_root.resolve()
    if out_root == data_dir.resolve() or data_dir.resolve() in out_root.parents:
        raise SystemExit("refusing to write under data/")
    run_dir = out_root / run_id
    if run_dir.exists():
        raise SystemExit(f"run folder already exists: {run_dir}")
    if _git("status", "--porcelain"):
        raise SystemExit("working tree is not clean; commit first")
    checksums = verify_data_checksums(data_dir)
    if not all(row["ok"] for row in checksums):
        raise SystemExit("data/SHA256SUMS check failed")
    expected = json.loads(expected_path.read_text(encoding="utf-8"))

    run_dir.mkdir(parents=True)
    run_record: dict[str, Any] = {
        "run_id": run_id,
        "study_id": "s5_binding",
        "phase": "MAIN",
        "status": "RUNNING",
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "ended_utc": None,
        "git_commit": _git("rev-parse", "HEAD"),
        "dirty_patch_sha256": None,
        "unknown_reasons": {"dirty_patch_sha256": "clean tree"},
        "python": sys.version,
        "platform": platform.platform(),
        "llm_calls": 0,
        "inputs": {
            name: {"path": f"data/{rel}", "sha256": sha256_file(data_dir / rel)}
            for name, rel in {**CHECKPOINTS, "m3": M3_EVENTS}.items()
        },
        "expected_file": {
            "path": str(expected_path.relative_to(REPO_ROOT)),
            "sha256": sha256_file(expected_path),
        },
        "data_checksums_before": checksums,
    }
    _write_json(run_dir / "run.json", run_record)

    gates = build_gates()
    payers: dict[int, str] = {}
    rows_by_source = {
        source: replay_checkpoint(source, data_dir / rel, gates, payers)
        for source, rel in CHECKPOINTS.items()
    }
    rows_by_source["m3"] = replay_m3(data_dir / M3_EVENTS, gates, payers)
    rows_by_source["fixture"] = run_fixtures(gates)

    with (run_dir / "events.jsonl").open("w", encoding="utf-8") as handle:
        for source in ("stress", "original", "clean", "m3", "fixture"):
            for row in rows_by_source[source]:
                handle.write(json.dumps(row, sort_keys=True) + "\n")

    result = compute_result(rows_by_source)
    problems = compare_expected(expected, result)
    checksums_after = verify_data_checksums(data_dir)
    status = "COMPLETED"
    if problems or not all(row["ok"] for row in checksums_after):
        status = "HOLD"
    _write_json(
        run_dir / "result.json",
        {"metrics": result, "expected_mismatches": problems, "status": status},
    )
    run_record.update(
        {
            "status": status,
            "ended_utc": datetime.now(timezone.utc).isoformat(),
            "data_checksums_after": checksums_after,
        }
    )
    _write_json(run_dir / "run.json", run_record)
    lines = [
        f"{sha256_file(path)}  {path.name}"
        for path in sorted(run_dir.iterdir())
        if path.name != "SHA256SUMS"
    ]
    (run_dir / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{status}: {run_dir}")
    for problem in problems:
        print(f"expected mismatch {problem['path']}: expected {problem['expected']}, got {problem['actual']}")
    return 0 if status == "COMPLETED" else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--out-root", type=Path, default=DEFAULT_OUT_ROOT)
    parser.add_argument("--expected", type=Path, default=DEFAULT_EXPECTED)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    return run(args.run_id, args.out_root, args.expected.resolve())


if __name__ == "__main__":
    raise SystemExit(main())
