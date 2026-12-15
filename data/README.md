# 재현 데이터 (data/)

논문(`paper/draft_en.md`, `paper/summary_ko.md`)의 수치를 원시 출력에서 다시
계산할 수 있도록, 원래 `.gitignore`로 제외되던 원시 출력을 복사해 둔
폴더입니다. 파일은 원본과 바이트 단위로 같으며(줄바꿈 변환 없음,
`data/.gitattributes`), 해시는 `SHA256SUMS`에 있습니다.

```bash
cd data && sha256sum -c SHA256SUMS
```

모든 데이터는 합성 데이터입니다. 실제 개인정보나 실자금은 없습니다. 에이전트
서명 키는 실험 seed에서 결정론적으로 만든 합성 키이고, Anvil 송신 주소는
Foundry 기본 계정 #0입니다.

## 파일 목록과 출처

| 경로 | 원본 경로 | 실험 | 줄 수 | 기록된 commit |
|---|---|---|---:|---|
| `main_m3/20261205T010448Z-M3-s42-43-44-45-46-eab71874/events.jsonl` | `results/raw/<같은 이름>/` | 주 벤치마크(M3) 요청별 이벤트 | 15,000 | `eab71874` (`git_dirty_before_run: false`) |
| `main_m3/…/config.json` | 〃 | 실행 설정(arm, seed, N, 버전) | 44 | 〃 |
| `main_m3/…/metrics.json` | 〃 | 실행 중 계산된 지표 | 45,009 | 〃 |
| `main_m3/…/summary.json` | 〃 | 실행 요약 | 419 | 〃 |
| `e2e_llm/e2e_llm_checkpoint/completed_cases.jsonl` | `results/raw/e2e_llm_checkpoint/` | LLM 본 실행, qwen2.5:14b, seed 42 | 220 | `93e03323` |
| `e2e_llm/e2e_llm_checkpoint/failures.jsonl` | 〃 | 본 실행 중 Ollama 오류 2건(재개 후 완주) | 2 | 〃 |
| `e2e_llm/e2e_llm_checkpoint/checkpoint_config.json` | 〃 | 본 실행 설정 | 21 | 〃 |
| `e2e_llm/e2e_llm_clean_run_checkpoint/completed_cases.jsonl` | `results/raw/e2e_llm_clean_run_checkpoint/` | LLM clean run, qwen2.5:14b, seed 43 | 220 | `43c4c887` |
| `e2e_llm/e2e_llm_clean_run_checkpoint/checkpoint_config.json` | 〃 | clean run 설정 | 15 | 〃 |
| `e2e_llm/e2e_llm_stress_checkpoint/completed_cases.jsonl` | `results/raw/e2e_llm_stress_checkpoint/` | 스트레스, llama3.1:8b, seed 44 | 50 | `43c4c887` |
| `e2e_llm/e2e_llm_stress_checkpoint/checkpoint_config.json` | 〃 | 스트레스 설정 | 15 | 〃 |
| `broadcast/anvil_31337/run-latest.json` | `contracts/broadcast/AnvilSettlement.s.sol/31337/` | 로컬 Anvil 배포·정산 영수증 | 651 | `cc00859` |
| `broadcast/base_sepolia_84532/run-latest.json` | `contracts/broadcast/AnvilSettlement.s.sol/84532/` | Base Sepolia 배포·정산 영수증 | 740 | `60e6d5a` |

참고:
- `main_m3/…/summary.json`은 원본 출력 그대로라 boundary 동시성 차단율이 원래 값(0.875, 분모 오류)으로 남아 있습니다. 정정 값(1,400/1,400 = 1.0)은 `paper/artifacts/table5_boundary.csv`, `paper/artifacts/summary.json`과 `CHANGES.md`를 따릅니다.
- clean run과 스트레스 실행에는 `failures.jsonl`이 생성되지 않았습니다(실패 없음).
- Anvil 영수증의 commit은 `cc00859`이고 최종 M3 실행은 `eab71874`입니다.
  두 commit 사이에 `contracts/src`, `contracts/script` 변경은 없습니다
  (`git diff cc00859 eab71874 -- contracts/src contracts/script`가 비어 있음).
