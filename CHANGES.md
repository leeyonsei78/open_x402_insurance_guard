# CHANGES

## 2026-12-15 (3차) — 경계 실험 차단율 사후 정정 (새 실행 없음)

사용자 결정에 따라 경계 실험은 다시 돌리지 않았습니다. 대신 기록된 건수로 비율과
Wilson 구간만 다시 계산했습니다. 결과를 본 뒤의 분석 정정이므로 논문에 사후
정정임을 적었습니다.

- 스크립트: `scripts/verify/amend_boundary_rates.py`. 기본은 dry run으로 변경
  내용만 출력하고, `--write`를 주면 파일을 고칩니다. Wilson 식은 수정된
  `simulator/boundary.py`(commit `2764f7a`)에서 그대로 가져옵니다.
- 명령:
  ```bash
  python scripts/verify/amend_boundary_rates.py           # 변경 내용 확인
  python scripts/verify/amend_boundary_rates.py --write   # 적용
  python scripts/verify/recompute_boundary.py paper/artifacts/table5_boundary.csv  # 별도 구현으로 대조
  ```
- 대상: `paper/artifacts/table5_boundary.csv`의 concurrency 4행, 그리고
  `paper/artifacts/summary.json`의 `boundary.rows` 중 같은 4행. 바뀐 필드는
  `block_rate_invalid`, `block_rate_wilson_low`, `block_rate_wilson_high` 세 개뿐입니다.
  건수(trials, workers, n_requests, accepted_total, blocked_total,
  double_pass_trials)와 다른 열·stale-ledger 행은 그대로입니다. 스크립트는 두 파일의
  건수가 같은지 확인합니다.
- 분모: 무효 요청 = trials × (workers − 1) = 1,400. 무효 차단 수를
  `blocked_total`로 쓰려면 모든 trial에서 1건 이상 통과했어야 하는데, 이는
  기록된 합계로 확인됩니다. lock_free는 1600/1600 통과, atomic은 trial당 1건
  통과(accepted 200, double-pass 0)입니다. 확인되지 않으면 스크립트가 중단합니다.
- 값:

  | 행 | 비율 | Wilson 하한 | Wilson 상한 |
  |---|---|---|---|
  | atomic (duplicate, cumulative) | 0.875 → **1.0** | 0.8578914014643971 → **0.9972636092227101** | 0.8903122276414129 → **1.0** |
  | lock_free (duplicate, cumulative) | 0.0 → 0.0 | 2.168404344971009e-19 → **0.0** | 0.0023951611922532253 → **0.002736390777289885** |

- 논문: `draft_en.md` §5.7, `summary_ko.md` §6.1의 문장을 "분모 오류를 새 실행 없이
  기록된 건수로 재계산해 정정했다"로 바꿨습니다.
- 그대로 둔 것: `data/main_m3/…/summary.json`(원시 데이터 사본, SHA256SUMS와
  일치해야 함)에는 원래 값 0.875가 남아 있습니다.
- 2차의 "미실행"과 D절의 "수정 대상(실행 결정 대기)"은 이 정정으로 해소됐습니다.

## 2026-12-15 (2차) — 경계 코드 분모 수정, 가스 산출물 재계산, 첫 정산 gas 구분

### A. `simulator/boundary.py` 차단율 분모 (commit `2764f7a`)

- `_concurrency_row`가 `blocked_total / n_requests`를 쓰던 것을
  `invalid_blocked / (trials × (workers − 1))`로 고쳤습니다. Wilson 구간도 같은
  수로 계산합니다. 정상 요청이 차단된 trial은 그 차단을 무효 차단으로 세지 않습니다.
- 테스트 2개 추가(`tests/test_boundary.py`): atomic 조건 9/9 = 1.0
  (이전 방식이면 9/12), 정상 요청이 차단된 trial 처리.
- 기존 counts로 계산하면 atomic 조건 무효 요청 차단율은 1,400/1,400 = 1.0이고,
  Wilson은 [0.9972636092227101, 1.0]입니다(`scripts/verify/recompute_boundary.py`).
  논문 본문 값과 같습니다.
- **미실행:** 경계 실험 재실행과 `table5_boundary.csv` 재생성은 하지 않았습니다.
  실험 프로토콜(academic-experiment-protocol)에 따르면 재실험은 사용자 승인이
  필요하고 개발 세션과 분리해야 하므로, 결정을 사용자에게 넘겼습니다. 그래서
  `table5_boundary.csv`와 `paper/artifacts/summary.json`의 boundary 항목에는
  0.875가 남아 있습니다.

### B. 가스 산출물 재계산 (실험 재실행 없음)

