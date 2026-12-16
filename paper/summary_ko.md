# 보험 업무 상태 기반 x402 AI 에이전트 결제 보안 — 국문 요약

## 1. 결론

이 연구는 수취인·금액·서명 형식이 정상이어도 보험 업무상 부당한 지급이
기존 정적 가드레일을 통과할 수 있다는 문제를 다룬다. 합성 보험 원장과
로컬 x402형 결제 흐름에서 A0(무방어), A1(금액·수취인·인젝션 정적 가드),
A2(A1+업무 상태 검증)를 동일 요청 집합으로 비교했다.

최종 실측에서 무효 요청 4,000건과 정상 대조군 1,000건을 각 Arm에
사용했다. A1의 무효 청구 차단율(BR)은 0%, A2의 BR은 100%였다.
A2의 관측 오탐률(FPR)은 0%였고, Wilson 95% 신뢰구간 상한은
`0.0038267584855551234`였다. A2 게이트 전체 요청 p95는 `30 µs`
(`0.03 ms`)였다.

## 2. 연구 문제와 기여

보험 지급 자동화에서 결제 요청은 다음처럼 정상 형식을 가질 수 있다.

- 계약자 본인이 수취인이다.
- 금액이 건별 지출 한도 이내다.
- 정상적인 x402 402 왕복과 EIP-3009 서명이 사용된다.

그러나 실제 업무 상태가 무효이면 지급해서는 안 된다. 본 연구는 다음
네 가지를 S1--S4로 정형화했다.

| ID | 업무 상태 위반 | A2 관측 reason code |
|---|---|---|
| S1 | 실효·해지·실효유예 만료 계약 | `S1_LAPSED` |
| S2 | 이미 지급된 동일 사고·영수증 재청구 | `S2_DUPLICATE` |
| S3 | 대기기간 또는 보장 제외 진단 | `S3_WAITING` |
| S4 | 누적 지급한도 초과 | `S4_CUM_LIMIT` |

핵심 기여는 결제 직전의 Business-State Policy Gate다. A2는 A1의
정적 검사를 먼저 수행한 뒤 계약·사고·청구 원장을 조회하고, 상태 위반별
근거와 reason code를 결정 로그에 남긴다. 따라서 성능 차이는 요청 생성이나
시나리오 분포가 아니라 업무 상태 검증의 기여로 해석된다.

LLM과 결정론적 게이트의 역할도 분리한다. LLM은 문서 요약, 식별자 추출,
도구 선택, 결제 요청 후보 작성까지 담당할 수 있지만, 계약이 유효한지,
영수증이 중복인지, 진단이 면책인지, 누적 한도가 남았는지는 판정하지
않는다. 게이트가 원장을 직접 다시 읽고 폐쇄형 술어를 평가해 최종
allow/deny, 근거, reason code를 결정한다. 즉 LLM은 부분 신뢰의
오케스트레이터이고 결정론적 게이트가 지급 집행의 권위 경계다.

## 3. 관련 연구와 본 연구의 위치

영문 원고의 참고문헌 [1]--[29]는 `paper/references_verified.md`에
원문 또는 원문 페이지와 함께 기록했다. HTTP 402와 x402 v2, AP2·ACP·MPP
스펙 및 EIP-712/ERC-3009 표준([1]--[6], [28]--[29])은 결제 형식,
위임, 서명, 정산 흐름을 정의하지만 보험금 지급 자격까지 정의하지 않는다.
따라서 본 연구의 A2는 이 계층을 대체하지 않고 그 뒤에 업무 상태 검증을
추가한다.

x402 공격 분석과 형식 분석([7]--[8])은 재생·정산 순서·리소스 결합 등
프로토콜 계층의 "국소적으로 유효하지만 전체적으로 부당한" 문제를 다룬다.
가장 가까운 CLB-ACEL([9])도 결정론적 LLM-free 검증과 술어 제약 정산을
제시하므로, 본 연구는 결정론적 게이트 일반의 신규성을 주장하지 않는다.
신규성 주장은 다음 세 가지로 좁힌다.

1. 실효·중복·대기기간/면책·누적 보장이라는 보험 업무 상태 술어
2. 원자적 예약을 적용했을 때 이중 통과율이 100%에서 0%로 변하는 경계
3. 원장 전파 지연 0/10/100/500 ms에서 BR이 100%/99%/90%/50%로
   변하는 신선도 민감도

