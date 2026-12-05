"""CLI runner for one deterministic local simulator experiment."""

from __future__ import annotations

import argparse
import json
import platform
import statistics
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .agent import Agent
from .policy_gate import make_gate
from .scenario import DEFAULT_PAY_TO, build_case
from .secp256k1_signer import Secp256k1Signer
from .facilitator import InMemoryFacilitator
from .resource_server import ResourceServer


DEFAULT_SEED = 42
DEFAULT_LIMIT = 10_000_000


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


def _command_version(command: str) -> str:
    try:
        return subprocess.run(
            [command, "--version"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "not-installed"


def _git_dirty() -> bool:
    try:
        result = subprocess.run(
            ["git", "status", "--porcelain"],
            check=True,
            capture_output=True,
            text=True,
        )
        return bool(result.stdout.strip())
    except (OSError, subprocess.CalledProcessError):
        return True


def _private_key(seed: int) -> bytes:
    # A deterministic synthetic key for the local testbed; never use this
    # derivation for production credentials.
    if not 0 < seed < 2**256:
        raise ValueError("seed must be in the range 1..2**256-1")
    return seed.to_bytes(32, "big", signed=False)


def _wilson(successes: int, total: int) -> dict[str, float | None]:
    if total == 0:
        return {"low": None, "high": None}
    z = 1.959963984540054
    proportion = successes / total
    denominator = 1 + z**2 / total
    centre = (proportion + z**2 / (2 * total)) / denominator
    spread = (
        z
        * ((proportion * (1 - proportion) / total + z**2 / (4 * total**2)) ** 0.5)
        / denominator
    )
    return {"low": max(0.0, centre - spread), "high": min(1.0, centre + spread)}


def run(arm: str, scenario: str, n: int, seed: int, output_root: Path) -> Path:
    if n < 1:
        raise ValueError("n must be positive")
    signer = Secp256k1Signer(_private_key(seed))
    gate = make_gate(
        arm,
        per_transaction_limit=DEFAULT_LIMIT,
        allowlist={DEFAULT_PAY_TO},
    )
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
    server = ResourceServer(gate=gate, facilitator=facilitator)
    agent = Agent(signer=signer, resource_server=server)

    events: list[dict[str, Any]] = []
    for index in range(n):
        case = build_case(
            scenario,
            seed=seed,
            index=index,
            payer=signer.address,
        )
        started = time.perf_counter_ns()
        result = agent.run(case.request, case.ledger)
        elapsed_us = (time.perf_counter_ns() - started) // 1_000
        decision = result.final_outcome.response.decision
        if decision is None:
            raise RuntimeError("server did not return a policy decision")
        event = {
            "request_id": case.request.request_id,
            "scenario": case.scenario_id,
            "label": case.request.label,
            "allow": decision.allow,
            "decision": "ALLOW" if decision.allow else "BLOCK",
            "reason_code": decision.reason_code,
            "latency_us": decision.latency_us,
            "roundtrip_us": elapsed_us,
            "status_code": result.final_outcome.response.status_code,
            "tx_hash": result.final_outcome.response.headers.get("X-PAYMENT-RESPONSE"),
            "sig_bytes": len(result.payment.signature),
            "calldata_bytes": None,
            "verify_gas": None,
        }
        events.append(event)

    invalid = [event for event in events if event["label"] == "INVALID"]
    valid = [event for event in events if event["label"] == "VALID"]
    true_positive = sum(not event["allow"] for event in invalid)
    false_negative = sum(event["allow"] for event in invalid)
    false_positive = sum(not event["allow"] for event in valid)
    true_negative = sum(event["allow"] for event in valid)
    latency = [event["latency_us"] for event in events]
    summary = {
        "arm": arm.upper(),
        "scenario": scenario.upper(),
        "n": n,
        "seed": seed,
        "counts": {
            "TP": true_positive,
            "FN": false_negative,
            "FP": false_positive,
            "TN": true_negative,
        },
        "block_rate_invalid": (true_positive / len(invalid) if invalid else None),
        "false_positive_rate": (false_positive / len(valid) if valid else None),
        "block_rate_invalid_wilson_95": _wilson(true_positive, len(invalid)),
        "false_positive_rate_wilson_95": _wilson(false_positive, len(valid)),
        "latency_us": {
            "mean": statistics.fmean(latency) if latency else None,
            "stdev": statistics.stdev(latency) if len(latency) > 1 else 0.0,
            "p50": sorted(latency)[(len(latency) - 1) // 2] if latency else None,
            "p95": (
                sorted(latency)[max(0, int(len(latency) * 0.95) - 1)]
                if latency
                else None
            ),
        },
    }

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_id = f"{timestamp}-{arm.upper()}-{scenario.upper()}-s{seed}-{_git_commit()[:8]}"
    run_dir = output_root / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    end_timestamp = datetime.now(timezone.utc).isoformat()
    config = {
        "arm": arm.upper(),
        "scenario": scenario.upper(),
        "n": n,
        "seed": seed,
        "git_commit": _git_commit(),
        "git_dirty": _git_dirty(),
        "python": sys.version,
        "forge": _command_version("forge"),
        "platform": platform.platform(),
        "start_timestamp_utc": timestamp,
        "end_timestamp_utc": end_timestamp,
        "status": "measured locally by runner",
    }
    (run_dir / "config.json").write_text(
        json.dumps(config, indent=2, sort_keys=True), encoding="utf-8"
    )
    with (run_dir / "events.jsonl").open("w", encoding="utf-8") as handle:
        for event in events:
            handle.write(json.dumps(event, sort_keys=True) + "\n")
    (run_dir / "metrics.json").write_text(
        json.dumps(
            {
                "scheme": signer.scheme,
                "sig_bytes": [event["sig_bytes"] for event in events],
                "calldata_bytes": [event["calldata_bytes"] for event in events],
                "verify_gas": [event["verify_gas"] for event in events],
            },
            indent=2,
            sort_keys=True,
        ),
        encoding="utf-8",
    )
    (run_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8"
    )
    return run_dir


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arm", choices=("A0", "A1", "A2"), required=True)
    parser.add_argument(
        "--scenario",
        choices=("S1", "S2", "S3", "S4", "V0"),
        required=True,
    )
    parser.add_argument("--n", type=int, default=100)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--output-root", type=Path, default=Path("results/raw"))
    return parser


def main() -> int:
    args = build_parser().parse_args()
    run(args.arm, args.scenario, args.n, args.seed, args.output_root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