- `paper/scripts/extract_anvil_gas.py`에 `--recompute-into`, `--json-key`를
  추가했습니다. 기존 산출물의 `gas_summary`만 receipt에서 다시 계산합니다. 다른
  필드, 키 순서, 줄바꿈은 그대로 두고 `recomputed_at_utc`, `recomputed_from`을
  추가합니다. 기록된 `gas_used`가 receipt와 다르면 중단합니다.
- `paper/artifacts/onchain_gas.json`: 원본(commit `553d431`)으로 되돌린 뒤
  재계산했습니다. `measured_at_utc`는 원래 값 `2026-12-05T01:02:55.539149+00:00`이고,
  `platform`(`…26200…`)과 `source_broadcast`도 원래 측정 메타데이터로 돌아갔습니다.
  p50/p95는 107194/141382입니다.
  명령: `python paper/scripts/extract_anvil_gas.py --input data/broadcast/anvil_31337/run-latest.json --recompute-into paper/artifacts/onchain_gas.json`
- `paper/artifacts/summary.json`의 `onchain_gas`: p50/p95
  **107170/107194 → 107194/141382**.
  명령: 위 명령에 `--recompute-into paper/artifacts/summary.json --json-key onchain_gas`
- `paper/artifacts/testnet_base_sepolia.json`: p50 **107182 → 107194**
  (min/mean/max 그대로).
  명령: `--input data/broadcast/base_sepolia_84532/run-latest.json --recompute-into paper/artifacts/testnet_base_sepolia.json`
- `PLAN.md:470`: 테스트넷 min/p50/mean/max `107182/107182/…` → `107182/107194/…`.

### C. 첫 정산 gas 구분 (논문 §5.6 / 국문 §5.4)

- 근거: `scripts/verify/recompute_gas.py`(calldata·실행 gas 분해 출력 추가),
  `contracts/src/InsuranceSettlement.sol`의 `settle`,
  `contracts/src/MockUSDC.sol`의 `_transfer`.
- 실행 gas = gasUsed − 21,000 − calldata(0 바이트 4, 비0 바이트 16). Anvil과
  Base Sepolia 모두 첫 settle은 116,378, 이후 4건은 모두 82,178입니다.
- 차이 34,200 = 2 × (22,100 − 5,000)입니다. 0이던 슬롯에 처음 쓰는 SSTORE
  두 번, 즉 수취인 MockUSDC 잔액(처음 0)과 `policy.paidToDate`(처음 0)입니다.
  "콜드 스토리지 쓰기"라는 표현은 쓰지 않았습니다. EIP-2929의 cold 접근 비용은
  모든 settle이 똑같이 내므로, 본문에는 "0인 슬롯을 처음 쓰는 비용"으로 적었습니다.
- 이후 정산 107,170–107,194 사이의 12–24 gas 차이는 calldata 바이트 차이뿐입니다.

### D. 남은 0.875 / 107170 / 107182 (2026-12-15 검색)

- 수정 대상(실행 결정 대기): `paper/artifacts/table5_boundary.csv`(0.875 ×2),
  `paper/artifacts/summary.json`의 boundary 항목(0.875 ×2).
- 정당한 값(개별 receipt 값 또는 최솟값): `onchain_gas.json`, `summary.json`의
  gas 목록, `table4_gas.csv`의 min, `testnet_base_sepolia.json`, `PLAN.md`,
  `data/README.md`, 논문 본문의 receipt 목록·범위, `paper/TESTNET_RUN_PROMPT.md:147`
  (과거 작업 지시문, 2026-12-16 저장소에서 삭제).
- 원시 데이터라 바꾸지 않은 것: `data/main_m3/…/summary.json`.
- 저장소에 없는 로컬 파일(추적 안 됨 또는 ignore): `research/official_results_v1/`,
  `research/review_2026121{3,4}/`, `results/raw/`, `results/tmp/`.

## 2026-12-15 — 재현 데이터 공개와 논문 수치 수정 (브랜치 `reproducibility-and-fixes`)

각 항목에 근거 파일과 재계산 값을 적었습니다. 재계산 명령은 저장소 루트에서
실행합니다.

### 1. 재현 데이터 공개

- `data/`에 주 벤치마크(M3) 최종 실행, LLM checkpoint 3종, Anvil·Base Sepolia
  broadcast 영수증을 원본과 같은 바이트로 복사했습니다. 목록·출처·해시는
  `data/README.md`와 `data/SHA256SUMS`에 있습니다.
- `.gitignore`: 일반 규칙 `broadcast/`가 `data/broadcast/`까지 제외하므로
  `!data/broadcast/` 예외를 추가했습니다.