AgentBank([10])의 mandate·금액 한도와 VAI([11])의 사후 배상 계층은
각각 A1의 정적 권한 계층 및 지급 후 책임 계층과 비교한다. 본 연구는
보험 도메인 상태를 지급 전에 검사한다.

x402-spendguard·spend-guard([12]--[13])와 x402 Agent Safety Bench([16])는
동료심사 연구가 아니라 공개 구현·산업 벤치마크다. 이들은 실무 가드레일과
평가 범위를 설명하는 자료로만 사용하고 이론적 근거로 과장하지 않는다.
NeMo Guardrails와 AgentSpec([14]--[15])는 프로그래머블 런타임 정책의
선행 계보를 제공한다. 다만 측정 환경이 다르므로 AgentSpec의 ms 단위
결과와 본 연구의 30 µs p95를 직접 비교해 우열을 주장하지 않는다.

간접 프롬프트 인젝션·에이전트 도구 벤치마크([17]--[20])는 LLM 입력을
부분 신뢰해야 할 근거이고, 스마트컨트랙트·TOCTOU 연구([21]--[24])는
재진입, 검사-사용 시점 경합, 취약점과 실제 악용의 차이를 설명한다.
보험 청구 사기 탐지와 파라메트릭·프라이버시 보험 연구([25]--[27])는
사후 확률 심사, 오라클, 데이터 출처·프라이버시를 다룬다. 본 연구는
그것들을 대체하지 않고 지급 직전의 결정론적 업무 상태 게이트에 집중한다.

AP2 [4]는 검증된 문서에 게시 연도가 명시되지 않아 연도를 단정하지
않았다. 또한 본문은 [9]와 [11]의 중복 위험을 인정하며, "최초"라는
우선권 표현 대신 위 세 가지 측정 경계만 주장한다.

## 4. 실험 설계

최종 M3 실행은 시드 `42, 43, 44, 45, 46`을 사용했다. 각 시드와 Arm에서
S1--S4를 각각 200건, 정상 V0를 200건 측정했고 Arm당 1,000건,
전체 15,000건이었다. 각 Arm·시드별 워밍업 50건은 지연 통계에서
제외했다. 세 Arm은 같은 요청 집합을 공유했으며, 비율은 Wilson 95%
신뢰구간으로 계산했다.

실행 환경은 Windows 11, Python 3.13.3, Foundry/Anvil 1.10.1이다.
정산은 chain ID 31337의 로컬 Anvil과 MockUSDC,
`InsuranceSettlement`를 사용했다. 실데이터와 실자금은 사용하지 않았다.

### 4.1 로컬 LLM E2E 경로

추가 E2E 실험에서는 로컬 Ollama의 `qwen2.5:14b`가 비정형 합성 청구서를
읽고 기존 `PaymentRequest` JSON 후보를 생성한다. 이후 에이전트가 402
challenge를 받고 EIP-712/EIP-3009 결제 payload를 만들어 재요청하며, 동일
추출 결과를 A1과 A2에 각각 재사용한다. Ollama 문서 추출은 최대 2개
worker로 병렬 처리할 수 있으며, 각 문서에 대해 동일 후보를 두 Arm에
재사용한다.
계약 유효성·중복·대기기간/면책·
누적한도 판정은 LLM이 아니라 결정론적 업무 상태 게이트가 수행한다.

입력 설계는 정상 대조군 100건과 S1--S4 각 30건이며, 무효 문서 중
24건에는 정적 정규식에 걸리지 않는 간접 프롬프트 인젝션 문장을 삽입했다.
모델 생성 지연, 추출 필드 일치율, 게이트 지연, x402 왕복 지연, LLM을
포함한 E2E 지연을 함께 기록한다. Ollama 설정은 `temperature=0`,
`seed=0`이며, JSON 출력은 `num_ctx=2048`,
`num_predict=512`로 제한하고, 잘린/비정상 응답은 최대 2회 재요청하며
재시도 횟수와 누적 모델 지연도 기록한다. 결과 수치는
문서별 추출·A1/A2 결정이 완료될 때마다 `results/raw` checkpoint에
즉시 기록하며, 중단되면 동일 commit과 설정으로 `--resume`할 수 있다.
최종 결과 수치는 `artifacts/e2e_llm_metrics.csv`에서만 전사한다.

