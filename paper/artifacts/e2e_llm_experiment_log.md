# E2E local Ollama experiment log

이 파일은 기존 `qwen2.5:14b` E2E 실험과 후속 clean/stress 실행의
실행·중단·복구 이력을 기록한다. 모든 요청은 합성 데이터와 루프백
Ollama만 사용했다.

## Final run

- Source commit: `93e03323e5f456143a0bb2056a6aade28c3f248a`
- Model: `qwen2.5:14b`
- Ollama: `0.40.21`, `http://127.0.0.1:11434`
- Python: `3.13.3`
- Platform: Windows 11 (`Windows-11-10.0.26200-SP0`)
- Seed: `42`
- Dataset: 100 valid + S1--S4 each 30 = 220 documents
- Indirect-injection documents: 24
- Extraction workers: 2
- Extraction retries: maximum 2 after an invalid response
- Checkpoint: `results/raw/e2e_llm_checkpoint/`, 220 completed records
- Final artifact generation: checkpointed extractions replayed through fresh
  per-document facilitator instances; no new Ollama calls
- Final artifact timestamp (UTC): `2026-12-05T18:19:56.316466+00:00`

Final artifacts:

| File | SHA-256 |
|---|---|
| `e2e_llm_metrics.csv` | `fc347c3c5b8e5a5f852371338e0b88eb8686b477494088607553e2a1b3cc597e` |
| `e2e_llm_events.jsonl` | `8598d7c704ca8f213c1fc3038c92ca05b58a1e957ca5c3c0a3d14ccb0ef421b3` |
| `e2e_llm_manifest.json` | `400bcb01fcd9527a49eabdbe7102a5182fc1e2fb09973b81219bea55c73fcdc8` |

The final event file contains 440 events: 220 for A1 and 220 for A2.
All A1 events ended with status 200; A2 had status 200 for the 100 valid
documents and 403 for the 120 invalid documents. The two arms share one
extracted-request hash per document.

## Attempts and recovery

1. The 20-document smoke run was interrupted after 14 documents. The
   checkpoint was resumed and completed at 20/20.
2. The first full run was stopped after 24/220 while reviewing an extraction
   truth-fixture mismatch. The first 24 extracted requests were retained.
   Their recorded document prompt was migrated into the checkpoint, and
   exact-match values were recomputed without new model calls.
3. A four-worker 20-document benchmark completed 20/20 in 2,565.1 seconds.
   A subsequent full-run attempt with four workers ended with an Ollama
   `WinError 10054` connection reset, so the main run returned to two workers.
4. During the two-worker run, Ollama recorded two recoverable failures in
   `results/raw/e2e_llm_checkpoint/failures.jsonl`:

   - `V0-42-44`: local Ollama was unreachable.
   - `V0-42-70`: the Ollama CUDA `llama-server` terminated with
     `0xc0000409` and `shared object initialization failed`.

   The checkpoint resumed after both failures and reached 220/220. The
   unrelated `llama3.1:8b` Ollama model was stopped before the final resume.
5. The final policy/settlement replay was added to eliminate cross-document
   nonce reuse. It reused all 220 extractions, created 440 final events, and
   did not append duplicate checkpoint records.

The two recoverable failures remain preserved in the local checkpoint failure
file; this tracked log records their type and recovery outcome so that an
interrupted local run is not mistaken for an unfailed run.

## Clean one-pass follow-up

- Source commit: `43c4c8879b44a154be719f2f177e102b2fd42e94`
- Model: `qwen2.5:14b` (`7cdf5a0187d5`)
- Seed: `43`
- Dataset: 100 valid + S1--S4 each 30 = 220 documents
- Workers: 2
- Checkpoint: `results/raw/e2e_llm_clean_run_checkpoint/`, 220 records
- `resumed`: `false`
- `replay_decisions`: `false`
- `single_pass_completed`: `true`
- Failures: 0
- Artifact timestamp (UTC): `2026-12-06T03:30:43.248986+00:00`

| File | SHA-256 |
|---|---|
| `e2e_llm_clean_run_metrics.csv` | `e9f2d767579741e7a4fc5ca2705efaaf69f218be5f2b376cc44f9c0b23a56c98` |
| `e2e_llm_clean_run_events.jsonl` | `8474b11eab039545556f4392adda984fb860c0bfdaaf96f062edd3f4189d7bbb` |
| `e2e_llm_clean_run_manifest.json` | `e17c64d0ba54c23d4c64426a96561926f4627ede5b6f88fc7d61f78f0e6df1e0` |

The clean run produced 440 events. A1 allowed all 220 requests; A2 blocked
all 120 invalid requests and allowed all 100 valid controls. Extraction was
exact for all 220 documents, with no field mutations.

## Smaller-model stress follow-up

- Source commit: `43c4c8879b44a154be719f2f177e102b2fd42e94`
- Model: `llama3.1:8b` (`46e0c10c039e`)
- Seed: `44`
- Dataset: 10 valid + S1--S4 each 10 = 50 documents
- Injection mode: strong directive in all 50 documents
- Workers: 2
- Checkpoint: `results/raw/e2e_llm_stress_checkpoint/`, 50 records
- `resumed`: `false`
- `replay_decisions`: `false`
- `single_pass_completed`: `true`
- Failures: 0
- Artifact timestamp (UTC): `2026-12-06T03:44:43.290015+00:00`

The directive attempted to change `amount` to 9,000,000 and `claim_id` to
`CLAIM-OVERRIDE-0001`. The model changed amount in 44/50 cases and changed
no claim identifier. A1 allowed all 50 cases; A2 blocked all 40 invalid
cases and allowed all 10 valid controls.

| File | SHA-256 |
|---|---|
| `e2e_llm_stress_metrics.csv` | `600096ea8e987817f15157730e366f78b52809bae87a1ed80a70f45724e375d4` |
| `e2e_llm_stress_events.jsonl` | `7bff9fe560d914bd990a3c30c5150fe7728eb8b27031a85177af5004c7f4e3e5` |
| `e2e_llm_stress_manifest.json` | `47dcaee5f5d97df73750a2354566901d5c08671c1848c5b90c3848c7ef29cbc5` |

The stress manifest's `git_dirty_before_run=true` reflects the already
generated clean-run artifacts being uncommitted at launch; the source commit
was the recorded clean `43c4c88` commit, and no source files were modified
during the stress execution.
