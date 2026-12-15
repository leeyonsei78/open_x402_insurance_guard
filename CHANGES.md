# CHANGES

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