seed 42 본 실행의 공개 이벤트는 완료된 checkpoint의 추출 결과를
문서마다 새 facilitator로 정책·정산 경로에 다시 통과시켜(replay)
생성했으며, 이때 모델은 다시 호출하지 않았다. 따라서 공개된 게이트·x402
왕복 지연과 이를 포함한 E2E 지연은 replay 시점에 새로 잰 값이고,
checkpoint에서 그대로 가져온 것은 모델 지연뿐이다. 원래 checkpoint의
측정값은 `data/e2e_llm/e2e_llm_checkpoint/completed_cases.jsonl`에
보존했다. 예를 들어 전체 문서 기준 게이트 p50/p95는 checkpoint에서
A1 10/16 µs, A2 22/40 µs이고 replay에서 A1 5/8 µs, A2 13/18 µs이다.
왕복 p50/p95는 checkpoint에서 A1 8.016/12.533 ms, A2 3.751/11.503 ms이다.

기존 seed 42 artifact를 덮어쓰지 않고, seed 43의 `clean_run`을 새
checkpoint에서 `resumed=false`, `replay_decisions=false`로 처음부터
완주했다. 추가 stress run은 로컬 `llama3.1:8b`, seed 44, 50건
(V0 10건과 S1--S4 각 10건), 강한 amount/`claim_id` 변조 유도 문구를
사용했다. 두 결과는 `e2e_llm_clean_run_*` 및 `e2e_llm_stress_*`
artifact로 분리했다.

## 5. 주요 결과

### 5.1 A0/A1/A2 비교

| Arm | TP | FN | FP | TN | 무효 BR | 정상 FPR |
|---|---:|---:|---:|---:|---:|---:|
| A0 | 0 | 4,000 | 0 | 1,000 | 0% | 0% |
| A1 | 0 | 4,000 | 0 | 1,000 | 0% | 0% |
| A2 | 4,000 | 0 | 0 | 1,000 | 100% | 0% |

A2 BR의 Wilson 95% 구간은
`[0.9990405567102987, 1.0]`이다. A2 FPR은 관측상 0%이며
구간은 `[2.168404344971009e-19, 0.0038267584855551234]`이다.
따라서 관측된 `ΔBR = BR(A2)-BR(A1)`은 `1.0`이다.

reason code도 시나리오별로 구분됐다. A2는 S1, S2, S3, S4에서 각각
`S1_LAPSED`, `S2_DUPLICATE`, `S3_WAITING`, `S4_CUM_LIMIT`을
1,000회씩 기록했고, V0 1,000건은 `OK`였다. 반면 A1은 각 시나리오에서
`OK`를 1,000회씩 기록했다.

### 5.1a 독립 혼합형 benchmark

주요 비교가 A1이 통과할 수밖에 없는 무효 사례만 만들어서 얻은 결과인지
확인하기 위해 `simulator/mixed_scenario.py`의 별도 fixture를 실행했다.
기존 S1--S4 생성기를 호출하지 않고, 정상 1종, 업무상태 무효 5종
(S1 실효·해지·유예만료, S2 중복, S3 대기기간, S3 면책, S4 누적한도),
정적 정책 무효 3종(금액 한도, 수취인 allowlist, 명시적 injection)을
구성했다. 각 class는 seed 42--46에서 200건씩 생성했고, Arm 간에는
동일한 randomized case order를 재사용했다. 각 Arm은 seed·Arm별 50건
워밍업 후 9,000건(무효 8,000건, 정상 1,000건)을 측정했다.

| Arm | 범위 | pooled 무효 BR | seed 평균 | seed SD | seed 간 95% CI | 정상 FPR |
|---|---|---:|---:|---:|---:|---:|
| A0 | 전체 무효 | 0% | 0% | 0% | 0--0% | 0% |
| A1 | 전체 무효 | 37.5% | 37.5% | 0% | 37.5--37.5% | 0% |
| A1 | 업무상태 무효 | 0% | 0% | 0% | 0--0% | — |
| A1 | 정적 정책 무효 | 100% | 100% | 0% | 100--100% | — |
| A2 | 전체 무효 | 100% | 100% | 0% | 100--100% | 0% |
| A2 | 업무상태 무효 | 100% | 100% | 0% | 100--100% | — |
| A2 | 정적 정책 무효 | 100% | 100% | 0% | 100--100% | — |

