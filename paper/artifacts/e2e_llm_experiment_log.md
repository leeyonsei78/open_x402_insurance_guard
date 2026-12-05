# E2E local Ollama experiment log

이 파일은 `qwen2.5:14b` E2E 실험의 실행·중단·복구 이력을 기록한다.
모든 요청은 합성 데이터와 루프백 Ollama만 사용했다.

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
