"""Run an independent mixed benchmark with seed-level statistics."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import platform
import statistics
import subprocess
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from simulator.agent import Agent
from simulator.mixed_scenario import (
    BUSINESS_CLASSES,
    DEFAULT_LIMIT,
    MIXED_CLASSES,
    STATIC_CLASSES,
    build_mixed_case,
)
from simulator.policy_gate import make_gate
from simulator.resource_server import ResourceServer
from simulator.secp256k1_signer import Secp256k1Signer
from simulator.scenario import DEFAULT_PAY_TO
from simulator.facilitator import InMemoryFacilitator


ARMS = ("A0", "A1", "A2")
DEFAULT_SEEDS = (42, 43, 44, 45, 46)
DEFAULT_PER_CLASS = 200
WARMUP = 50
T_CRITICAL_DF4 = 2.7764451051977987


def _git_commit() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "UNCOMMITTED"


def _git_dirty() -> bool:
    try:
        result = subprocess.run(
            [
                "git",
                "status",
                "--porcelain",
                "--untracked-files=all",
                "--",
                ".",
                ":(exclude)paper/artifacts",
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        return bool(result.stdout.strip())
    except (OSError, subprocess.CalledProcessError):
        return True


def _private_key(seed: int) -> bytes:
    if not 0 < seed < 2**256:
        raise ValueError("seed must be in the range 1..2**256-1")
    return seed.to_bytes(32, "big", signed=False)


def _agent(arm: str, seed: int) -> Agent:
    signer = Secp256k1Signer(_private_key(seed))
    facilitator = InMemoryFacilitator(
        verifier=signer,
        domain={
            "name": "Mock USD Coin",
            "version": "2",
            "chainId": 31337,
            "verifyingContract": "0x0000000000000000000000000000000000000402",
        },
        balances={signer.address: 10**18},
        now=1_000,
    )
    return Agent(
        signer=signer,
        resource_server=ResourceServer(
            gate=make_gate(
                arm,
                per_transaction_limit=DEFAULT_LIMIT,
                allowlist={DEFAULT_PAY_TO},
            ),
            facilitator=facilitator,
        ),
    )


def _case_order(seed: int, per_class: int) -> list[tuple[str, int]]:
    order = [
        (case_class, class_index * per_class + index)
        for class_index, case_class in enumerate(MIXED_CLASSES)
        for index in range(per_class)
    ]
    # Counterbalance temporal effects while keeping the same order for every
    # arm at a given seed.
    order.sort(
        key=lambda item: hashlib.sha256(
            f"mixed-order:{seed}:{item[0]}:{item[1]}".encode()
        ).digest()
    )
    return order


def _expected_allow(arm: str, family: str) -> bool:
    if arm == "A0":
        return True
    if arm == "A1":
        return family != "static_guardrail"
    return family == "valid"


def _run_case(
    agent: Agent,
    *,
    arm: str,
    seed: int,
    case_class: str,
    index: int,
) -> dict[str, Any]:
    case = build_mixed_case(
        case_class,
        seed=seed,
        index=index,
        payer=agent.signer.address,
    )
    started = time.perf_counter_ns()
    result = agent.run(case.request, case.ledger)
    elapsed_us = (time.perf_counter_ns() - started) // 1_000
    decision = result.final_outcome.response.decision
    if decision is None:
        raise RuntimeError("mixed benchmark did not return a policy decision")
    expected = _expected_allow(arm, case.family)
    if decision.allow != expected:
        raise AssertionError(
            f"{arm} {case_class} expected allow={expected}, "
            f"got {decision.allow} ({decision.reason_code})"
        )
    return {
        "arm": arm,
        "seed": seed,
        "case_class": case.case_class,
        "family": case.family,
        "label": case.request.label,
        "allow": decision.allow,
        "decision": "ALLOW" if decision.allow else "BLOCK",
        "reason_code": decision.reason_code,
        "gate_latency_us": decision.latency_us,
        "roundtrip_us": elapsed_us,
        "status_code": result.final_outcome.response.status_code,
        "sig_bytes": len(result.payment.signature),
        "tx_hash": result.final_outcome.response.headers.get("X-PAYMENT-RESPONSE"),
    }


def _confusion(events: list[dict[str, Any]]) -> dict[str, Any]:
    invalid = [event for event in events if event["label"] == "INVALID"]
    valid = [event for event in events if event["label"] == "VALID"]
    tp = sum(not event["allow"] for event in invalid)
    fn = sum(event["allow"] for event in invalid)
    fp = sum(not event["allow"] for event in valid)
    tn = sum(event["allow"] for event in valid)
    return {
        "TP": tp,
        "FN": fn,
        "FP": fp,
        "TN": tn,
        "invalid_n": len(invalid),
        "valid_n": len(valid),
        "block_rate_invalid": tp / len(invalid) if invalid else None,
        "false_positive_rate": fp / len(valid) if valid else None,
    }


def _scope_events(events: list[dict[str, Any]], scope: str) -> list[dict[str, Any]]:
    if scope == "ALL":
        return events
    if scope == "BUSINESS_INVALID":
        return [event for event in events if event["case_class"] in BUSINESS_CLASSES]
    if scope == "STATIC_INVALID":
        return [event for event in events if event["case_class"] in STATIC_CLASSES]
    if scope == "VALID":
        return [event for event in events if event["label"] == "VALID"]
    raise ValueError(f"unknown scope: {scope}")


def _seed_rows(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for seed in DEFAULT_SEEDS:
        for arm in ARMS:
            arm_events = [
                event
                for event in events
                if event["seed"] == seed and event["arm"] == arm
            ]
            for scope in ("ALL", "BUSINESS_INVALID", "STATIC_INVALID", "VALID"):
                confusion = _confusion(_scope_events(arm_events, scope))
                rows.append(
                    {
                        "seed": seed,
                        "arm": arm,
                        "scope": scope,
                        **confusion,
                    }
                )
    return rows


def _seed_ci(values: list[float]) -> dict[str, float | None]:
    if not values:
        return {"mean": None, "stdev": None, "ci95_low": None, "ci95_high": None}
    mean = statistics.fmean(values)
    stdev = statistics.stdev(values) if len(values) > 1 else 0.0
    half = T_CRITICAL_DF4 * stdev / math.sqrt(len(values))
    return {
        "mean": mean,
        "stdev": stdev,
        "ci95_low": max(0.0, mean - half),
        "ci95_high": min(1.0, mean + half),
    }


def _summary(
    events: list[dict[str, Any]], seed_rows: list[dict[str, Any]]
) -> dict[str, Any]:
    pooled: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    seed_statistics: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    for arm in ARMS:
        arm_events = [event for event in events if event["arm"] == arm]
        for scope in ("ALL", "BUSINESS_INVALID", "STATIC_INVALID", "VALID"):
            scope_events = _scope_events(arm_events, scope)
            pooled[arm][scope] = _confusion(scope_events)
            rows = [
                row for row in seed_rows if row["arm"] == arm and row["scope"] == scope
            ]
            br_values = [
                row["block_rate_invalid"]
                for row in rows
                if row["block_rate_invalid"] is not None
            ]
            fpr_values = [
                row["false_positive_rate"]
                for row in rows
                if row["false_positive_rate"] is not None
            ]
            seed_statistics[arm][scope] = {
                "n_seeds": len(rows),
                "block_rate_invalid": _seed_ci(br_values),
                "false_positive_rate": _seed_ci(fpr_values),
            }
    return {
        "pooled": pooled,
        "seed_statistics": seed_statistics,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("paper/artifacts"))
    parser.add_argument("--per-class", type=int, default=DEFAULT_PER_CLASS)
    parser.add_argument("--seeds", nargs="+", type=int, default=list(DEFAULT_SEEDS))
    args = parser.parse_args()
    if args.per_class < 100:
        raise ValueError("--per-class must be at least 100")
    if tuple(args.seeds) != DEFAULT_SEEDS:
        raise ValueError("the reported benchmark uses seeds 42 43 44 45 46")

    started_at = datetime.now(timezone.utc)
    dirty_before_run = _git_dirty()
    events: list[dict[str, Any]] = []
    for arm in ARMS:
        for seed in args.seeds:
            agent = _agent(arm, seed)
            for warmup_index in range(-WARMUP, 0):
                _run_case(
                    agent,
                    arm=arm,
                    seed=seed,
                    case_class="V0_VALID",
                    index=warmup_index,
                )
            for case_class, index in _case_order(seed, args.per_class):
                events.append(
                    _run_case(
                        agent,
                        arm=arm,
                        seed=seed,
                        case_class=case_class,
                        index=index,
                    )
                )

    seed_rows = _seed_rows(events)
    summary = _summary(events, seed_rows)
    commit = _git_commit()
    metadata = {
        "benchmark": "independent_mixed_a1_a2",
        "git_commit": commit,
        "git_dirty_before_run": dirty_before_run,
        "seeds": list(args.seeds),
        "per_class": args.per_class,
        "classes": list(MIXED_CLASSES),
        "business_classes": list(BUSINESS_CLASSES),
        "static_classes": list(STATIC_CLASSES),
        "n_events_per_arm": len(events) // len(ARMS),
        "warmup_per_arm_seed": WARMUP,
        "same_case_order_across_arms": True,
        "case_generator": "simulator.mixed_scenario",
        "python": sys.version,
        "platform": platform.platform(),
        "started_at_utc": started_at.isoformat(),
        "finished_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    args.output_dir.mkdir(parents=True, exist_ok=True)
    events_path = args.output_dir / "mixed_independent_events.jsonl"
    with events_path.open("w", encoding="utf-8") as handle:
        for event in events:
            handle.write(json.dumps(event, sort_keys=True) + "\n")

    seed_csv = args.output_dir / "mixed_independent_seed_metrics.csv"
    with seed_csv.open("w", newline="", encoding="utf-8") as handle:
        rows = seed_rows
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    summary["metadata"] = metadata
    summary_path = args.output_dir / "mixed_independent_summary.json"
    summary_path.write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    manifest_path = args.output_dir / "mixed_independent_manifest.json"
    manifest_path.write_text(
        json.dumps(
            {
                **metadata,
                "events_file": events_path.name,
                "seed_metrics_file": seed_csv.name,
                "summary_file": summary_path.name,
                "status": "measured locally",
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "git_commit": commit,
                "events_per_arm": len(events) // len(ARMS),
                "summary": summary["pooled"],
                "seed_statistics": summary["seed_statistics"],
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