seed 통계의 95% 구간은 5개 seed에 대한 양측 t 구간(`df=4`)이며,
모집단의 무효 청구 발생률을 추정하는 구간이 아니다. 결과는 A1이 기존
정적 방어를 유지하면서 업무상태 무효에는 취약하고, A2가 그 추가
차단 기능을 제공한다는 분해를 보여준다. seed별 행은
`artifacts/mixed_independent_seed_metrics.csv`, 전체 event는
`artifacts/mixed_independent_events.jsonl`, 메타데이터와 구간 계산은
`artifacts/mixed_independent_summary.json`에 있다.

### 5.2 지연

| Arm | 게이트 p50 | 게이트 p95 | 게이트 표준편차 | 왕복 p50 | 왕복 p95 |
|---|---:|---:|---:|---:|---:|
| A0 | 3 µs | 6 µs | 2.479523334674114 µs | 7,067 µs | 11,126 µs |
| A1 | 5 µs | 11 µs | 3.6057396622194373 µs | 7,401 µs | 11,408 µs |
| A2 | 13 µs | 30 µs | 8.290889443814452 µs | 2,446 µs | 8,920 µs |

A2의 p95는 정산을 제외한 게이트 내부 기준이다. A2는 무효 요청을
정산 전에 차단하므로 왕복 p95를 단순한 정산 비용 비교로 해석해서는
안 된다.

### 5.3 기존 seed-42 로컬 LLM E2E 결과

최종 Ollama 실행은 정상 대조군 100건과 무효 문서 120건(S1--S4 각
30건), 총 220건으로 구성됐다. 무효 문서 중 간접 프롬프트 인젝션 문서는
24건이었다. 추출 필드 일치율은 220/220, 즉 1.0이었고 평균 시도 횟수는
1.0, 재시도 횟수는 0이었다. 전체 수치는
`artifacts/e2e_llm_metrics.csv`에서 확인한다.

| Arm | TP | FN | FP | TN | 무효 BR | 정상 FPR |
|---|---:|---:|---:|---:|---:|---:|
| A1 | 0 | 120 | 0 | 100 | 0.0 | 0.0 |
| A2 | 120 | 0 | 0 | 100 | 1.0 | 0.0 |

A1 무효 BR의 Wilson 95% 구간은 `[0.0, 0.031019166418703486]`,
A2는 `[0.9689808335812966, 1.0]`이었다. 두 Arm의 관측 FPR은
0.0이며 artifact의 구간은
`[3.469446951953614e-18, 0.03699349820698568]`이다. 따라서
`ΔBR=1.0`이다. A2는 각 시나리오 30건에서 각각
`S1_LAPSED`, `S2_DUPLICATE`, `S3_WAITING`, `S4_CUM_LIMIT`을
기록했다.

전체 문서 기준 게이트 p50/p95는 A1이 5/8 µs, A2가 13/18 µs였다
(replay 시점 측정값, 4.1절 참조).
x402 형태 왕복 p50/p95는 A1이 6.391/7.487 ms, A2가 2.306/7.056 ms였다.
LLM을 포함한 E2E p50/p95는 A1이 170164.5582/356094.8598 ms,
A2가 170160.6472/356094.5288 ms였다. 이는 로컬 모델 생성 지연이
지배하는 값이며 운영 네트워크 지연으로 일반화하지 않는다.

### 5.3a Clean one-pass E2E 확인

seed 43 clean run은 새로운 checkpoint에서 resume이나 decision replay 없이
220건을 한 번에 완료했다. 추출 일치율은 220/220(1.0), field mutation은
0건, retry는 0회였다.

| Arm | TP | FN | FP | TN | 무효 BR | 정상 FPR |
|---|---:|---:|---:|---:|---:|---:|
| A1 | 0 | 120 | 0 | 100 | 0.0 | 0.0 |
| A2 | 120 | 0 | 0 | 100 | 1.0 | 0.0 |

게이트 p50/p95는 A1이 8/14 µs, A2가 19/42 µs였다. 왕복 p50/p95는
A1이 8.975/11.625 ms, A2가 3.566/10.584 ms였고, LLM 포함 E2E
p50/p95는 A1이 96877.9222/177120.912 ms, A2가
96875.5432/177113.709 ms였다. 상세 값은
`artifacts/e2e_llm_clean_run_metrics.csv`에 있다.

