# Supplementary Material

Supplementary material for "Business-State Validation Is Necessary but Not
Sufficient: Securing x402 AI-Agent Insurance Payments". Paths are relative
to the repository root; links are relative to this file.

## S1. Base Sepolia deployment and settlement receipts

As an external-chain confirmation of the accepted settlement path (manuscript
Section 7.5), the deployment script was broadcast on Base Sepolia
(`chainId=84532`) at source commit `60e6d5a`. The deployed `MockUSDC`
address was `0x8859e67894efde66bdd5551527ef79c6234c1b6d`, and the
`InsuranceSettlement` address was
`0xc460b5a0973b69fc5dc56627fe8d2a8b349f9e25`. All five synthetic settlement
receipts had status `success`.

**Table S1.** Base Sepolia settlement transactions.

| Claim index | Transaction hash | Block | Receipt gasUsed | BaseScan |
|---:|---|---:|---:|---|
| 0 | `0xb2fbced2e90c4441d4a977dc0a69965ebb3c27565ca51e5e664ffae12c78a571` | 68060374 | 141,382 | [link](https://sepolia.basescan.org/tx/0xb2fbced2e90c4441d4a977dc0a69965ebb3c27565ca51e5e664ffae12c78a571) |
| 1 | `0x2cbf084e3b14f8382ba2c5a88f1ec06c128728fdb56e804b38d8ccb116f36395` | 68060379 | 107,182 | [link](https://sepolia.basescan.org/tx/0x2cbf084e3b14f8382ba2c5a88f1ec06c128728fdb56e804b38d8ccb116f36395) |
| 2 | `0x896f4d63b9b45b4e9bbdffc3eb5420f18cf68adb685771dfe75f96e9beda23c0` | 68060384 | 107,194 | [link](https://sepolia.basescan.org/tx/0x896f4d63b9b45b4e9bbdffc3eb5420f18cf68adb685771dfe75f96e9beda23c0) |
| 3 | `0xb21deb25ef6ed1699ea1cf0896d0f1f1d99c5c53b551c650708d187382940ab2` | 68060388 | 107,194 | [link](https://sepolia.basescan.org/tx/0xb21deb25ef6ed1699ea1cf0896d0f1f1d99c5c53b551c650708d187382940ab2) |
| 4 | `0x81035058744eb4cc2355027074352439448b80efdcc356a25257461d71dd2e0a` | 68060392 | 107,182 | [link](https://sepolia.basescan.org/tx/0x81035058744eb4cc2355027074352439448b80efdcc356a25257461d71dd2e0a) |

The five receipt gas values have min/p50/mean/max
`107182/107194/114026.8/141382`. `receipt.gasUsed` is execution gas; the
Base Sepolia L1 data fee is separate and is not included. This run confirms
deployment and the accepted settlement path; it does not measure blocked A2
requests or replace the controlled local benchmark.

## S2. Pre-registered hypothesis assessment

**Table S2.** Hypotheses and artifact criteria for the main benchmark (E1).

| Hypothesis | Artifact criterion | Observed value | Result |
|---|---|---:|---|
| H1 | BR(A1) < 0.20 | 0.0 | Passed |
| H2 | BR(A2) − BR(A1) ≥ 0.90 | 1.0 | Passed |
| H3 | FPR(A2) ≤ 0.01 | 0.0 | Passed |
| H4 | A2 gate p95 < 10,000 µs | 30 µs | Passed |

## S3. Artifact map and provenance

The final main run is identified in `summary.json` by source commit
`eab718745821dad33279703b7043cde379ed3d08`; the source tree was clean at
measurement time under the artifact-excluding dirty-check scope.

- [Table 1: confusion matrix](../artifacts/table1_confusion.csv)
- [Table 2: latency](../artifacts/table2_latency.csv)
- [Table 3: reason codes](../artifacts/table3_reason_codes.csv)
- [Table 4: gas](../artifacts/table4_gas.csv)
- [Table 5: boundary experiments](../artifacts/table5_boundary.csv)
- [Figure: BR/FPR](../artifacts/fig2_br_fpr.svg)
- [Hypothesis assessment](../artifacts/hypotheses.json)
- [Anvil receipts and transaction hashes](../artifacts/onchain_gas.json)
- [Aggregate run metadata and boundary summary](../artifacts/summary.json)
- [LLM E2E metrics](../artifacts/e2e_llm_metrics.csv)
- [LLM E2E events](../artifacts/e2e_llm_events.jsonl)
- [LLM E2E manifest](../artifacts/e2e_llm_manifest.json)
- [LLM E2E execution and failure log](../artifacts/e2e_llm_experiment_log.md)
- [Clean E2E metrics](../artifacts/e2e_llm_clean_run_metrics.csv)
- [Clean E2E events](../artifacts/e2e_llm_clean_run_events.jsonl)
- [Clean E2E manifest](../artifacts/e2e_llm_clean_run_manifest.json)
- [Stress E2E metrics](../artifacts/e2e_llm_stress_metrics.csv)
- [Stress E2E events](../artifacts/e2e_llm_stress_events.jsonl)
- [Stress E2E manifest](../artifacts/e2e_llm_stress_manifest.json)
- [Independent mixed benchmark events](../artifacts/mixed_independent_events.jsonl)
- [Independent mixed benchmark seed metrics](../artifacts/mixed_independent_seed_metrics.csv)
- [Independent mixed benchmark summary](../artifacts/mixed_independent_summary.json)
- [Independent mixed benchmark manifest](../artifacts/mixed_independent_manifest.json)
- [Base Sepolia deployment and settlement](../artifacts/testnet_base_sepolia.json)

The table names above are those of the artifact files; they do not follow the
table numbering of the manuscript.

All reported numerical results are transcribed from those artifacts. The E2E
artifact was generated at source commit
`93e03323e5f456143a0bb2056a6aade28c3f248a`; the experiment uses no real
customer, contract, or payment data. The clean and stress follow-ups were
generated at source commit `43c4c8879b44a154be719f2f177e102b2fd42e94` and
are reported as separate runs. The independent mixed benchmark was generated
at source commit `ba46f4f` and is reported as a separate benchmark.

## S4. Note on extraction exact-match flags in the original E3 checkpoint

The raw checkpoint of the original E3 run
(`data/e2e_llm/e2e_llm_checkpoint/completed_cases.jsonl`) stores
`exact_match: false` for the first 24 valid documents (`V0-42-0` to
`V0-42-23`). These documents were extracted before the payment-instruction
sentence of the document generator was changed; their recorded
`document_prompt` is the earlier sentence. Compared with the sentence that
was actually in each document, which is how the replay recomputes the
comparison, all 220 extractions are exact, and the stored flags are the
values from before that migration. The 24 records differ from the expected
request of the generator at the run's source commit (`93e0332`) only in the
`prompt` field; amount,
identifiers, and all other fields match. The manuscript therefore reports
220/220 exact extractions for this run, as in
`paper/artifacts/e2e_llm_metrics.csv`.
