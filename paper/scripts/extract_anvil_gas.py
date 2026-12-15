"""Extract gas-used receipts from a Foundry Anvil broadcast artifact."""

from __future__ import annotations

import argparse
import csv
import json
import math
import platform
import statistics
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _version(command: str) -> str:
    try:
        return subprocess.run(
            [command, "--version"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "not-installed"


def _percentile(values: list[int], percentile: float) -> float:
    """Nearest-rank percentile, the same definition as paper/scripts/run_m3.py.

    The previous ``int(n * p) - 1`` index under-selected by one rank whenever
    ``n * p`` was not an integer (for n=5: p50 took the 2nd value, p95 the 4th).
    """
    ordered = sorted(values)
    rank = max(1, math.ceil(percentile * len(ordered)))
    return float(ordered[rank - 1])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        type=Path,
        default=Path(
            "contracts/broadcast/AnvilSettlement.s.sol/31337/run-latest.json"
        ),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("paper/artifacts/onchain_gas.json"),
    )
    args = parser.parse_args()
    broadcast = json.loads(args.input.read_text(encoding="utf-8"))
    receipts = {
        receipt["transactionHash"].lower(): receipt
        for receipt in broadcast["receipts"]
    }
    transactions = {
        transaction["hash"].lower(): transaction
        for transaction in broadcast["transactions"]
    }
    rows: list[dict[str, Any]] = []
    for tx_hash, transaction in transactions.items():
        if not str(transaction.get("function", "")).startswith("settle("):
            continue
        receipt = receipts[tx_hash]
        rows.append(
            {
                "tx_hash": transaction["hash"],
                "function": transaction["function"],
                "contract_address": transaction["contractAddress"],
                "block_number": int(receipt["blockNumber"], 16),
                "status": int(receipt["status"], 16),
                "gas_used": int(receipt["gasUsed"], 16),
            }
        )
    if not rows:
        raise SystemExit("No settle transaction receipts found")
    gas = [int(row["gas_used"]) for row in rows]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    result = {
        "status": "measured on local Anvil",
        "measured_at_utc": datetime.now(timezone.utc).isoformat(),
        "chain_id": 31337,
        "anvil": _version("anvil"),
        "platform": platform.platform(),
        "source_broadcast": str(args.input),
        "contract_address": rows[0]["contract_address"],
        "scope": "accepted InsuranceSettlement.settle transactions",
        "note": (
            "Gas is measured only when a policy arm allows a request to reach "
            "the settlement contract. Blocked requests have no on-chain tx."
        ),
        "n": len(gas),
        "gas_used": gas,
        "gas_summary": {
            "mean": statistics.fmean(gas),
            "stdev": statistics.stdev(gas) if len(gas) > 1 else 0.0,
            "min": min(gas),
            "max": max(gas),
            "p50": _percentile(gas, 0.50),
            "p95": _percentile(gas, 0.95),
        },
        "transactions": rows,
    }
    args.output.write_text(
        json.dumps(result, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    table_path = args.output.with_name("table4_gas.csv")
    with table_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "scope",
                "n",
                "mean_gas_used",
                "stdev_gas_used",
                "min_gas_used",
                "max_gas_used",
                "p50_gas_used",
                "p95_gas_used",
                "contract_address",
            ],
        )
        writer.writeheader()
        writer.writerow(
            {
                "scope": result["scope"],
                "n": result["n"],
                "mean_gas_used": result["gas_summary"]["mean"],
                "stdev_gas_used": result["gas_summary"]["stdev"],
                "min_gas_used": result["gas_summary"]["min"],
                "max_gas_used": result["gas_summary"]["max"],
                "p50_gas_used": result["gas_summary"]["p50"],
                "p95_gas_used": result["gas_summary"]["p95"],
                "contract_address": result["contract_address"],
            }
        )
    print(json.dumps(result["gas_summary"], indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
