# 후속 분석 인수인계

## 읽을 순서

1. [`RESEARCH_PLAN.md`](RESEARCH_PLAN.md), [`EXPERIMENT_PROTOCOL.md`](EXPERIMENT_PROTOCOL.md)에서 연구 질문과 단계 경계를 확인한다.
2. [`reports/repository_baseline_ko.md`](reports/repository_baseline_ko.md)와 [`reports/legacy_revalidation_ko.md`](reports/legacy_revalidation_ko.md)로 기존 기준선과 재검증을 확인한다. `legacy_revalidation.json`에 금액의 행별 대조 근거가 있다. 기존 두 모델의 크기·성능을 정적으로 비교하는 데 사용하지 않는다.
3. [`PROGRESS.md`](PROGRESS.md)에서 실제 실행 상태를 확인한다. 새 실험 증적은 `results/phase01-d4ab29633001eea255c4b4f0/`에 있다. `reproducibility_manifest.json`의 소스 커밋과 파일 해시, `benchmark_events.jsonl`의 phase와 attempt index를 먼저 읽는다.
4. `benchmark_results.csv`는 문서×모델 최초 응답 및 최종 응답, `benchmark_summary.json`은 분모·통계·시간 추정, `figures/`는 동일 로그에서 생성한 기술통계 그림이다. `verify.py --require-complete`로 정합성을 확인한다.
5. `/api/ps`의 배치는 [`reports/runner_placement_audit_ko.md`](reports/runner_placement_audit_ko.md)에 기록된 주 모델 오프로딩과 대조한다. 샘플러의 시스템 GPU 사용률 및 VRAM은 장치 전체 값이다.

## Phase 2 착수 검토

- 파일럿은 추출용이다. 원문 요청액을 약관상 지급 정답이나 실제 지급 성공으로 대체하지 않는다. 본실험에서는 각 이벤트 타입(추출/가드레일/서명/모의 정산)을 구분하고 방향성 분모를 사전등록한다.
- 두 대형 모델의 실측 운영 시간, 디스크·RAM·VRAM 여유, CPU/GPU 오프로딩을 검토한다. 모델·패밀리·언어·문서 복잡도 비교를 위해 장치/메모리 메타데이터 및 통제 조건을 확정한다.
- A3 정답 독립성, 급부 스케줄·공제·정규 수취인 자료와 새 합성 평가셋, 누적 한도에서 보류와 부분지급 중 어떤 약관을 구현할지 확정한다. 본실험 전에 추정량, 실패 처리와 사전등록한 주요 가설/다중 비교를 고정한다.
- 문헌 검색은 아직 수행하지 않았다. DB별 검색·배제·PRISMA 계수는 실제 수행 기록에서 산출한다. 기관 윤리 판단과 투고 조건을 따로 확인한다.

Phase 2 및 GitHub 원격 반영은 추가 지시를 기다린다.
