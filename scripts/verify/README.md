# 재현성 검증 스크립트 (scripts/verify/)

JISA 원고(`paper/jisa/manuscript_en.md`)의 수치를 저장소에 커밋된 원시 출력에서
다시 계산하는 스크립트 목록입니다. 모두 저장소 루트에서 실행하고, 읽기만 하며
아무것도 쓰지 않습니다. 백분위수는 nearest-rank 정의입니다. "자동 대조"가
"예"인 스크립트는 원고 값과 다르면 종료 코드 1로 끝납니다.

먼저 원시 데이터 해시를 확인합니다.

```bash
cd data && sha256sum -c SHA256SUMS   # 13개 OK
```

| 원고 위치 | 스크립트와 명령 | 입력 | 자동 대조 |
|---|---|---|---|
| Table 4, §7.1 reason code·Wilson 구간 | `python scripts/verify/recompute_table4_confusion.py` | `data/main_m3/…/events.jsonl` | 예 |
| Table 5 | `python scripts/verify/recompute_table5_mixed.py` | `paper/artifacts/mixed_independent_events.jsonl` (E2는 `data/` 사본 없음) | 예 |
| Table 6, 초록의 30 µs | `python scripts/verify/recompute_m3.py data/main_m3/20261205T010448Z-M3-s42-43-44-45-46-eab71874/events.jsonl paper/artifacts/table2_latency.csv` | 같은 `events.jsonl` | 예 |
| Table 7 (정확 추출, 금액 변경, A1·A2 차단, 문서 금액 지급), §7.3 Wilson | `python scripts/verify/recompute_table7_e3.py` | `data/e2e_llm/*/completed_cases.jsonl` 3개 | 예 |
| §7.3 스트레스 금액(문서 금액 합 38,000,000, 초과 지급 52,000,000) | `python scripts/verify/recompute_stress_amounts.py data/e2e_llm/e2e_llm_stress_checkpoint/completed_cases.jsonl` | 스트레스 checkpoint | 아니오(출력 확인) |
| §7.3 E3 지연(원 실행 replay 값, 클린 실행) | `python scripts/verify/recompute_e2e.py paper/artifacts/e2e_llm_events.jsonl data/e2e_llm/e2e_llm_clean_run_checkpoint/completed_cases.jsonl` | 공개 이벤트, checkpoint | 아니오(출력 확인) |
| Table 8 | `python scripts/verify/recompute_boundary.py paper/artifacts/table5_boundary.csv` | 경계 실험 집계 CSV(요청별 원시 로그 없음) | 아니오(출력 확인) |
| Table 9 | `python scripts/verify/recompute_table9_stale.py` | 같은 CSV, 그리고 고정 픽스처 설계에서의 산술 계산 | 예 |
| §7.5, Table 10 | `python scripts/verify/recompute_gas.py data/broadcast/anvil_31337/run-latest.json data/broadcast/base_sepolia_84532/run-latest.json` | Foundry broadcast 영수증 | 아니오(출력 확인) |
| §7.6, Table 11 (E6) | `python scripts/verify/recompute_s5.py research/s5_binding/runs/S5-R-20261216-cloud-1b755cc` | `research/s5_binding/` 실행 결과와 `data/` checkpoint | 예 |

`recompute_table7_e3.py`와 `recompute_s5.py`는 `simulator`를 import하고
`eth-account`가 필요합니다. `tests/test_verify_table_scripts.py`가 Table 4·5·7·9
스크립트를 커밋된 데이터에서 실행해 통과하는지, 값 하나를 바꾸면 실패하는지
확인합니다.

## 스크립트로 다시 만들 수 없는 것

- LLM 추출 결과 자체: 저장된 checkpoint만 있으며, 다시 만들려면 원 실험 PC에서
  Ollama로 새로 실행해야 합니다.
- E3의 A0 판정: 저장되지 않았고 원고에도 보고하지 않습니다.
- Base Sepolia 거래: 저장소의 영수증 파일만 대조하며, 체인 기록 조회는 하지 않습니다.
- 경계 실험(Table 8·9): 요청별 원시 로그 없이 집계 CSV만 있습니다.
- E1–E5 지연: 기록된 값을 다시 계산할 뿐, 같은 PC에서 다시 재지 않습니다.
