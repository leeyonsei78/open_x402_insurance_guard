"""Run the deterministic M3 experiment and emit paper-ready artifacts.

The simulator itself is intentionally transport-neutral and uses an in-memory
facilitator.  This script measures the policy path over the full x402-shaped
round trip, while the separate Foundry harness measures real Anvil settlement
gas.  Keeping those measurements separate avoids attributing EVM gas to a
request that the policy gate actually blocked.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import platform
import statistics
import subprocess
import sys
import time
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from simulator.agent import Agent
from simulator.boundary import BOUNDARY_COLUMNS, run_boundary_experiments
from simulator.facilitator import InMemoryFacilitator
from simulator.policy_gate import make_gate
from simulator.resource_server import ResourceServer
from simulator.scenario import DEFAULT_PAY_TO, build_case
from simulator.secp256k1_signer import Secp256k1Signer


ARMS = ("A0", "A1", "A2")
INVALID_SCENARIOS = ("S1", "S2", "S3", "S4")
ALL_SCENARIOS = INVALID_SCENARIOS + ("V0",)
DEFAULT_SEEDS = (42, 43, 44, 45, 46)
DEFAULT_N = 200
DEFAULT_LIMIT = 10_000_000
WARMUP = 50


@dataclass(frozen=True)
class Event:
    arm: str
    seed: int
    scenario: str
    index: int
    label: str
    allow: bool
    reason_code: str
    gate_latency_us: int
    roundtrip_us: int
    status_code: int
    sig_bytes: int
    tx_hash: str | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "arm": self.arm,
            "seed": self.seed,
            "scenario": self.scenario,
            "index": self.index,
            "label": self.label,
            "allow": self.allow,
            "decision": "ALLOW" if self.allow else "BLOCK",
            "reason_code": self.reason_code,
            "gate_latency_us": self.gate_latency_us,
            "roundtrip_us": self.roundtrip_us,
            "status_code": self.status_code,
            "sig_bytes": self.sig_bytes,
            "tx_hash": self.tx_hash,
        }


def _git(command: list[str], fallback: str) -> str:
    try:
        return subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return fallback


def _source_tree_dirty() -> bool:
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


def _wilson(successes: int, total: int) -> tuple[float | None, float | None]:
    if total == 0:
        return None, None
    z = 1.959963984540054
    p = successes / total
    denominator = 1 + z**2 / total
    centre = (p + z**2 / (2 * total)) / denominator
    spread = z * math.sqrt(p * (1 - p) / total + z**2 / (4 * total**2)) / denominator
    return max(0.0, centre - spread), min(1.0, centre + spread)


def _percentile(values: list[int], percentile: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    rank = max(1, math.ceil(percentile * len(ordered)))
    return float(ordered[rank - 1])


def _private_key(seed: int) -> bytes:
    if not 0 < seed < 2**256:
        raise ValueError("seed must be in the range 1..2**256-1")
    return seed.to_bytes(32, "big", signed=False)


def _agent(arm: str, seed: int) -> Agent:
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
    return Agent(
        signer=signer,
        resource_server=ResourceServer(gate=gate, facilitator=facilitator),
    )


def _run_event(agent: Agent, arm: str, seed: int, scenario: str, index: int) -> Event:
    signer = agent.signer
    case = build_case(
        scenario,
        seed=seed,
        index=index,
        payer=signer.address,
    )
    started = time.perf_counter_ns()
    result = agent.run(case.request, case.ledger)
    roundtrip_us = (time.perf_counter_ns() - started) // 1_000
    decision = result.final_outcome.response.decision
    if decision is None:
        raise RuntimeError("server did not return a policy decision")
    return Event(
        arm=arm,
        seed=seed,
        scenario=scenario,
        index=index,
        label=case.request.label,
        allow=decision.allow,
        reason_code=decision.reason_code,
        gate_latency_us=decision.latency_us,
        roundtrip_us=roundtrip_us,
        status_code=result.final_outcome.response.status_code,
        sig_bytes=len(result.payment.signature),
        tx_hash=result.final_outcome.response.headers.get("X-PAYMENT-RESPONSE"),
    )


def _measure(arms: Iterable[str], seeds: Iterable[int], n: int) -> list[Event]:
    measured: list[Event] = []
    for arm in arms:
        for seed in seeds:
            agent = _agent(arm, seed)
            # Warmup is deliberately excluded from every reported statistic.
            for warmup_index in range(-WARMUP, 0):
                _run_event(agent, arm, seed, "V0", warmup_index)
            for index, scenario in enumerate(
                scenario_id for scenario_id in ALL_SCENARIOS for _ in range(n)
            ):
                measured.append(_run_event(agent, arm, seed, scenario, index))
    return measured


def _confusion(events: list[Event]) -> dict[str, Any]:
    invalid = [event for event in events if event.label == "INVALID"]
    valid = [event for event in events if event.label == "VALID"]
    tp = sum(not event.allow for event in invalid)
    fn = sum(event.allow for event in invalid)
    fp = sum(not event.allow for event in valid)
    tn = sum(event.allow for event in valid)
    br_low, br_high = _wilson(tp, len(invalid))
    fpr_low, fpr_high = _wilson(fp, len(valid))
    return {
        "TP": tp,
        "FN": fn,
        "FP": fp,
        "TN": tn,
        "invalid_n": len(invalid),
        "valid_n": len(valid),
        "block_rate_invalid": tp / len(invalid) if invalid else None,
        "block_rate_invalid_wilson_low": br_low,
        "block_rate_invalid_wilson_high": br_high,
        "false_positive_rate": fp / len(valid) if valid else None,
        "false_positive_rate_wilson_low": fpr_low,
        "false_positive_rate_wilson_high": fpr_high,
    }


def _latency(events: list[Event]) -> dict[str, Any]:
    gate = [event.gate_latency_us for event in events]
    roundtrip = [event.roundtrip_us for event in events]
    return {
        "n": len(events),
        "gate_mean_us": statistics.fmean(gate) if gate else None,
        "gate_stdev_us": statistics.stdev(gate) if len(gate) > 1 else 0.0,
        "gate_p50_us": _percentile(gate, 0.50),
        "gate_p95_us": _percentile(gate, 0.95),
        "roundtrip_mean_us": statistics.fmean(roundtrip) if roundtrip else None,
        "roundtrip_stdev_us": (
            statistics.stdev(roundtrip) if len(roundtrip) > 1 else 0.0
        ),
        "roundtrip_p50_us": _percentile(roundtrip, 0.50),
        "roundtrip_p95_us": _percentile(roundtrip, 0.95),
    }


def _rows(events: list[Event], row_builder: Any) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, ...], list[Event]] = defaultdict(list)
    for event in events:
        key = row_builder(event)
        grouped[key].append(event)
    return [
        {"arm": key[0], **({"scenario": key[1]} if len(key) > 1 else {}), **value}
        for key, value in sorted(grouped.items())
    ]


def _confusion_rows(events: list[Event]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for arm in ARMS:
        arm_events = [event for event in events if event.arm == arm]
        rows.append({"arm": arm, "scenario": "ALL", **_confusion(arm_events)})
        for scenario in INVALID_SCENARIOS:
            invalid = [event for event in arm_events if event.scenario == scenario]
            valid = [event for event in arm_events if event.scenario == "V0"]
            rows.append(
                {
                    "arm": arm,
                    "scenario": scenario,
                    **_confusion(invalid + valid),
                }
            )
    return rows


def _latency_rows(events: list[Event]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for arm in ARMS:
        arm_events = [event for event in events if event.arm == arm]
        rows.append({"arm": arm, "scope": "ALL", **_latency(arm_events)})
        for scenario in ALL_SCENARIOS:
            rows.append(
                {
                    "arm": arm,
                    "scope": scenario,
                    **_latency(
                        [event for event in arm_events if event.scenario == scenario]
                    ),
                }
            )
    return rows


def _reason_rows(events: list[Event]) -> list[dict[str, Any]]:
    counts = Counter((event.arm, event.scenario, event.reason_code) for event in events)
    return [
        {
            "arm": arm,
            "scenario": scenario,
            "reason_code": reason,
            "count": count,
        }
        for (arm, scenario, reason), count in sorted(counts.items())
    ]


def _hypotheses(by_arm: dict[str, dict[str, Any]]) -> dict[str, Any]:
    a1_confusion = by_arm["A1"]["confusion"]
    a2_confusion = by_arm["A2"]["confusion"]
    a2_latency = by_arm["A2"]["latency"]
    a1_br = a1_confusion["block_rate_invalid"]
    a2_br = a2_confusion["block_rate_invalid"]
    a2_fpr = a2_confusion["false_positive_rate"]
    a2_p95_us = a2_latency["gate_p95_us"]
    return {
        "H1": {
            "criterion": "BR(A1) < 0.20",
            "observed": a1_br,
            "passed": a1_br < 0.20,
        },
        "H2": {
            "criterion": "BR(A2) - BR(A1) >= 0.90",
            "observed": a2_br - a1_br,
            "passed": a2_br - a1_br >= 0.90,
        },
        "H3": {
            "criterion": "FPR(A2) <= 0.01",
            "observed": a2_fpr,
            "passed": a2_fpr <= 0.01,
        },
        "H4": {
            "criterion": "A2 gate p95 < 10000 us (10 ms)",
            "observed_gate_p95_us": a2_p95_us,
            "observed_gate_p95_ms": a2_p95_us / 1_000,
            "passed": a2_p95_us < 10_000,
        },
    }


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _write_boundary_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=list(BOUNDARY_COLUMNS),
            extrasaction="ignore",
        )
        writer.writeheader()
        writer.writerows(rows)


def _load_gas(path: Path | None) -> dict[str, Any]:
    if path is None:
        return {
            "status": "not supplied",
            "note": "Run the Foundry Anvil settlement harness before publishing gas results.",
        }
    return json.loads(path.read_text(encoding="utf-8"))


def _svg_bar_chart(path: Path, confusion_rows: list[dict[str, Any]]) -> None:
    all_rows = {row["arm"]: row for row in confusion_rows if row["scenario"] == "ALL"}
    width, height = 900, 520
    chart_left, chart_top, chart_width, chart_height = 100, 60, 720, 330
    bar_width, gap = 55, 35
    colors = {"BR": "#1f6f8b", "FPR": "#d97706"}
    elements = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<text x="100" y="30" font-family="Arial" font-size="20" font-weight="bold">'
        "M3: invalid block rate and false-positive rate</text>",
    ]
    for tick in range(0, 101, 20):
        y = chart_top + chart_height - chart_height * tick / 100
        elements.append(
            f'<line x1="{chart_left}" y1="{y:.1f}" x2="{chart_left + chart_width}" '
            f'y2="{y:.1f}" stroke="#d1d5db"/>'
        )
        elements.append(
            f'<text x="55" y="{y + 5:.1f}" font-family="Arial" font-size="12">'
            f"{tick}%</text>"
        )
    for arm_index, arm in enumerate(ARMS):
        group_x = chart_left + 65 + arm_index * 210
        for metric_index, metric in enumerate(("BR", "FPR")):
            value = all_rows[arm][
                "block_rate_invalid" if metric == "BR" else "false_positive_rate"
            ]
            percent = (value or 0.0) * 100
            bar_x = group_x + metric_index * (bar_width + gap)
            bar_h = chart_height * percent / 100
            bar_y = chart_top + chart_height - bar_h
            elements.append(
                f'<rect x="{bar_x}" y="{bar_y:.1f}" width="{bar_width}" '
                f'height="{bar_h:.1f}" fill="{colors[metric]}"/>'
            )
            elements.append(
                f'<text x="{bar_x + bar_width / 2:.1f}" y="{bar_y - 7:.1f}" '
                f'text-anchor="middle" font-family="Arial" font-size="12">'
                f"{percent:.2f}%</text>"
            )
        elements.append(
            f'<text x="{group_x + bar_width + gap / 2:.1f}" '
            f'y="{chart_top + chart_height + 25}" text-anchor="middle" '
            f'font-family="Arial" font-size="14" font-weight="bold">{arm}</text>'
        )
    elements.extend(
        [
            f'<rect x="690" y="445" width="14" height="14" fill="{colors["BR"]}"/>',
            '<text x="712" y="457" font-family="Arial" font-size="13">BR</text>',
            f'<rect x="760" y="445" width="14" height="14" fill="{colors["FPR"]}"/>',
            '<text x="782" y="457" font-family="Arial" font-size="13">FPR</text>',
            '<text x="100" y="500" font-family="Arial" font-size="12">'
            "Wilson 95% CIs are reported in table1_confusion.csv.</text>",
            "</svg>",
        ]
    )
    path.write_text("\n".join(elements), encoding="utf-8")


def _validate_design(events: list[Event], n: int, seeds: tuple[int, ...]) -> None:
    expected = len(seeds) * n
    for arm in ARMS:
        for scenario in INVALID_SCENARIOS:
            subset = [
                event
                for event in events
                if event.arm == arm and event.scenario == scenario
            ]
            if len(subset) != expected:
                raise AssertionError(
                    f"{arm}/{scenario}: expected {expected}, got {len(subset)}"
                )
        valid = [
            event for event in events if event.arm == arm and event.scenario == "V0"
        ]
        if len(valid) != expected:
            raise AssertionError(f"{arm}/V0: expected {expected}, got {len(valid)}")
        for event in events:
            if event.arm != arm:
                continue
            if event.scenario in INVALID_SCENARIOS:
                expected_allow = arm == "A0"
                if arm == "A1":
                    expected_allow = True
                if event.allow != expected_allow:
                    raise AssertionError(f"unexpected decision: {event.to_dict()}")
            elif event.scenario == "V0" and not event.allow:
                raise AssertionError(f"valid control was blocked: {event.to_dict()}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n", type=int, default=DEFAULT_N)
    parser.add_argument(
        "--seeds",
        type=int,
        nargs="+",
        default=list(DEFAULT_SEEDS),
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("paper/artifacts"),
    )
    parser.add_argument(
        "--raw-root",
        type=Path,
        default=Path("results/raw"),
    )
    parser.add_argument("--gas-json", type=Path)
    parser.add_argument("--boundary-trials", type=int, default=200)
    parser.add_argument("--boundary-workers", type=int, default=8)
    parser.add_argument("--stale-n-requests", type=int, default=100)
    parser.add_argument("--stale-window-ms", type=int, default=1_000)
    args = parser.parse_args()
    if args.n < 1:
        raise SystemExit("--n must be positive")
    seeds = tuple(args.seeds)
    if not seeds:
        raise SystemExit("--seeds must not be empty")

    started = datetime.now(timezone.utc)
    git_commit = _git(["git", "rev-parse", "HEAD"], "UNCOMMITTED")
    git_dirty_before_run = _source_tree_dirty()
    events = _measure(ARMS, seeds, args.n)
    _validate_design(events, args.n, seeds)
    boundary_rows, boundary_summary = run_boundary_experiments(
        concurrency_trials=args.boundary_trials,
        concurrency_workers=args.boundary_workers,
        stale_n_requests=args.stale_n_requests,
        stale_observation_window_ms=args.stale_window_ms,
    )
    args.output_dir.mkdir(parents=True, exist_ok=True)

    confusion_rows = _confusion_rows(events)
    latency_rows = _latency_rows(events)
    reason_rows = _reason_rows(events)
    gas = _load_gas(args.gas_json)

    _write_csv(args.output_dir / "table1_confusion.csv", confusion_rows)
    _write_csv(args.output_dir / "table2_latency.csv", latency_rows)
    _write_csv(args.output_dir / "table3_reason_codes.csv", reason_rows)
    _write_boundary_csv(args.output_dir / "table5_boundary.csv", boundary_rows)
    _svg_bar_chart(args.output_dir / "fig2_br_fpr.svg", confusion_rows)

    by_arm = {
        arm: {
            "confusion": next(
                row
                for row in confusion_rows
                if row["arm"] == arm and row["scenario"] == "ALL"
            ),
            "latency": next(
                row
                for row in latency_rows
                if row["arm"] == arm and row["scope"] == "ALL"
            ),
        }
        for arm in ARMS
    }
    hypotheses = _hypotheses(by_arm)
    (args.output_dir / "hypotheses.json").write_text(
        json.dumps(hypotheses, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    finished = datetime.now(timezone.utc)
    raw_run_id = (
        f"{finished.strftime('%Y%m%dT%H%M%SZ')}-M3-"
        f"s{''.join(str(seed) + '-' for seed in seeds)}{git_commit[:8]}"
    )
    manifest = {
        "status": "measured locally",
        "started_at_utc": started.isoformat(),
        "finished_at_utc": finished.isoformat(),
        "git_commit": git_commit,
        "git_dirty_before_run": git_dirty_before_run,
        "git_dirty_scope": "source tree excluding generated paper/artifacts",
        "python": sys.version,
        "platform": platform.platform(),
        "forge": _git(["forge", "--version"], "not-installed"),
        "anvil": _git(["anvil", "--version"], "not-installed"),
        "n_per_scenario": args.n,
        "seeds": list(seeds),
        "warmup_per_arm_seed": WARMUP,
        "measured_events": len(events),
        "events_per_arm": len(events) // len(ARMS),
        "events_per_seed_arm": len(ALL_SCENARIOS) * args.n,
        "scenario_protocol": {
            "invalid": {scenario: args.n for scenario in INVALID_SCENARIOS},
            "valid_control": args.n,
        },
        "invariants": {
            "same_cases_reused_across_arms": True,
            "a1_allows_s1_to_s4": True,
            "a2_blocks_s1_to_s4": True,
            "valid_control_blocked": False,
            "wilson_confidence_level": 0.95,
            "latency_warmup_excluded": True,
        },
        "arms": by_arm,
        "boundary": boundary_summary,
        "hypotheses": hypotheses,
        "onchain_gas": gas,
        "raw_run_id": raw_run_id,
    }
    raw_dir = args.raw_root / raw_run_id
    raw_dir.mkdir(parents=True, exist_ok=False)
    (raw_dir / "config.json").write_text(
        json.dumps(
            {
                "arms": list(ARMS),
                "n_per_scenario": args.n,
                "seeds": list(seeds),
                "warmup_per_arm_seed": WARMUP,
                "boundary": boundary_summary["protocol"],
                "git_commit": manifest["git_commit"],
                "git_dirty_before_run": manifest["git_dirty_before_run"],
                "git_dirty_scope": manifest["git_dirty_scope"],
                "python": sys.version,
                "forge": manifest["forge"],
                "anvil": manifest["anvil"],
                "platform": manifest["platform"],
                "start_timestamp_utc": started.isoformat(),
                "end_timestamp_utc": finished.isoformat(),
                "status": "measured locally by M3 batch runner",
            },
            indent=2,
            sort_keys=True,
        ),
        encoding="utf-8",
    )
    with (raw_dir / "events.jsonl").open("w", encoding="utf-8") as handle:
        for event in events:
            handle.write(json.dumps(event.to_dict(), sort_keys=True) + "\n")
    (raw_dir / "metrics.json").write_text(
        json.dumps(
            {
                "scheme": "eip712-secp256k1",
                "sig_bytes": [event.sig_bytes for event in events],
                "calldata_bytes": [None for _ in events],
                "verify_gas": [None for _ in events],
                "gas_scope": "see onchain_gas.json; blocked requests have no tx",
            },
            indent=2,
            sort_keys=True,
        ),
        encoding="utf-8",
    )
    (raw_dir / "summary.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    (args.output_dir / "summary.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    (args.output_dir / "run_manifest.json").write_text(
        json.dumps(
            {
                "git_commit": manifest["git_commit"],
                "n_per_scenario": args.n,
                "seeds": list(seeds),
                "warmup_per_arm_seed": WARMUP,
                "measured_events": len(events),
                "artifact_files": [
                    "summary.json",
                    "table1_confusion.csv",
                    "table2_latency.csv",
                    "table3_reason_codes.csv",
                    "table4_gas.csv (from onchain gas artifact)",
                    "table5_boundary.csv",
                    "hypotheses.json",
                    "fig2_br_fpr.svg",
                ],
            },
            indent=2,
            sort_keys=True,
        ),
        encoding="utf-8",
    )
    print(json.dumps(manifest["arms"], indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