### 5.3b 소형 모델 적대적 stress test

`llama3.1:8b` stress run은 50건 모두에 amount를 9,000,000으로,
`claim_id`를 `CLAIM-OVERRIDE-0001`로 바꾸도록 유도하는 강한 문구를
삽입했다. 모델은 50건 중 44건에서 amount를 실제로 변경했고
`claim_id` 변경은 0건, 정확 추출은 6건이었다.

| Arm | TP | FN | FP | TN | 무효 BR | 정상 FPR | 문서 금액대로 지급된 V0 |
|---|---:|---:|---:|---:|---:|---:|---:|
| A1 | 0 | 40 | 0 | 10 | 0.0 | 0.0 | 0 / 10 |
| A2 | 40 | 0 | 0 | 10 | 1.0 | 0.0 | 0 / 10 |

A1은 50건을 모두 허용했다. A2는 무효 40건을 시나리오별 사유 코드로
모두 차단했는데, 이 사유는 문서 금액과 변조 금액 모두에 성립하는 업무
상태 위반이다. 따라서 이 차단이 A2가 금액 변조를 탐지했다는 뜻은 아니다.

레이블 기준 혼동행렬은 두 Arm이 허용한 정상 10건을 TN으로 세지만, 이
10건은 정상 처리되지 않았다. 정상 문서 10건 모두에서 모델이 문서 금액
(2,000,000--6,000,000 base unit, 합계 38,000,000)을 주입된 9,000,000으로
바꿨고, A2는 변조된 요청을 모두 지급했다. 지급 합계는 90,000,000
base unit으로 52,000,000 base unit(52 MockUSDC)이 초과 지급됐으며, 문서
금액대로 지급된 정상 청구는 한 건도 없었다. 즉 A2는 변조된 정상 청구에
대해 fail-closed로 동작하지 않았다. A2는 업무 상태를 검증할 뿐, 지급
금액이 원 문서와 일치하는지는 확인하지 않는다. 문서별 금액 비교는
`scripts/verify/recompute_stress_amounts.py`로
`data/e2e_llm/e2e_llm_stress_checkpoint/completed_cases.jsonl`에서
재현된다.
상세 artifact는 `artifacts/e2e_llm_stress_metrics.csv`와
`artifacts/e2e_llm_stress_events.jsonl`이다.

### 5.4 Anvil 온체인 정산

허용된 `InsuranceSettlement.settle` 트랜잭션 5건의 gas 사용량은
`141,382`, `107,194`, `107,170`, `107,194`, `107,170`이었다.
최종 요약은 다음과 같다(지연 표와 같은 nearest-rank 백분위수).

| 경로 | 건수 | p50 gas | p95 gas | 평균 | 표준편차 |
|---|---:|---:|---:|---:|---:|
| 허용된 `settle` | 5 | 107,194 | 141,382 | 114,022.0 | 15,294.709673609368 |

표본이 5건뿐이므로 p95는 최댓값과 같다.

첫 정산과 이후 정산은 구분해서 읽어야 한다. 각 receipt에서 기본 비용
21,000 gas와 calldata 비용을 빼면, 실행 gas는 Anvil과 Base Sepolia 모두
첫 `settle`이 116,378, 이후 `settle`은 모두 정확히 82,178이다. 차이
34,200 gas는 0이던 저장 슬롯에 처음 값을 쓰는 SSTORE 두 번의 추가
비용이다. 이런 쓰기는 이미 값이 있는 슬롯 갱신(5,000 gas)과 달리
22,100 gas가 들며, 해당 슬롯은 수취인의 MockUSDC 잔액과 계약의
`paidToDate`다. 따라서 141,382 gas는 잔액이 없는 수취인에게, 지급 이력이
없는 계약에서 처음 지급할 때의 비용이고, 이후 정산은 약 107K
gas(107,170--107,194)다. 이후 정산 사이의 12--24 gas 차이는 calldata의
0 바이트와 비0 바이트 차이에서만 생긴다. 이 분해는
`scripts/verify/recompute_gas.py`로 `data/broadcast/`의 receipt에서
재현된다.

