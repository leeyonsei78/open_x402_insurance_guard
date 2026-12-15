# Recomputing the archived x402 insurance results

From the repository root run **python -I reproducibility/verify.py** (Python 3.10+, standard library, offline). On Windows use **py -3 -I reproducibility/verify.py**. No model, wallet, RPC, or private directory is required. Use the complete repository at the pinned review commit, including the unchanged research and paper folders.

**Scope.** This review branch reconciles the draft at 553d43156343908859114915f252490ff79828bd. The manuscript and historical tables are preserved as submitted to the audit. For recomputation use [results.json](results.json) and the definitions here. The Git commit identifies the version. A PASS checks file integrity and recalculated metrics. It does not certify source authenticity, fresh inference, live chain state, or that every manuscript sentence has been corrected.

## Evidence and decisions

|Input|Unit and outcome|Limit|
|---|---|---|
|data/m3.csv.gz, run eab71874, seeds 42–46|5,000 case keys × 3 arms. Invalid denials A0 0/4,000, A1 0/4,000, A2 4,000/4,000. Each arm rejected 0/1,000 valid cases.|The same controls recur in S1–S4 rows. These fixtures test implementation, not population effectiveness.|
|paper/artifacts/mixed_independent_events.jsonl|27,000 rows. A1 blocked 3,000/8,000 and A2 8,000/8,000. A1 blocked the 3,000 static violations only.|Report by arm. No case pairing inferred from row order.|
|data/checkpoint.csv.gz and three paper/artifacts/e2e_llm*events.jsonl files|Count each document once for extraction. Compare decisions by case and arm. Seed 42 checkpoint and replay have 196 and 220 match flags out of 220. A1 HTTP codes changed on 90 events, while decisions and request digests agree.|See e2e_llm_experiment_log.md for reference migration and decision replay. Neither count establishes original accuracy. No raw legacy response reconstruction.|
|Seed 43 and 44|Seed 43 stored flags 220/220. Seed 44 flags 6/50. A2 denied 40/40 ineligible requests and allowed 10/10 eligible requests with altered amounts.|Eligibility checks did not ensure amount integrity. Different models and input conditions preclude causal comparison.|
|Seed 44 and research/model_dependency/reports/legacy_llama_stress_a2_valid_settlement.csv|Reconstruct fixture amounts from simulator/scenario.py, then compare with parsed amounts. Eligible allowed totals 38 and 90 MockUSDC. Difference +52 MockUSDC. One token is 1,000,000 base units.|The CSV describes replay. No proof of contemporaneous transfer, payable entitlement, or realized loss.|
|table5_boundary.csv and summary.json|Compare eight aggregate rows and totals. Each concurrency condition used 200 trials × 8 requests. Each stale condition used a single observation window.|Shared producer. Individual trials cannot be reconstructed here.|
|research/model_dependency/results/phase01-*/benchmark_*|Reparse benchmark responses against supplied fixture answers. 70/70 across seven models sharing ten documents. Exclude warm-up and preflight.|Pipeline pilot only.|

## Metric contract and errata

- Denial means allow=false. Divide invalid denials by invalid requests within the same run and arm. Divide valid denials by valid requests. An absent class has no rate. HTTP status is separate.
- Sort ascending. For percentile p in (0,1], use one-based rank ceil(p × n). Never average the middle pair for P50. Compute before display rounding. Durations retain their field units. Report seconds to three decimals. Seed 43 E2E P50 A1/A2 is 96.878/96.876 s. The earlier 132.325/132.324 s used a different convention. Both arms share inference.
- For five recorded transactions in each environment, report all five, P50 and mean. Both P50 values are **107,194 gas**. Means are 114,022.0 (Anvil) and 114,026.8 (Base Sepolia). The earlier Anvil script used floor ranks. Do not copy the legacy P50 fields from table4, manuscript or summaries. P95 equals the maximum for n=5.
- Keep old reports for provenance. Update the English and Korean texts, gas generator and derived tables together in a later revision. Do not replace a historical observation with a rerun.

## Provenance

The two gzipped CSVs are field projections from archived synthetic JSONL, not full traces. They omit addresses, nonces, raw text and transaction identifiers. Checkpoint rows retain the already published request digest, flags, decision metadata and parsed amount. The exporter checked request digests before projection. The reduced files cannot reconstruct the original request body. data/sources.json contains SHA-256 of the supplied source bytes under staging aliases. Original Windows filesystem and unprovided runs were not inspected.

Optional maintainer command: python reproducibility/project_inputs.py SOURCE_DIR NEW_DIR. Use the four source aliases from data/sources.json. Compare decompressed CSV bytes across gzip versions. hashes.json checks published gzip bytes and normalizes CRLF to LF only for text inputs. Preserve immutable input snapshots and change the evidence version if criteria or inputs change.