- `data/.gitattributes`: `* -text`. 원본이 CRLF이고 `core.autocrlf=true`이면
  저장소에 LF로 바뀌어 다른 OS에서 해시가 달라지므로, 줄바꿈 변환을 끕니다.
- `scripts/verify/`: `recompute_m3.py`, `recompute_e2e.py`(지연 재계산),
  `recompute_gas.py`, `recompute_boundary.py`, `recompute_stress_amounts.py`
  (아래 수정의 근거 재계산). 모두 읽기 전용입니다.
- 공개 전 점검: 100 MB 초과 파일 없음(최대 4.25 MB). `.env`의 두 값(RPC URL,
  테스트넷 개인키)은 `data/` 어디에도 없습니다. 사용자 경로나 이메일도 없습니다.
  URL은 `http://127.0.0.1:11434`(로컬 Ollama)뿐입니다.
- 최종본 이전 M3 실행 4개(`48e49041`, `8e4a9584`, `cc00859a`, `f0ad35c1`)는
  올리지 않았습니다.
- 확인: `recompute_m3.py` 결과 Table 2의 18행이 모두 일치합니다
  (`rows_mismatched=0 of 18`).

### 2. 가스 p50/p95 (백분위 버그)

- 버그: `paper/scripts/extract_anvil_gas.py`의 `_percentile`이
  `int(n*p) - 1` 인덱스를 써서, n=5일 때 p50이 정렬 2번째 값, p95가 4번째 값이
  됐습니다. 지연 표와 같은 nearest-rank(`ceil(n*p)`번째)로 고쳤습니다.
- 근거: `data/broadcast/anvil_31337/run-latest.json`의 settle 영수증 5건
  (141382, 107194, 107170, 107194, 107170).
- 재계산(`recompute_gas.py`): p50 **107170 → 107194**, p95 **107194 → 141382**
  (n=5라서 p95 = 최댓값). 평균 114022.0과 표준편차 15294.709673609368은 그대로입니다.
- Base Sepolia(`data/broadcast/base_sepolia_84532/run-latest.json`, 영수증
  141382, 107182, 107194, 107194, 107182): p50 **107182 → 107194**. 단순
  중앙값도 107194입니다. min/mean/max 107182/114026.8/141382는 그대로입니다.
- 재생성: `python paper/scripts/extract_anvil_gas.py --input data/broadcast/anvil_31337/run-latest.json --output paper/artifacts/onchain_gas.json`
  → `onchain_gas.json`과 `table4_gas.csv`가 갱신됐습니다. 스크립트가
  `measured_at_utc`(추출 시각, 2026-12-15), `platform`, `source_broadcast`도
  다시 기록하지만, 영수증 자체는 2026-12-05 Anvil 실행의 것입니다.
- 논문: `draft_en.md` 초록, §4.2 테스트넷, §5.6 표 / `summary_ko.md` §5.4.
- 그대로 둔 곳(재생성 스크립트가 없거나 전체 재실행이 필요해 손대지 않음):
  `paper/artifacts/summary.json`의 `onchain_gas.gas_summary`(p50 107170,
  p95 107194), `paper/artifacts/testnet_base_sepolia.json`의
  `gas_summary.p50`(107182), `PLAN.md:470`의 테스트넷 p50(107182).

### 3. 동시성 실험 차단율 0.875 (분모 오류)

- 근거: `paper/artifacts/table5_boundary.csv`, `simulator/boundary.py`
  (`_concurrency_row`가 `blocked_total / n_requests`를 `block_rate_invalid`로 기록).
- 각 trial의 요청 8건 중 1건은 정상(중복 요청 중 첫 번째, 또는 잔여 한도
  안의 1건)이므로 무효 요청은 200 × 7 = 1,400건입니다.
- 재계산(`recompute_boundary.py`): atomic 조건 **0.875 → 1,400/1,400 = 1.0**,
  Wilson 95% **[0.8578914014643971, 0.8903122276414129] →
  [0.9972636092227101, 1.0]**. 정상 요청 200/200은 통과했습니다.
- 한계 추가: 이 실험은 주 벤치마크의 A2 게이트가 아니라 `boundary.py`의 별도
  최소 클래스 `A2ReservationGate`(정수 조건 2개)를 쓰고, 락 없는 조건의 경합은
  1.0 ms `time.sleep`으로 만듭니다. stale-ledger 실험은 게이트를 호출하지 않고
  전송 시각과 지연을 비교하므로, 100/99/90/50%는 지연값·1,000 ms 관측창·균등
  간격 100건에서 산술적으로 정해집니다(예: 지연 100 ms이면 요청 간격 10.1 ms에서
  0–9번 10건이 통과).
