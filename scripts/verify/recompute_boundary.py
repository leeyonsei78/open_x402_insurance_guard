"""Recompute the concurrency-boundary block rate with the invalid-request denominator.

The original run reported ``blocked_total / n_requests`` as
``block_rate_invalid`` (fixed in simulator/boundary.py, commit 2764f7a; the
committed table was corrected from the recorded counts by
amend_boundary_rates.py). In every trial exactly one of the ``workers``
requests is valid (the first duplicate-claim request, or the one request that
fits the remaining coverage), so the invalid-request denominator is
``n_requests - trials``. This script independently recomputes the rate and its
Wilson 95% interval from paper/artifacts/table5_boundary.csv; after the
correction ``reported_rate`` and ``invalid_BR`` agree.

Usage (from the repository root):

    python scripts/verify/recompute_boundary.py paper/artifacts/table5_boundary.csv

Read-only: nothing is written.
"""
import csv
import sys

Z = 1.959963984540054


def wilson(successes, total):
    p = successes / total
    denominator = 1 + Z**2 / total
    centre = (p + Z**2 / (2 * total)) / denominator
    spread = Z * ((p * (1 - p) / total + Z**2 / (4 * total**2)) ** 0.5) / denominator
    return max(0.0, centre - spread), min(1.0, centre + spread)


def main(path):
    with open(path, encoding="utf-8") as handle:
        rows = [row for row in csv.DictReader(handle) if row["boundary"] == "concurrency"]
    for row in rows:
        trials, n_requests = int(row["trials"]), int(row["n_requests"])
        accepted, blocked = int(row["accepted_total"]), int(row["blocked_total"])
        invalid = n_requests - trials  # one valid request per trial
        valid_accepted = min(accepted, trials)
        invalid_blocked = blocked
        low, high = wilson(invalid_blocked, invalid)
        print(
            f"{row['scenario']:<22} {row['mode']:<20} requests={n_requests} "
            f"invalid={invalid} accepted={accepted} blocked={blocked} "
            f"reported_rate={row['block_rate_invalid']} "
            f"invalid_BR={invalid_blocked}/{invalid}={invalid_blocked / invalid} "
            f"wilson95=[{low}, {high}] valid_accepted={valid_accepted}/{trials}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
