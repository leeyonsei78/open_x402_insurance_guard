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


def _gas_summary(gas: list[int]) -> dict[str, float]:
    return {
        "mean": statistics.fmean(gas),
        "stdev": statistics.stdev(gas) if len(gas) > 1 else 0.0,
        "min": min(gas),
        "max": max(gas),
        "p50": _percentile(gas, 0.50),
        "p95": _percentile(gas, 0.95),
    }


def _recompute_into(target: Path, json_key: str, source: Path, gas: list[int]) -> int:
    """Recompute ``gas_summary`` inside an existing artifact, keeping all other fields.

    The object at ``json_key`` (dot path; empty for the top level) must record
    the same gas values, in order, as the settle receipts in ``source``: either
    as ``gas_used`` or as ``transactions[].gas_used``. Only the keys already in
    its ``gas_summary`` are rewritten; ``recomputed_at_utc`` and
    ``recomputed_from`` are added. The file's key order, indentation, ASCII
    escaping and trailing newline are preserved.
    """
    raw = target.read_text(encoding="utf-8")
    document = json.loads(raw)
    holder = document
    for part in filter(None, json_key.split(".")):
        holder = holder[part]
    recorded = holder.get("gas_used")
    if recorded is None:
        recorded = [row["gas_used"] for row in holder["transactions"]]
    if [int(value) for value in recorded] != gas:
        raise SystemExit(
            f"{target}: recorded gas {recorded} does not match receipts {gas} in {source}"
        )
    summary = _gas_summary(gas)
    unknown = set(holder["gas_summary"]) - set(summary)
    if unknown:
        raise SystemExit(f"{target}: cannot recompute gas_summary keys {sorted(unknown)}")
    holder["gas_summary"] = {key: summary[key] for key in holder["gas_summary"]}
    holder["recomputed_at_utc"] = datetime.now(timezone.utc).isoformat()
    holder["recomputed_from"] = source.as_posix()
    sort_keys = json.dumps(json.loads(raw), indent=2, sort_keys=True) == raw.rstrip("\n")
    text = json.dumps(
        document,
        indent=2,
        sort_keys=sort_keys,
        ensure_ascii=raw.isascii(),
    )
    target.write_text(text + ("\n" if raw.endswith("\n") else ""), encoding="utf-8")
    print(json.dumps(holder["gas_summary"], indent=2, sort_keys=True))
    return 0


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
    parser.add_argument(
        "--recompute-into",
        type=Path,
        help=(
            "Existing JSON artifact whose gas_summary is recomputed in place from "
            "the --input receipts; no new measurement metadata is written."
        ),
    )
    parser.add_argument(
        "--json-key",
        default="",
        help="Dot path of the object holding gas_summary in --recompute-into.",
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
    if args.recompute_into is not None:
        return _recompute_into(args.recompute_into, args.json_key, args.input, gas)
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
        "gas_summary": _gas_summary(gas),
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
