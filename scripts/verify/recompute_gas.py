"""Recompute settle() gas statistics directly from Foundry broadcast receipts.

Usage (from the repository root):

    python scripts/verify/recompute_gas.py \
        data/broadcast/anvil_31337/run-latest.json \
        data/broadcast/base_sepolia_84532/run-latest.json

Only transactions whose function starts with ``settle(`` are counted.
Percentiles use the nearest-rank definition (as in paper/scripts/run_m3.py);
the plain median is printed as a cross-check. Read-only: nothing is written.
"""
import json
import math
import statistics
import sys


def nearest_rank(values, q):
    ordered = sorted(values)
    return ordered[max(1, math.ceil(q * len(ordered))) - 1]


def main(paths):
    for path in paths:
        with open(path, encoding="utf-8") as handle:
            broadcast = json.load(handle)
        receipts = {r["transactionHash"].lower(): r for r in broadcast["receipts"]}
        rows = []
        for tx in broadcast["transactions"]:
            if not str(tx.get("function", "")).startswith("settle("):
                continue
            receipt = receipts[tx["hash"].lower()]
            calldata = bytes.fromhex(tx["transaction"]["input"][2:])
            zero = calldata.count(0)
            calldata_gas = 4 * zero + 16 * (len(calldata) - zero)
            rows.append((tx["hash"], int(receipt["blockNumber"], 16),
                         int(receipt["status"], 16), int(receipt["gasUsed"], 16),
                         calldata_gas))
        gas = [row[3] for row in rows]
        print(f"== {path} chain={broadcast.get('chain')} commit={broadcast.get('commit')}")
        for tx_hash, block, status, used, calldata_gas in rows:
            # execution = gasUsed - 21,000 intrinsic - calldata (4/16 gas per zero/nonzero byte)
            print(f"  {tx_hash} block={block} status={status} gasUsed={used} "
                  f"calldata={calldata_gas} execution={used - 21_000 - calldata_gas}")
        print(
            f"  n={len(gas)} min={min(gas)} p50={nearest_rank(gas, .5)} "
            f"median={statistics.median(gas)} p95={nearest_rank(gas, .95)} "
            f"mean={statistics.fmean(gas)} stdev={statistics.stdev(gas)} max={max(gas)}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
