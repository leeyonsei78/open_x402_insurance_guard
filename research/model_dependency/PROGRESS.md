# 진행 기록

| 작업 | 상태 | 증적 |
|---|---|---|
| 기존 저장소 및 변경 사항 검사 | 완료 | [`reports/repository_baseline_ko.md`](reports/repository_baseline_ko.md) |
| 기존 clean/stress/Mixed 독립 재계산 | 완료 | [`reports/legacy_revalidation_ko.md`](reports/legacy_revalidation_ko.md) |
| Phase 0 환경·모델·JSON 검증 | 7개 모델 실행 완료 | `results/phase01-d4ab29633001eea255c4b4f0/preflight_report_ko.md` |
| Phase 1 동일 10문서 | 최초 70/70 실행, 스키마 성공 70, 실패 0, 재시도 0, 완전일치·금액 일치 각 70 | [`benchmark_report_ko.md`](results/phase01-d4ab29633001eea255c4b4f0/benchmark_report_ko.md) |
| 실측 결과 및 재현 검증 | 원본 해시, 소스 commit, 70개 최초 요청/결과 및 그림 6종 검증 | [`reproducibility_manifest.json`](results/phase01-d4ab29633001eea255c4b4f0/reproducibility_manifest.json), `scripts/verify.py --require-complete` |
| 완료본 중복 방지 | 같은 PowerShell 명령 재실행 시 추가 추론 없이 완료 조건 탐지; 원본 JSONL SHA-256 동일; 러너 언로드 확인 | 원본 이벤트 SHA-256 `0576504ee8148fba9e63ae7541ee308c77b240a4ba93b470ff6f7ea4501a09e3` |
| 회귀 테스트 | Python 34 통과(기존 21, 신규 13); Foundry 오프라인 6 통과; 실패 0 | `tests/`, `contracts/test/` |
| 문헌고찰 스키마 준비 | 완료; DB 검색·선별 미실행 | `literature/` |
| Phase 2 이후 E1–E12 | 설계만 작성 | [`EXPERIMENT_PROTOCOL.md`](EXPERIMENT_PROTOCOL.md) |

첫 실행은 에이전트의 전체 명령 실행 제한 120초에 종료됐다. 실제 Phase 0 증적과 Phase 1 초기 체크포인트를 보존한 상태로 같은 `run_id`에 `-Resume`을 사용했다. 이 제한은 Ollama 개별 생성 요청의 600초 제한과 별개다. EXAONE 워밍업에서 응답이 기록되지 않은 시도 1회는 `interrupted_unknown`(원본 journal 순번 38)으로 남겼다.

측정 기간은 2026-12-13 08:05:03–08:30:40 UTC(중단·재개와 Phase 0 포함)이다. 요청별 워밍업·재시도와는 별도인 실제 실행 구간이다. Phase 1에서 완료 응답이 있는 워밍업은 모델당 1건, 합계 7건이었다.

## 대형 모델 운영 판단

- Gemma 26B는 10건 모두 완료했고 평균 6.26초, 시스템 RAM 관측 최대 26.72 GiB, 장치 VRAM 관측 최대 5,753 MiB였다. 500건은 약 0.88시간으로 동일 길이 파일럿 기준 실행 가능하다. 메모리 여유가 적어 높은 문맥이나 더 긴 문서에서는 먼저 별도 부하 검증이 필요하다.
- Qwen 32B도 10건 모두 완료했으나 평균 62.28초, 시스템 RAM 관측 최대 27.12 GiB, 500건 약 8.67시간(1,000건 약 17.32시간)이었다. 단일 PC에서 시간 예산이 큰 순차 실행이다. 제외하면 특히 Qwen 계열 내 비교가 사라지므로 시간 예산과 포함 기준을 사전등록한다.
- 7개 모델 순차 추정은 700회 3.373시간, 1,400회 6.687시간, 3,500회 16.630시간, 7,000회 33.202시간이다. Phase 0과 실행기 오버헤드는 제외한 파일럿 기반 투영이다.
- 벤치마크의 `processor` 열과 `runtime_estimation.md`의 배치 표기는 Ollama API 값이다. [러너 교차검증](reports/runner_placement_audit_ko.md)에서 두 Gemma를 포함한 7개 주 모델 모두 CPU+GPU 분할로 확인했다. Windows WDDM에서는 프로세스별 VRAM이 `N/A`였고, 프로세스별 GPU 연산률도 미측정이다.