- LLM 본 실행(seed 42)의 공개 이벤트(`paper/artifacts/e2e_llm_events.jsonl`)는
  이 checkpoint의 추출 결과를 정책·정산 경로에 다시 통과시켜(replay) 만든
  것입니다. 모델 지연은 같지만, 게이트·왕복·E2E 지연은 replay 시점에 새로 잰
  값이라 이 checkpoint의 값과 다릅니다.

## 논문 수치와 재계산 방법

저장소 루트에서 실행합니다. 백분위수는 모두 nearest-rank 정의입니다.

| 논문 위치 | 수치 | 데이터 | 명령 |
|---|---|---|---|
| Table 2 (§5.2), 초록의 "A2 gate p95 30 µs", H4 | Arm·시나리오별 게이트/왕복 평균·표준편차·p50·p95 (18행) | `main_m3/…/events.jsonl` | `python scripts/verify/recompute_m3.py data/main_m3/20261205T010448Z-M3-s42-43-44-45-46-eab71874/events.jsonl paper/artifacts/table2_latency.csv` (불일치 시 종료 코드 1) |
| Table 1 (§5.1) | TP/FN/FP/TN | 같은 `events.jsonl` (`label`, `allow` 필드) | 같은 파일을 arm·label·allow로 집계 |
| §5.3 LLM 본 실행 지연 | 게이트·왕복·E2E p50/p95 (replay 값) | `paper/artifacts/e2e_llm_events.jsonl` | `python scripts/verify/recompute_e2e.py paper/artifacts/e2e_llm_events.jsonl` |
| §4.1a replay 전 원래 지연 | 게이트 A1 10/16, A2 22/40 µs 등 | `e2e_llm/e2e_llm_checkpoint/completed_cases.jsonl` | `python scripts/verify/recompute_e2e.py data/e2e_llm/e2e_llm_checkpoint/completed_cases.jsonl` |
| §5.4 clean run 지연 | 게이트·왕복·E2E p50/p95 | `e2e_llm/e2e_llm_clean_run_checkpoint/completed_cases.jsonl` | `python scripts/verify/recompute_e2e.py data/e2e_llm/e2e_llm_clean_run_checkpoint/completed_cases.jsonl` |
| §5.5 스트레스 | 금액 변조 44/50, 정상 10건 변조 금액 지급(0/10 정상 지급), 초과 지급 52,000,000 base unit | `e2e_llm/e2e_llm_stress_checkpoint/completed_cases.jsonl` | `python scripts/verify/recompute_stress_amounts.py data/e2e_llm/e2e_llm_stress_checkpoint/completed_cases.jsonl` |
| Table 4 (§5.6), 초록의 gas p50 | Anvil settle 5건 p50 107,194 / p95 141,382 | `broadcast/anvil_31337/run-latest.json` | `python scripts/verify/recompute_gas.py data/broadcast/anvil_31337/run-latest.json` |
| §4.2 테스트넷 | Base Sepolia min/p50/mean/max 107182/107194/114026.8/141382 | `broadcast/base_sepolia_84532/run-latest.json` | `python scripts/verify/recompute_gas.py data/broadcast/base_sepolia_84532/run-latest.json` |
| §5.7 동시성 | atomic 조건 무효 요청 차단율 1,400/1,400 | `paper/artifacts/table5_boundary.csv` (경계 실험은 별도 원시 로그 없음) | `python scripts/verify/recompute_boundary.py paper/artifacts/table5_boundary.csv` |

## 올리지 않은 실행

최종본 이전 M3 실행 4개는 올리지 않았습니다.

- `20261205T004458Z-M3-s42-43-44-45-46-48e49041`: 예비 실행, 미사용
- `20261205T004821Z-M3-s42-43-44-45-46-8e4a9584`: 예비 실행, 미사용
- `20261205T005806Z-M3-s42-43-44-45-46-cc00859a`: 예비 실행, 미사용
- `20261205T010203Z-M3-s42-43-44-45-46-f0ad35c1`: 예비 실행, 미사용