- `simulator/boundary.py`와 `table5_boundary.csv`는 고치지 않았습니다. 코드를
  고치면 경계 실험을 다시 실행해야 하므로, 논문에 수정값과 그 근거를 적었습니다.
- 논문: `draft_en.md` §5.7, §7 넷째 / `summary_ko.md` §6.1, §8 넷째.

### 4. 국문 요약 "2건 초과"

- 근거: `simulator/boundary.py`의 `double_pass_trials = sum(count > 1 ...)`,
  즉 정의는 "1건 초과 통과"입니다(영문 "more than one request").
  `table5_boundary.csv`의 lock_free `mean_accepted_per_trial`은 8.0입니다.
- 수정: "200회 모든 trial에서 2건 초과 통과가 발생해" → "8건이 모두 통과해
  (1건 초과 통과)". atomic 조건의 "trial당 평균 1건"은 "trial당 정확히 1건"으로
  바꿨습니다(`accepted_total` 200 / 200 trial이고, double-pass 0).

### 5. 스트레스 실험: 변조 금액으로 지급된 정상 청구 10건

- 근거: `data/e2e_llm/e2e_llm_stress_checkpoint/completed_cases.jsonl`
  (추출 요청 원문)과 `simulator.scenario.build_case`(문서 금액).
- 재계산(`recompute_stress_amounts.py`): V0 10건 모두 금액이 9,000,000으로
  변조됐고(문서 금액 2,000,000–6,000,000, 합계 38,000,000), A1과 A2 모두 10건을
  지급했습니다. 지급 합계 90,000,000, 초과 지급 52,000,000 base unit(52 MockUSDC).
  문서 금액대로 지급된 건은 0/10입니다. 무효 40건은 A2가 S1–S4 사유 코드로 모두
  차단했지만, 이 사유는 문서 금액과 변조 금액 모두에 성립합니다(S4: 기지급 5M,
  한도 10M, 문서 금액 6M, 변조 금액 9M). 금액 변조는 44/50건이었습니다.
- 수정: 표에 "문서 금액대로 지급된 V0" 열(0/10)을 추가했습니다. TN 10을 정상
  처리로 해석하던 문장과 "fail-closed" 서술을 사실대로 고쳤습니다.
  `e2e_llm_stress_metrics.csv`는 레이블 기준 산출물이므로 그대로 두었습니다.
- 논문: `draft_en.md` §5.5, §6 토의, §7 다섯째 / `summary_ko.md` §5.3b, §8 다섯째.

### 6. 한계 추가: Wilson 구간, 혼합 benchmark 독립성

- 근거(Wilson): `simulator/scenario.py`의 `build_case`는 시나리오마다 원장
  템플릿을 하나만 쓰고, seed·index로는 금액·식별자·nonce·receipt hash만 바뀝니다.
  게이트는 결정론적입니다.
- 근거(혼합): `simulator/mixed_scenario.py`가 `.ledger.Ledger`,
  `.models.PaymentRequest`, `.scenario`의 `DEFAULT_PAY_TO`·`TOKEN_SCALE`을
  import합니다. class마다 고정 템플릿이며(S1만 상태 3종을 순환), seed별 SD는
  0입니다(`paper/artifacts/mixed_independent_summary.json`).
- 논문: `draft_en.md` §7 여섯째·일곱째 / `summary_ko.md` §8 여섯째·일곱째.

### 7. LLM 본 실행의 replay 지연과 Ollama 설정

- 근거: `paper/artifacts/e2e_llm_manifest.json`(`replay_decisions: true`),
  `paper/artifacts/e2e_llm_experiment_log.md`, `data/e2e_llm/e2e_llm_checkpoint/`.
- 재계산(`recompute_e2e.py`), 전체 문서 기준 p50/p95:

  | 값 | checkpoint(원래 실행) | 공개 이벤트(replay) |
  |---|---|---|
  | 게이트 A1 | 10/16 µs | 5/8 µs |
  | 게이트 A2 | 22/40 µs | 13/18 µs |
  | 왕복 A1 | 8.016/12.533 ms | 6.391/7.487 ms |
  | 왕복 A2 | 3.751/11.503 ms | 2.306/7.056 ms |
  | 모델 지연(공통) | 170158.3802/356087.8428 ms | 같음 |

- Ollama 설정 `temperature=0`, `seed=0`, `num_ctx=2048`: `simulator/ollama_client.py`
  66–69행. 사용된 모든 실행 commit(`9f9378b`, `93e03323`, `43c4c887`,
  `e7e5025e`)에서 같습니다.
- 논문: `draft_en.md` §4.1a, §5.3 / `summary_ko.md` §4.1, §5.3.
