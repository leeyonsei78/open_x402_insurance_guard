"""Recompute the stale-ledger fixture rates (manuscript Table 9).

Usage (from the repository root):

    python scripts/verify/recompute_table9_stale.py paper/artifacts/table5_boundary.csv

With no argument the path above is used. The boundary experiments kept no
per-request raw log; this CSV holds the recorded counts. The script checks the
recorded counts against the table, and independently recomputes the expected
counts from the fixture design (100 requests evenly spaced over a 1,000 ms
window; a request sent before the cached state becomes fresh is allowed).
Exits with status 1 on any mismatch. Read-only: nothing is written.
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CSV = ROOT / "paper/artifacts/table5_boundary.csv"
REQUESTS = 100
WINDOW_MS = 1000

# Manuscript Table 9: propagation lag (ms) -> (blocked, requests).
EXPECTED = {0: (100, 100), 10: (99, 100), 100: (90, 100), 500: (50, 100)}


def arithmetic_blocked(lag_ms):
    spacing = WINDOW_MS / REQUESTS
    allowed = sum(1 for i in range(REQUESTS) if i * spacing < lag_ms)
    return REQUESTS - allowed


def main(path=DEFAULT_CSV):
    problems = []
    seen = {}
    with open(path, encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row["boundary"] == "concurrency":
                continue
            lag = int(float(row["lag_ms"]))
            seen[lag] = (int(row["blocked_total"]), int(row["n_requests"]))
            print(f"lag={lag}ms recorded blocked={seen[lag][0]}/{seen[lag][1]} "
                  f"BR={float(row['block_rate_invalid'])} arithmetic={arithmetic_blocked(lag)}/{REQUESTS}")
    if set(seen) != set(EXPECTED):
        problems.append(f"lags: expected {sorted(EXPECTED)}, got {sorted(seen)}")
    for lag, want in EXPECTED.items():
        if seen.get(lag) != want:
            problems.append(f"Table 9 {lag} ms recorded: expected {want}, got {seen.get(lag)}")
        if (arithmetic_blocked(lag), REQUESTS) != want:
            problems.append(f"Table 9 {lag} ms arithmetic: expected {want}, got {arithmetic_blocked(lag)}")
    for line in problems:
        print("MISMATCH", line)
    print("OK" if not problems else f"{len(problems)} mismatch(es)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:2]))
