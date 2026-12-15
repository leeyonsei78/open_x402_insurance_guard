"""Recompute LLM end-to-end latency percentiles per arm.

Accepts either published event files (one event per line, e.g.
paper/artifacts/e2e_llm_events.jsonl) or raw checkpoints (one document per
line with nested "events", e.g. data/e2e_llm/*/completed_cases.jsonl).

Usage (from the repository root):

    python scripts/verify/recompute_e2e.py \
        paper/artifacts/e2e_llm_clean_run_events.jsonl \
        data/e2e_llm/e2e_llm_clean_run_checkpoint/completed_cases.jsonl

Percentiles use the nearest-rank definition of simulator/e2e_llm.py.
Read-only: nothing is written.
"""
import json
import math
import sys
from collections import defaultdict


def nearest_rank(values, q):
    ordered = sorted(values)
    return ordered[max(1, math.ceil(q * len(ordered))) - 1]


def main(paths):
    for path in paths:
        events = []
        with open(path, encoding="utf-8") as handle:
            for line in handle:
                record = json.loads(line)
                events.extend(record["events"] if "events" in record else [record])
        by_arm = defaultdict(list)
        for event in events:
            by_arm[event["arm"]].append(event)
        print(f"== {path} events={len(events)}")
        for arm, arm_events in sorted(by_arm.items()):
            gate = [e["gate_latency_us"] for e in arm_events]
            roundtrip = [e["x402_roundtrip_us"] / 1000 for e in arm_events]
            e2e = [e["e2e_latency_ms"] for e in arm_events]
            llm = [e["llm_latency_ms"] for e in arm_events]
            print(
                f"  {arm} n={len(arm_events)} "
                f"gate p50/p95={nearest_rank(gate, .5)}/{nearest_rank(gate, .95)} us | "
                f"roundtrip p50/p95={nearest_rank(roundtrip, .5):.3f}/{nearest_rank(roundtrip, .95):.3f} ms | "
                f"e2e p50/p95={nearest_rank(e2e, .5):.4f}/{nearest_rank(e2e, .95):.4f} ms | "
                f"llm p50/p95={nearest_rank(llm, .5):.4f}/{nearest_rank(llm, .95):.4f} ms"
            )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
