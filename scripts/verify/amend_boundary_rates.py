"""Recompute the concurrency block rate and Wilson interval from recorded counts.

Analysis-only correction (no new measurement). The original run divided the
blocked count by all requests (``n_requests``); the corrected definition in
simulator/boundary.py (commit 2764f7a) divides blocked *invalid* requests by the
``trials * (workers - 1)`` invalid requests, because each trial holds exactly
one valid request.

Only three fields of the ``boundary == "concurrency"`` rows are rewritten:
``block_rate_invalid``, ``block_rate_wilson_low`` and ``block_rate_wilson_high``.
Every other column and every measured count is left as recorded. The Wilson
formula is imported from simulator/boundary.py so it matches the fixed code.

Blocked invalid requests equal ``blocked_total`` only if every trial accepted
at least one request (so no valid request was blocked). The CSV keeps totals,
not per-trial counts, so the script derives this from the recorded totals and
stops if it cannot:
  * all requests accepted (accepted_total == trials * workers), or
  * exactly one accepted per trial (accepted_total == trials and
    double_pass_trials == 0).

Usage (from the repository root):

    python scripts/verify/amend_boundary_rates.py            # dry run: print old -> new
    python scripts/verify/amend_boundary_rates.py --write    # rewrite both files in place

Files: paper/artifacts/table5_boundary.csv and the ``boundary.rows`` of
paper/artifacts/summary.json. Formatting (column order, line endings, JSON key
order, indentation, trailing newline) is preserved.
"""
import argparse
import csv
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from simulator.boundary import _wilson  # noqa: E402

CSV_PATH = ROOT / "paper/artifacts/table5_boundary.csv"
JSON_PATH = ROOT / "paper/artifacts/summary.json"
FIELDS = ("block_rate_invalid", "block_rate_wilson_low", "block_rate_wilson_high")
COUNT_FIELDS = ("trials", "workers", "n_requests", "accepted_total", "blocked_total", "double_pass_trials")


def corrected(row):
    trials, workers = int(row["trials"]), int(row["workers"])
    accepted, blocked = int(row["accepted_total"]), int(row["blocked_total"])
    double_pass = int(row["double_pass_trials"])
    if accepted + blocked != trials * workers or int(row["n_requests"]) != trials * workers:
        raise SystemExit(f"inconsistent counts in row {row}")
    every_trial_accepted = accepted == trials * workers or (accepted == trials and double_pass == 0)
    if not every_trial_accepted:
        raise SystemExit(f"cannot derive blocked invalid requests from totals: {row}")
    invalid = trials * (workers - 1)
    low, high = _wilson(blocked, invalid)
    return {"block_rate_invalid": blocked / invalid, "block_rate_wilson_low": low, "block_rate_wilson_high": high}


def amend_csv(write):
    raw = CSV_PATH.read_bytes().decode("utf-8")
    terminator = "\r\n" if "\r\n" in raw else "\n"
    reader = csv.DictReader(io.StringIO(raw, newline=""))
    fieldnames, rows = reader.fieldnames, list(reader)
    changes = {}
    for row in rows:
        if row["boundary"] != "concurrency":
            continue
        new = corrected(row)
        key = (row["scenario"], row["mode"])
        changes[key] = ({field: row[field] for field in FIELDS}, new, {f: row[f] for f in COUNT_FIELDS})
        for field in FIELDS:
            row[field] = repr(new[field])
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=fieldnames, lineterminator=terminator)
    writer.writeheader()
    writer.writerows(rows)
    if write:
        CSV_PATH.write_bytes(out.getvalue().encode("utf-8"))
    return changes


def amend_json(write, csv_changes):
    raw = JSON_PATH.read_text(encoding="utf-8")
    document = json.loads(raw)
    seen = 0
    for row in document["boundary"]["rows"]:
        if row["boundary"] != "concurrency":
            continue
        key = (row["scenario"], row["mode"])
        recorded_counts = {f: str(row[f]) for f in COUNT_FIELDS}
        if recorded_counts != csv_changes[key][2]:
            raise SystemExit(f"summary.json counts differ from table5 for {key}")
        new = corrected(row)
        print(f"summary.json {key}: " + ", ".join(f"{f} {row[f]} -> {new[f]}" for f in FIELDS))
        row.update(new)
        seen += 1
    if seen != len(csv_changes):
        raise SystemExit("summary.json and table5 have different concurrency rows")
    if write:
        sort_keys = json.dumps(json.loads(raw), indent=2, sort_keys=True) == raw.rstrip("\n")
        text = json.dumps(document, indent=2, sort_keys=sort_keys, ensure_ascii=raw.isascii())
        JSON_PATH.write_text(text + ("\n" if raw.endswith("\n") else ""), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--write", action="store_true", help="rewrite the files (default: dry run)")
    args = parser.parse_args()
    changes = amend_csv(args.write)
    for key, (old, new, counts) in changes.items():
        print(f"table5 {key} counts={counts}: " + ", ".join(f"{f} {old[f]} -> {new[f]}" for f in FIELDS))
    amend_json(args.write, changes)
    print("written" if args.write else "dry run: nothing written (use --write)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
