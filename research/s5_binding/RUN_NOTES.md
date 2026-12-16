# S5 document-binding replay — run notes

Design: `paper/jisa/s5_experiment_plan.md`. Pre-registered expected values: `paper/jisa/s5_expected.json` (committed in `1b755cc`, before any replay).

## S5-R-20261216-cloud-1b755cc

- **Approval:** Paul approved the replay on 2026-12-16 ("재생 돌려").
- **Command:** `python -m simulator.s5_replay --run-id S5-R-20261216-cloud-1b755cc`
- **Code commit:** `1b755cc` (clean tree; recorded in `run.json`).
- **Environment:** cloud work container (Linux x86_64, 4 vCPU Intel Xeon @ 2.30GHz, Python 3.13.18). **This is not the paper measurement PC** (i5-12400F, Windows 11). No latency was measured, so the machine does not affect any reported value; all results are deterministic decisions.
- **LLM calls:** 0. Network: none. Chain settlement: none.
- **Runner status:** COMPLETED, 0 mismatches against `s5_expected.json`. `data/SHA256SUMS` 13/13 OK before and after.
- **Files:** `runs/S5-R-20261216-cloud-1b755cc/` (`run.json`, `events.jsonl`, `result.json`, `SHA256SUMS`). These files were not changed after the run.

### Independent recompute

1. First run of `python scripts/verify/recompute_s5.py research/s5_binding/runs/S5-R-20261216-cloud-1b755cc` at `1b755cc`: exit 1, 4 problems, all `expected-vs-recomputed/<source>/regression_mismatches: missing (expected 0)` for stress, original, clean and m3. The script compared stored A0–A2 decisions case by case (no difference found) but did not output the count that `s5_expected.json` lists.
2. After seeing that result, the script was fixed in `7c3e949` to output `regression_mismatches` per source (count of cases whose stored decision differs from the run). No other logic changed. The runner, its outputs and `s5_expected.json` were not changed.
3. Rerun of the same command at `7c3e949`: exit 0, `0 problem(s)`. All computed values are the same as in the first recompute; only the missing field was added.