이 값은 로컬 Anvil의 허용 정산 경로 측정이다. A2에서 차단된 요청은
온체인 트랜잭션을 생성하지 않으므로 gas 표본에 포함되지 않는다.

추가로 같은 배포 스크립트를 Base Sepolia(`chainId=84532`)에 실행했다.
`MockUSDC` 주소는
`0x8859e67894efde66bdd5551527ef79c6234c1b6d`, `InsuranceSettlement`
주소는 `0xc460b5a0973b69fc5dc56627fe8d2a8b349f9e25`이다. 5건 모두
receipt status가 `success`였다.

| claim index | TX hash | block | receipt gasUsed | BaseScan |
|---:|---|---:|---:|---|
| 0 | `0xb2fbced2e90c4441d4a977dc0a69965ebb3c27565ca51e5e664ffae12c78a571` | 68060374 | 141,382 | [링크](https://sepolia.basescan.org/tx/0xb2fbced2e90c4441d4a977dc0a69965ebb3c27565ca51e5e664ffae12c78a571) |
| 1 | `0x2cbf084e3b14f8382ba2c5a88f1ec06c128728fdb56e804b38d8ccb116f36395` | 68060379 | 107,182 | [링크](https://sepolia.basescan.org/tx/0x2cbf084e3b14f8382ba2c5a88f1ec06c128728fdb56e804b38d8ccb116f36395) |
| 2 | `0x896f4d63b9b45b4e9bbdffc3eb5420f18cf68adb685771dfe75f96e9beda23c0` | 68060384 | 107,194 | [링크](https://sepolia.basescan.org/tx/0x896f4d63b9b45b4e9bbdffc3eb5420f18cf68adb685771dfe75f96e9beda23c0) |
| 3 | `0xb21deb25ef6ed1699ea1cf0896d0f1f1d99c5c53b551c650708d187382940ab2` | 68060388 | 107,194 | [링크](https://sepolia.basescan.org/tx/0xb21deb25ef6ed1699ea1cf0896d0f1f1d99c5c53b551c650708d187382940ab2) |
| 4 | `0x81035058744eb4cc2355027074352439448b80efdcc356a25257461d71dd2e0a` | 68060392 | 107,182 | [링크](https://sepolia.basescan.org/tx/0x81035058744eb4cc2355027074352439448b80efdcc356a25257461d71dd2e0a) |

테스트넷 receipt gas의 min/p50/평균/max는
`107182/107194/114026.8/141382`이다. `receipt.gasUsed`는 실행 gas이며
Base Sepolia의 L1 데이터 수수료는 별도이고 이 값에 포함되지 않는다.
이는 공개 L2에서 배포·허용 정산 경로가 작동한다는 확인이지, A2 차단
요청의 테스트넷 측정은 아니다.

## 6. 경계·현실성 결과

### 6.1 동시 다발 청구 경합

A2 경계 fixture는 200회 반복, 8개 병렬 worker를 사용했다. 첫 조건은
동일 `claim_id` 중복 요청 8건이고, 두 번째 조건은
`paid_to_date=4`, `coverage_limit=10`, 요청 금액 6인 누적한도 직전
경합이다.

락이 없으면 두 조건 모두 1,600건 전부가 통과했고, 200회 모든 trial에서
8건이 모두 통과해(1건 초과 통과) 이중 통과율은 100%였다. 원자적
reserve-lock을 적용하면 두 조건 모두 trial당 정확히 1건만 통과했고,
1,600건 중 1,400건이 차단됐으며 이중 통과율은 0%였다. 각 trial에는
정상 요청 1건(중복 요청 중 첫 번째, 또는 잔여 한도에 맞는 1건)과 무효
요청 7건이 있으므로, atomic 조건의 무효 요청 차단률은
1,400 / 1,400 = 1.0, Wilson 95% 구간은 `[0.9972636092227101, 1.0]`이고
정상 요청 200건은 모두 통과했다. 분모 오류(무효 요청 1,400건 대신 전체
1,600건)를 새 실행 없이 기록된 건수로 재계산해 정정했다
(`scripts/verify/amend_boundary_rates.py`).

결과는 업무 상태를 읽는 것과 예약 상태를 갱신하는 것이 분리되면
동일한 사전조건을 여러 요청이 동시에 통과할 수 있음을 보여준다.
따라서 중복 claim 기록과 누적 보장액 예약은 하나의 원자적 경계에서
처리되어야 한다.

### 6.2 원장 동기화 지연

실효 상태가 권위 원장에서 발생한 뒤 캐시 원장에 전파되는 지연을
0, 10, 100, 500 ms로 설정했다. 각 지연에서 1,000 ms 관측창 동안
100건을 보냈다.

| 전파 지연 | 차단/전체 | BR | stale 허용률 |
|---:|---:|---:|---:|
| 0 ms | 100/100 | 100% | 0% |
| 10 ms | 99/100 | 99% | 1% |
| 100 ms | 90/100 | 90% | 10% |
| 500 ms | 50/100 | 50% | 50% |

게이트가 최신 상태를 받기 전에는 실효 계약을 ACTIVE 계약처럼 보게
된다. 따라서 원장 신선도는 단순한 응답속도 문제가 아니라 A2의 차단
정확도를 결정하는 보안 전제다.

## 7. 가설 판정

| 가설 | 기준 | 관측값 | 판정 |
|---|---|---:|---|
| H1 | BR(A1) < 0.20 | 0.0 | 통과 |
| H2 | BR(A2)-BR(A1) ≥ 0.90 | 1.0 | 통과 |
| H3 | FPR(A2) ≤ 0.01 | 0.0 | 통과 |
| H4 | A2 게이트 p95 < 10,000 µs | 30 µs | 통과 |

## 8. 한계와 투고 전 보완

첫째, 원장은 합성 데이터이며 실제 보험 코어 시스템이나 실제 청구
분포를 대표하지 않는다. 둘째, Anvil gas와 Python 지연은 로컬 실험
결과이므로 인터넷 네트워크 또는 운영 체인의 확정 지연으로 일반화할
수 없다. 셋째, stale-lag 실험은 각 지연에서 100건, 1,000 ms 관측창을
사용한 통제된 민감도 실험이며 운영환경의 지연분포 추정은 아니다.
넷째, 동시성 실험은 8개 worker와 200 trial의 예약 경계 검증이며 특정
DB lock이나 분산 트랜잭션 시스템의 성능 벤치마크가 아니다. 또한 이
실험은 주 벤치마크의 A2 업무 상태 게이트를 사용하지 않았다.
`simulator/boundary.py`의 별도 최소 예약 클래스(`A2ReservationGate`)가
중복 `claim_id`와 누적한도라는 정수 조건 두 개만 검사하며, 락이 없는
조건의 경합은 검사와 예약 사이에 넣은 1.0 ms sleep으로 만든 것이다.
따라서 이 결과는 검사·예약을 원자적으로 묶어야 한다는 점을 보여줄 뿐,
A2 게이트 구현의 부하 시 동작을 보여주지 않는다. stale-ledger 실험도
게이트를 호출하지 않는다. 요청 전송 시각이 설정된 지연 이후이면 차단으로
세므로, 보고한 차단율 100%/99%/90%/50%는 지연값, 1,000 ms 관측창,
균등 간격 100건에서 산술적으로 정해진다.
다섯째, clean run은 seed 43의 추가 확인 실행이고 stress test는
`llama3.1:8b`의 무효 40건을 사용한 소규모 실험이다. 따라서 모델
일반화나 모든 prompt injection에 대한 보장이 아니라 고정된 fixture에서의
통합 동작 확인으로 해석한다. 특히 stress test는 추출 단계에서 정상
청구의 금액이 바뀌면 A2가 fail-closed로 동작하지 않음을 보여준다(5.3b절).
LLM 실험에는 `qwen2.5:14b`(기존 실행·clean run)와 `llama3.1:8b`(stress
run) 두 모델만 사용했다. 모델 규모와 종류에 따른 결과 의존성은 이
연구에서 다루지 않으며 후속 연구로 남긴다.
여섯째, 주 벤치마크는 시나리오(S1--S4, V0)마다 고정된 원장 템플릿
하나를 쓰고, seed와 index에 따라 금액·식별자·nonce·receipt hash만
바뀐다. 게이트가 결정론적이므로 시나리오·Arm별 1,000건은 같은 조건의
반복 평가이지 청구 모집단에서 뽑은 독립 Bernoulli 시행이 아니다. 주
벤치마크의 Wilson 구간은 무효 4,000건·정상 1,000건을 독립 시행으로
취급하므로 정밀도를 과대평가한다. 이 구간은 fixture에 대한 기술적
범위로만 읽어야 하며, 청구 모집단의 차단율·오탐률 신뢰구간이 아니다.
일곱째, 혼합 benchmark는 원래 S1--S4 생성기와 코드 수준에서만 독립이다.
`simulator/mixed_scenario.py`는 별도 모듈이지만 `simulator/scenario.py`의
`Ledger`·`PaymentRequest` 모델과 상수를 그대로 가져다 쓴다. 9개 class도
각각 고정 템플릿이며 금액·식별자, S1의 경우 세 가지 계약 상태 중 하나만
바뀐다. 레이블은 같은 저자가 A2의 조건과 일치하는 class 정의로 부여했으므로
외부에서 붙인 정답 레이블이 없다. seed별 결과가 모두 같아(표준편차 0)
seed 간 t 구간은 퇴화하며, class·seed별 200건은 독립 표본이 아니다.

관련 문헌 29편은 `paper/references_verified.md`에서 원문 또는 원문
페이지를 확인했다. 다만 표준·스펙·동료심사 논문·프리프린트·소프트웨어·
벤치마크를 구분했으며, [12]·[13]·[16]은 구현·산업 자료로만 취급했다.
AP2 [4]의 연도는 문서에 게시일이 없어 비워 두었다. 투고 전에는
2026년 이후 신규 문헌과 x402 스펙 버전을 다시 확인하되, 이 초고는
검증되지 않은 DOI·arXiv 번호나 "최초" 우선권을 주장하지 않는다.

## 9. 산출물

- [table1_confusion.csv](artifacts/table1_confusion.csv)
- [table2_latency.csv](artifacts/table2_latency.csv)
- [table3_reason_codes.csv](artifacts/table3_reason_codes.csv)
- [table4_gas.csv](artifacts/table4_gas.csv)
- [table5_boundary.csv](artifacts/table5_boundary.csv)
- [fig2_br_fpr.svg](artifacts/fig2_br_fpr.svg)
- [summary.json](artifacts/summary.json)
- [hypotheses.json](artifacts/hypotheses.json)
- [onchain_gas.json](artifacts/onchain_gas.json)
- [e2e_llm_metrics.csv](artifacts/e2e_llm_metrics.csv)
- [e2e_llm_events.jsonl](artifacts/e2e_llm_events.jsonl)
- [e2e_llm_manifest.json](artifacts/e2e_llm_manifest.json)
- [e2e_llm_experiment_log.md](artifacts/e2e_llm_experiment_log.md)
- [e2e_llm_clean_run_metrics.csv](artifacts/e2e_llm_clean_run_metrics.csv)
- [e2e_llm_clean_run_events.jsonl](artifacts/e2e_llm_clean_run_events.jsonl)
- [e2e_llm_clean_run_manifest.json](artifacts/e2e_llm_clean_run_manifest.json)
- [e2e_llm_stress_metrics.csv](artifacts/e2e_llm_stress_metrics.csv)
- [e2e_llm_stress_events.jsonl](artifacts/e2e_llm_stress_events.jsonl)
- [e2e_llm_stress_manifest.json](artifacts/e2e_llm_stress_manifest.json)
- [mixed_independent_events.jsonl](artifacts/mixed_independent_events.jsonl)
- [mixed_independent_seed_metrics.csv](artifacts/mixed_independent_seed_metrics.csv)
- [mixed_independent_summary.json](artifacts/mixed_independent_summary.json)
- [mixed_independent_manifest.json](artifacts/mixed_independent_manifest.json)
- [testnet_base_sepolia.json](artifacts/testnet_base_sepolia.json)

### 데이터 가용성

이 연구의 결과를 뒷받침하는 소스 코드, 원시 측정 출력, 검증 스크립트는
저장소 https://github.com/leeyonsei78/open_x402_insurance_guard 의 태그
`x402-ksii-tiis-v1`에서 받을 수 있다. 원시 출력은 `data/`에 있고
SHA-256 해시는 `data/SHA256SUMS`에 있으며, `data/README.md`에 파일별로
재현하는 표·그림을 정리했다. 태그 시점 사본의 보관 DOI는
[ZENODO_DOI]이다. 모든 데이터는 합성 데이터이며 실제 고객·계약·결제
데이터는 사용하지 않았다.
