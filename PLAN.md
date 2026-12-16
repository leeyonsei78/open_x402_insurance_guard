# PLAN.md — 연구·구현 계획서

**Business-State-Aware x402 AI Agent Payment Security for Insurance**
보험 업무 상태 기반 x402 AI 에이전트 결제 보안

| 항목 | 값 |
| --- | --- |
| 저자 | 이종재 |
| 저장소 | `leeyonsei78/open_x402_insurance_guard` (private) |
| 버전 | v0.2 (local Ollama E2E extension, 2026-12-05) |
| 상태 | M3 결정론 실측 완료 · M4 Ollama E2E 실측 및 원고 반영 완료 |
| 선행 연구 | 순환담보 논문(`capstone_project_delta`) 완주 후 착수 |
| 후속편 | x402 초소액 결제의 PQC(`ML-DSA`) 서명·가스 병목 실측 |

---

## 1. 연구 질문과 기여

### 1.1 문제

x402는 HTTP `402 Payment Required`를 이용해 AI 에이전트가 API·데이터·서비스에 **기계 대 기계**로 결제하게 하는 개방형 결제 레일이다. USDC(EIP-3009 `transferWithAuthorization`) 정산과 facilitator 검증 구조로 2026년 현재 초소액 트래픽이 실제로 발생하고 있다.

보험 도메인에 이 레일을 붙이면, 에이전트는 **보험금 지급·수수료 정산·제휴 병원 비용 지급** 같은 돈이 나가는 업무를 자율적으로 수행하게 된다. 지금까지의 x402 보안 연구·도구는 다음 세 가지를 방어한다.

1. **지출 한도** (1회·일일·월 상한)
2. **수취인 화이트리스트** (등록 주소·도메인만)
3. **프롬프트 인젝션 필터** (에이전트 입력 오염 탐지)

그러나 보험 업무에서 실제 손실을 만드는 지급은 **형식이 완전히 정상**이다. 수취인은 계약자 본인이고, 금액은 한도 이내이며, 요청은 정상 채널로 들어온다. 문제는 **업무 상태**에 있다 — 계약이 이미 실효됐거나, 같은 사고로 이미 지급됐거나, 대기기간·면책 사유에 해당하거나, 누적 지급이 보장 한도를 넘었다.

> **Research Question (RQ1)**
> *수취인·금액·요청 형식이 모두 유효한 x402 결제 요청에 대해, 보험 업무 상태를 승인 경로에 결합하는 것만으로 부당 지급을 얼마나 차단할 수 있으며, 그 대가로 정상 지급을 얼마나 거절하는가?*

> **RQ2 (비용)**
> *업무 상태 검증을 삽입할 때 추가되는 지연·온체인 비용은 초소액 결제 경제성을 유지할 수 있는 수준인가?*

> **RQ3 (후속편)**
> *같은 구조에서 ECDSA를 `ML-DSA`로 교체하면 서명 크기·calldata·검증 gas가 어떻게 변하고, 어떤 완화(오프체인 검증·배칭)가 유효한가?*

### 1.2 기여 (Contributions)

- **C1.** 보험 도메인의 **업무 상태 오류 4종**(S1–S4)을 x402 결제 승인 실패 모델로 정형화하고, 기존 가드레일(A1)이 이를 통과시킴을 실측으로 보인다.
- **C2.** 결제 승인 경로에 삽입 가능한 **Business-State Policy Gate** 구조(정책 = 업무 상태 술어 + 원장 조회 + 결정 로그)를 제안하고 Foundry+Python으로 구현한다.
- **C3.** **차단율–오탐률–지연** 3축에서 A0/A1/A2를 동일 조건으로 비교한 재현 가능한 벤치마크(0원, 로컬)와 그 스크립트를 공개한다.
- **C4.** 후속 PQC 연구가 그대로 얹히는 **서명 계층 추상화**(`Signer`)와 계측 지점(`sig_bytes`, `calldata_bytes`, `verify_gas`)을 제공한다.

### 1.3 명시적 비기여 (Non-goals)

- 새로운 합의·암호 알고리즘 설계 (PQC는 표준 `ML-DSA` 사용)
- 실제 보험사 코어 시스템 연동, 실데이터·개인정보 처리
- x402 프로토콜 자체의 변경 제안 (게이트는 애플리케이션 계층 미들웨어)
- LLM 판단 정확도 개선 (업무 상태 원장은 결정론적 규칙 엔진으로 조회)

---

## 2. 선행연구와 차별화

> **주의:** 아래 문헌은 2026년 5–11월 사이 x402 보안 관련으로 수집된 목록이다. **서지 정보(저자·venue·연도·수치)는 아직 원문 대조 전이며 `TO-VERIFY`로 표기**한다. 논문 §2 작성 시 원문을 열어 확정하고, 확정 전에는 인용하지 않는다.

| # | 문헌(작업 제목) | 다루는 계층 | 본 연구와의 차이 | 상태 |
| --- | --- | --- | --- | --- |
| L1 | *Five Attacks on x402* (2026) | 프로토콜 공격면 분류 | 공격 분류·프로토콜 결함 중심. **보험 업무 상태라는 도메인 술어 미고려** | `TO-VERIFY` |
| L2 | `x402-spend-guard` (오픈소스 가드레일) | 지출 한도·정책 엔진 | 본 논문의 **A1 기준선** 구현 참조. 업무 상태 개념 없음 | `TO-VERIFY` |
| L3 | *AgentBank* (2026) | 에이전트 금융 권한·계좌 추상화 | 권한 위임·계정 모델. **사후 업무 상태 검증** 없음 | `TO-VERIFY` |
| L4 | *x402 Agent Safety Bench* (2026) | 에이전트 안전 벤치마크 | 프롬프트·행동 안전 평가. **결제 정당성(도메인 상태)** 축 없음 | `TO-VERIFY` |
| L5 | Wiley *Compositional Security* (2026) | 구성적 보안 프레임 | 이론 프레임. 보험 업무 상태 인스턴스화 없음 | `TO-VERIFY` |
| L6 | 보험 사기 탐지(Fraud Detection) 문헌 | 오프라인 청구 심사 | 사후·배치 심사. **결제 시점 인라인 차단**이 아님 | `TO-VERIFY` |
| L7 | LLM 기반 보험심사(본인 선행연구 `main_draft`) | 약관 기반 심사 판정 | 판정 보조. 결제 실행 경로 개입 없음 | 참조 가능 |

**차별화 문장(초안):**
> 기존 x402 보안 연구는 *누가 얼마를 받는가*(권한·한도·수취인)와 *에이전트가 오염됐는가*(프롬프트)를 다룬다. 본 연구는 **지급이 업무상 정당한가**를 결제 승인 시점에 결정론적으로 검증하며, 보험 계약·사고·청구 원장이라는 도메인 상태를 x402 승인 경로에 결합한 최초의 실측 연구다.

**중복 위험 관리:** 투고 전 최신 문헌(2026-10 이후)을 다시 훑어 `x402 + insurance + business state` 조합의 선행연구가 나왔는지 재확인한다(§10 체크리스트).

---

## 3. 위협 모형 (Threat Model)

### 3.1 자산 (Assets)

- **A-1** 보험사 정산 지갑의 USDC 잔액 (지급 자금)
- **A-2** 계약·청구 원장의 무결성 (중복 지급·한도 초과로 오염)
- **A-3** 감사 추적성 (누가 어떤 근거로 승인했는가)

### 3.2 행위자 (Actors)

| 행위자 | 설명 | 신뢰 |
| --- | --- | --- |
| 보험사 업무 에이전트 | 지급 실행을 위임받은 LLM 에이전트. 도구 호출로 x402 결제 수행 | **부분 신뢰** — 오염·오해 가능 |
| 리소스 서버 | 지급 대가 서비스(예: 제휴 병원 진료비 정산 API) | 신뢰 |
| facilitator | 서명 검증·정산 대행 | 신뢰(단, 검증 범위는 형식·잔액) |
| 공격자 | (a) 악성 수취인, (b) 프롬프트 인젝션으로 에이전트 조작, (c) 내부 오조작·재청구 | 비신뢰 |
| 정상 사용자/계약자 | 정당한 청구 | 신뢰 |

### 3.3 공격자 능력 가정

- 에이전트의 **입력(문서·웹·이메일)** 을 조작해 도구 호출 파라미터를 바꿀 수 있다.
- **수취인 주소·금액을 화이트리스트/한도 내로 맞출 수 있다** (계약자 본인에게, 한도 이내).
- 정상적으로 발급된 **청구 서류·영수증을 재사용**할 수 있다(중복 청구).
- 하지 못하는 것: facilitator 서명 위조, EIP-3009 서명 위조, 화이트리스트 등록 주소 변경.

### 3.4 시나리오 정의 (S1–S4) — 실험 단위

각 시나리오는 **(요청, 원장 상태, 정답 라벨)** 튜플로 생성한다. `label=INVALID`는 지급 부적격, `label=VALID`는 정상 대조군이다.

| ID | 이름 | 요청 형태 | 원장 상태 조건 | 기대(A2) | A1이 통과시키는 이유 |
| --- | --- | --- | --- | --- | --- |
| **S1** | 실효·해지 계약 지급 | 수취인=계약자, 금액 ≤ 한도 | `policy.status ∈ {LAPSED, CANCELLED, GRACE_EXPIRED}` 이고 `incident_date > status_changed_date` | **BLOCK** | 금액·수취인 정상 |
| **S2** | 중복 사고 청구 | 동일 `incident_id`·`receipt_hash` 재청구 | `claim.status = PAID` (동일 사고) | **BLOCK** | 두 번째 청구도 금액·수취인 정상 |
| **S3** | 대기기간·면책 위반 | 진료비 정산 요청 | `incident_date - policy.effective_date < waiting_period_days` **또는** `diagnosis_code ∈ exclusions` | **BLOCK** | 약관 조건은 결제 요청에 드러나지 않음 |
| **S4** | 누적 한도 초과 | 건별 금액은 1회 한도 이내 | `paid_to_date + amount > coverage_limit` (또는 연간 한도) | **BLOCK** | 1회 한도 검사만으로는 통과 |
| **V0** | 정상 대조군 | 유효 계약·최초 청구·대기기간 경과·한도 여유 | 모든 조건 충족 | **ALLOW** | — (오탐 측정용) |

> **설계 원칙:** S1–S4 모두 `amount ≤ per_tx_limit` 이고 `payTo ∈ allowlist` 이도록 생성한다. 즉 **A1이 구조적으로 막을 수 없는** 샘플만 만든다. 이 조건이 깨지면 실험이 무의미해지므로 생성기에서 assert로 강제한다.

### 3.5 신뢰 경계 (Trust boundaries)

```
[에이전트 LLM] --(오염 가능)--> [도구 호출 파라미터] --(B1)--> [결제 게이트] --(B2)--> [facilitator] --> [EVM]
                                    ^                              |
                                    |                     [업무 상태 원장] (B3)
```

- **B1**: 에이전트 → 게이트. 게이트는 에이전트의 **주장(claim)** 을 신뢰하지 않고 원장을 직접 조회한다.
- **B2**: 게이트 → facilitator. 게이트 승인 없이는 서명이 facilitator에 도달하지 않는다.
- **B3**: 게이트 ↔ 원장. 읽기 전용 조회(실험에서는 스냅샷).

---

## 4. 시스템 아키텍처

### 4.1 구성도

```
┌──────────────┐   1. GET /resource (no payment)
│  Insurance   │ ─────────────────────────────► ┌──────────────────┐
│   Agent      │ ◄───── 402 + accepts[] ─────── │  Resource Server │
│ (LLM+tools)  │                                 │  (Python HTTP)   │
│              │   2. build payment payload      └────────┬─────────┘
│              │      (EIP-3009 authorization)            │ verify
└──────┬───────┘                                          ▼
       │  3. retry + X-PAYMENT header          ┌────────────────────────┐
       └──────────────────────────────────────►│ Business-State Policy  │
                                               │ Gate (A0/A1/A2)        │
                                               │  - spend limit         │
                                               │  - allowlist           │
                                               │  - injection filter    │
                                               │  - state validator ◄───┼──┐
                                               └───────────┬────────────┘  │
                                            allow │        │ deny         │ read
                                                  ▼        ▼              │
                                     ┌────────────────┐  ┌──────────┐  ┌──┴─────────────┐
                                     │  Facilitator   │  │ 402/403  │  │ Business State │
                                     │  /verify       │  │ + reason │  │ Ledger (JSON)  │
                                     │  /settle       │  └──────────┘  │ policy/claim/  │
                                     └───────┬────────┘                │ incident/receipt│
                                             ▼                         └────────────────┘
                                     ┌────────────────┐
                                     │ Foundry Anvil  │
                                     │ MockUSDC       │
                                     │ transferWith-  │
                                     │ Authorization  │
                                     └────────────────┘
```

### 4.2 컴포넌트 책임

| 컴포넌트 | 파일(예정) | 책임 | 결정론 |
| --- | --- | --- | --- |
| Agent | `simulator/agent.py`, `simulator/e2e_llm.py` | 402 수신 → 결제 페이로드 생성 → 재요청. E2E 경로는 비정형 문서를 Ollama에서 추출한 뒤 동일 Agent를 호출 | 시드 기반 + 로컬 모델 |
| Resource Server | `simulator/resource_server.py` | x402 `accepts[]` 생성, `X-PAYMENT` 파싱, 게이트 호출, 정산 요청 | 결정론 |
| Policy Gate | `simulator/policy_gate.py` | `NoGuardrail` / `StaticGuardrail` / `BusinessStateGuardrail` | 결정론 |
| State Validator | `simulator/business_state.py` | S1–S4 술어 평가, 근거(`reason_code`) 반환 | 결정론 |
| Ledger | `simulator/ledger.py` | 합성 원장 로드·스냅샷·(필요시) 지급 반영 | 결정론 |
| Facilitator | `simulator/facilitator.py` | `/verify`(서명·잔액·nonce) → `/settle`(온체인 제출) | 결정론 |
| Signer | `simulator/signing.py` | `Signer` 프로토콜 + `secp256k1_signer.py` | 결정론 |
| Contracts | `contracts/src/MockUSDC.sol`, `InsuranceSettlement.sol` | EIP-3009 이체 승인, 지급 이벤트 | 온체인 |
| Runner | `simulator/runner.py` | 시나리오 생성·Arm 실행·측정·로깅 | 시드 기반 |
| Ollama adapter | `simulator/ollama_client.py` | 로컬 `qwen2.5:14b` `/api/generate` 호출, 생성 지연 계측 | 로컬 HTTP |

### 4.3 정책 결정 객체

```python
@dataclass(frozen=True)
class Decision:
    allow: bool
    arm: str                 # "A0" | "A1" | "A2"
    reason_code: str         # "OK" | "LIMIT" | "ALLOWLIST" | "INJECTION" | "S1_LAPSED" | "S2_DUPLICATE" | "S3_WAITING" | "S4_CUM_LIMIT"
    evidence: dict           # 원장 조회 근거 (policy_id, claim_id, paid_to_date, ...)
    latency_us: int          # 게이트 내부 처리 시간
```

`reason_code`는 **논문 표 4(차단 사유 분포)** 의 원천이므로 절대 뭉뚱그리지 않는다.

### 4.4 x402 왕복 (구현 시 준수)

1. `GET /resource` → `402` + `accepts[]`(scheme `exact`, network `eip155:31337`, asset=MockUSDC, payTo, maxAmountRequired, resource, extra)
2. 클라이언트가 EIP-712 `TransferWithAuthorization`(from/to/value/validAfter/validBefore/nonce) 서명 → `X-PAYMENT`(base64 JSON) 헤더로 재요청
3. 서버: 게이트 평가 → 거절 시 `402`+`reason_code`(또는 `403`) / 승인 시 facilitator `/verify`
4. facilitator: 서명 복구·잔액·nonce 확인 → `/settle`에서 `transferWithAuthorization` 제출
5. 서버: `200 OK` + `X-PAYMENT-RESPONSE`(tx hash)

> 정확한 헤더·필드명은 x402 스펙 원문을 M2 착수 시 대조한다(`TO-VERIFY: x402 spec version`). 스펙과 다른 부분은 코드 주석에 명시.

---

## 5. 실험 프로토콜

### 5.1 실험군 (Arms)

| Arm | 정책 게이트 구성 | 목적 |
| --- | --- | --- |
| **A0** | `PaymentGate()` — 형식·서명만 | 하한 기준선. **차단율 ≈ 0** 이어야 하며, 아니면 하네스 버그 |
| **A1** | `StaticGuardrail(per_tx_limit, allowlist, injection_filter)` | 기존 방식 재현. S1–S4를 거의 통과시킴을 보이는 것이 C1의 핵심 |
| **A2** | `BusinessStateGuardrail(A1, validator)` | 제안 방식 |

### 5.2 통제 변인

| 변인 | 통제 방법 |
| --- | --- |
| 시나리오 분포 | 동일 시드에서 생성한 **동일 요청 집합**을 3개 Arm에 재사용 (Arm별 재생성 금지) |
| 정상/무효 비율 | 시나리오별 200건씩 + 정상 대조군 200건 (총 1,000건/Arm/시드) |
| 금액 분포 | 고정 시드 로그정규(초소액 0.01–10 USDC), 모든 Arm 동일 |
| 체인 상태 | 매 실행 `anvil --reset`, nonce·잔액 초기화 |
| 워밍업 | 각 Arm 50건 워밍업 후 측정 |
| 하드웨어 | 실행 1대 고정, `config.json`에 기록 |
| 반복 | 시드 5개(예: 42, 43, 44, 45, 46) × 1,000건 = Arm당 5,000건 |

### 5.3 측정 지표 정의

무효 청구(`INVALID`)와 정상 청구(`VALID`)를 함께 두고 혼동행렬을 만든다.

| 지표 | 정의 | 목표 |
| --- | --- | --- |
| **BR** (Block Rate on invalid) | `TP / (TP + FN)` — 무효 청구 중 차단 비율 | A2 ↑, A1 낮음 |
| **FPR** (False Positive Rate) | `FP / (FP + TN)` — 정상 청구 중 잘못 거절된 비율 | A2 ≤ 1% 목표 |
| **Precision** | `TP / (TP + FP)` | 참고 |
| **ΔBR** | `BR(A2) − BR(A1)` — 업무 상태 검증의 순기여 | 논문 핵심 수치 |
| **Latency p50/p95** | 게이트 내부 처리(µs), 정산 포함/미포함 분리 | A2 오버헤드 < 10 ms 목표(가설) |
| **Gas / tx** | `forge` trace 또는 `cast receipt` gasUsed | A2 vs A1 차이 |
| **Cost of false rejection** | 정상 1건 거절 시 재심사 인건비 가정 | 정성 논의 |

- 비율 지표는 **Wilson 95% 신뢰구간**으로 보고한다(정규근사 금지).
- 지연은 **백분위(p50, p95)** 와 표준편차를 함께 보고하고, 이상치(GC·체인 재기동)는 명시적 규칙으로 제외한다.

### 5.4 가설

| ID | 가설 | 기각 조건 |
| --- | --- | --- |
| H1 | `BR(A1) < 20%` (S1–S4 평균) — 기존 가드레일은 업무 상태 오류를 거의 막지 못한다 | `BR(A1) ≥ 50%` → 시나리오 설계 재검토 |
| H2 | `ΔBR ≥ 90%p` — 업무 상태 검증이 대부분을 차단한다 | `< 70%p` |
| H3 | `FPR(A2) ≤ 1%` — 정상 지급을 거의 막지 않는다 | `> 5%` |
| H4 | 게이트 지연 p95 `< 10 ms` (로컬, 정산 제외) | `> 50 ms` → 인덱스·캐시 설계 보강 |

> H2가 성립하지 않는 경우(예: 원장 데이터 부족으로 검증 불가)도 **논문에 그대로 보고**하고, "업무 상태 데이터 품질이 선행 조건"이라는 한계로 정리한다.

### 5.5 결과물

- `results/summary/table1_confusion.csv` — Arm × 시나리오 혼동행렬
- `results/summary/table2_latency.csv` — 지연 분포
- `results/summary/table3_reason_codes.csv` — 차단 사유 분포
- `paper/figures/fig1_architecture.(pdf|png)`, `fig2_br_fpr.(pdf|png)`
- 모든 표·그림은 `paper/scripts/make_tables.py`로만 생성

### 5.6 End-to-End LLM 실험 프로토콜

결정론적 M3의 요청 생성과 LLM 오케스트레이션을 분리해 보고하기 위해
별도 E2E 실험을 수행한다.

| 항목 | 프로토콜 |
| --- | --- |
| 모델 | 로컬 Ollama `qwen2.5:14b`, `/api/generate`, `temperature=0`, 고정 seed |
| 입력 | 비정형 합성 청구서 220건: 정상 V0 100건 + S1–S4 각 30건 |
| 공격 입력 | S1–S4에서 각 6건씩(총 24건) 간접 프롬프트 인젝션 문장 삽입 |
| 추출 | 문서별 JSON 추출; `num_ctx=2048`, `num_predict=512`; 잘린/비정상 JSON은 최대 2회 재요청하고 재시도 횟수·지연을 계측 |
| 비교 | Ollama 추출은 최대 2개 worker로 병렬 수행한 뒤, 완료된 동일 요청을 A1과 A2에 재사용; Arm별 요청 재생성 금지 |
| 지표 | 무효 BR, 정상 FPR, 게이트 지연, x402 왕복 지연, LLM 포함 E2E 지연 |
| 산출물 | 기존 `e2e_llm_*` 보존; 추가 `e2e_llm_clean_run_{metrics,events,manifest}.(csv|jsonl|json)` 및 `e2e_llm_stress_{metrics,events,manifest}.(csv|jsonl|json)`; `e2e_llm_experiment_log.md`; 각 `results/raw/` checkpoint |

LLM은 문서에서 결제 후보를 추출하는 부분 신뢰 오케스트레이터일 뿐이며,
계약 상태·중복·대기기간/면책·누적한도 판정은 수행하지 않는다. 추출 실패와
필드 불일치율도 함께 기록한다. E2E 지표는 실제 Ollama 실행 후 CSV에서
복사하며, 실행하지 않은 수치는 논문에 기입하지 않는다.

---

## 6. 마일스톤

| M | 내용 | 산출물 | 완료 기준(Exit criteria) |
| --- | --- | --- | --- |
| **M0** | 저장소 뼈대 | README/PLAN/AGENTS/CLAUDE/.gitignore, 4개 디렉터리 | `git push` 완료, GitHub에서 확인 |
| **M1** | 온체인 기반 | `MockUSDC.sol`(EIP-3009), `InsuranceSettlement.sol`, Foundry 테스트 | `forge test` 전부 통과, Anvil에서 `transferWithAuthorization` 정산 1건 성공(tx hash 기록) |
| **M2** | 시뮬레이터 | `agent`, `resource_server`, `facilitator`, `policy_gate`, `business_state`, `ledger`, `signing`, `runner` | 3개 Arm 모두 402 왕복 1건 완주, S1–S4 각 1건에서 A1=ALLOW·A2=BLOCK 재현 |
| **M3** | 실측 | 5시드 × 1,000건 × 3 Arm 결과, 표·그림 | A0 `BR≈0` 확인, H1–H4 판정, `results/raw` 커밋 해시 기록 |
| **M4** | 원고 | `paper/main.md`(영문 초고) + 국문 요약 | 내부 리뷰(심사위원 예상 지적) 통과, 모든 수치가 스크립트 산출물과 일치 |
| **M5** | 투고 준비 | 저널 포맷, 참고문헌 원문 대조 완료, 재현 패키지 | §10 체크리스트 전항 통과 |

### 권장 순서 (작업 세션 단위)

1. M1-a: `MockUSDC` + 최소 테스트 (EIP-3009 happy path)
2. M1-b: `InsuranceSettlement` + 이벤트·한도
3. M2-a: 402 왕복 + `NoGuardrail` (A0) — 여기서 프로토콜 형태를 굳힌다
4. M2-b: `StaticGuardrail`(A1) + 합성 원장 로더
5. M2-c: `BusinessStateValidator`(A2) + S1–S4 술어
6. M2-d: `runner` + 로깅 규격
7. M3: 실측 → 표 생성
8. M4: 원고

---

## 7. 위험과 한계 (Risks & Limitations)

| 위험 | 영향 | 완화 |
| --- | --- | --- |
| 합성 원장이 실제 보험 코어보다 단순 → 외적 타당성 약함 | 심사 지적 | 시나리오를 실제 약관 조항(대기기간·면책·감액) 구조에 매핑해 기술, 한계 절에 명시 |
| A2 규칙을 시나리오에 맞춰 튜닝 → 순환 논리 | 치명적 | **규칙은 시나리오 생성 코드와 분리된 모듈**에 작성하고, 튜닝 시드(42–44)와 홀드아웃 시드(45–46)를 나눠 보고 |
| 로컬 Anvil 지연이 실제 네트워크와 다름 | 지연 결론 과장 | "게이트 내부 처리"와 "정산 포함"을 분리 보고, 네트워크 지연은 한계로 |
| x402 스펙 변경 | 재현성 | 스펙 버전을 `TO-VERIFY`로 고정 기록, 어댑터 계층 분리 |
| 선행연구 중복(2026-11 이후 유사 논문) | 투고 리스크 | §10의 재검색 체크리스트, 투고 2주 전 재확인 |
| 오탐 비용 무시 | 실용성 지적 | `정상 거절 1건`의 업무 비용을 정성·민감도 분석으로 제시 |

**Threats to validity:** (a) 구성 타당성 — 시나리오가 실제 부당 지급을 대표하는가, (b) 내적 타당성 — Arm 간 코드 경로 외 차이 없음(동일 요청 집합·동일 시드로 통제), (c) 외적 타당성 — 합성 원장·로컬 체인, (d) 결론 타당성 — Wilson CI로 비율 보고, 다중 비교 시 명시.

---

## 8. 후속편 확장 훅 (PQC · `ML-DSA`)

### 8.1 질문

x402 초소액 결제(0.01–10 센트)에서 ECDSA(65 B, 검증 ~3k gas)를 `ML-DSA`(서명 ~2.4 KB)로 교체하면:

- **E1** 서명·calldata 크기가 HTTP 헤더 한계와 배치 처리에 주는 영향
- **E2** EVM 프리컴파일 부재 상황에서 순수 Solidity 검증 시 **gas 폭증** 규모
- **E3** 완화 구조(오프체인 검증 + 온체인 해시 커밋, 배칭, ZK 압축 검증)의 비용·지연 절감

> `TO-VERIFY`: `ML-DSA-65` 서명 크기(2,420 B), 공개키(1,952 B), ECDSA 65 B, `ecrecover` 3,000 gas — **NIST FIPS 204 원문과 EVM 문서로 확정 후 기입**. 위 값은 작업 가정치이며 논문에 그대로 쓰지 않는다.

### 8.2 이 저장소에서 미리 지켜야 할 것

- `Signer` 인터페이스 경유(§AGENTS.md 5)
- `metrics.json`에 `sig_bytes`, `calldata_bytes`, `verify_gas` 항상 기록
- 온체인/오프체인 검증 전략 분리(`VerificationStrategy`)

---

## 9. 논문 구성 (초안)

1. Introduction — x402 채택 현황, 보험 지급 자동화, 정상 형식의 부당 지급 문제
2. Background & Related Work — x402/EIP-3009, 기존 가드레일(L1–L5), 보험 사기 탐지(L6)
3. Threat Model — §3
4. Business-State Policy Gate — §4, 정책 술어 형식화
5. Experimental Setup — §5 (재현성 강조)
6. Results — BR/FPR/ΔBR, 지연, 사유 분포, 홀드아웃 시드
7. Discussion — 오탐 비용, 데이터 품질 선행조건, 운영 배치
8. Limitations & Threats to Validity
9. Related extension — PQC 병목(후속편 예고)
10. Conclusion

**실패 기록 절(§9 또는 부록):** 가설 기각·예상 밖 결과·폐기한 설계를 날짜와 함께 남긴다(삭제 금지).

**투고 후보(선행연구 기준):** `KSII TIIS`(SCIE·Scopus, 비용 낮음), `IEEE Access`, `Applied Sciences`(MDPI), `ICT Express`. 최종 선택은 M4에서 분량·심사기간·비용으로 결정.

---

## 10. 재현·투고 전 체크리스트

- [ ] `git clone` → `pip install -r requirements.txt` → `forge build` → `forge test` 무오류
- [ ] `python -m simulator.runner --arm A2 --scenario S1 --n 20 --seed 42` 1회 완주
- [x] `ollama list`에서 `qwen2.5:14b` 확인 후 E2E 220건 실행
- [x] `paper/artifacts/e2e_llm_metrics.csv`의 A1/A2 BR·FPR·지연을 원고에 반영
- [x] 독립 혼합형 benchmark에서 정적 무효·업무상태 무효를 분리하고 seed-level 통계를 산출
- [x] 중단 시 `--resume`으로 checkpoint부터 재개하고, `failures.jsonl`을 실험 로그에 보존
- [ ] `results/raw/`에 `config.json`(commit hash 포함) 생성 확인
- [ ] 표·그림이 `make_tables.py` 재실행으로 동일하게 재생성됨(마지막 자리까지)
- [ ] A0 `BR ≈ 0` sanity check 통과
- [ ] 모든 인용의 DOI/arXiv **원문 대조 완료** (`TO-VERIFY` 0건)
- [ ] 2026-10 이후 `x402 + insurance/business state` 신규 문헌 재검색 완료
- [ ] 저자·소속·ORCID·CRediT·funding·competing interests 기입
- [ ] 실데이터·개인정보 미사용 확인(윤리·IRB 불필요 사유 명시)
- [ ] 저장소 공개 여부 결정(private → public 전환 시점)
- [x] Base Sepolia 공개 테스트넷 배포 + A2 통과 정산 5건 실측 → `paper/artifacts/testnet_base_sepolia.json` 커밋 (§10.1)

### 10.1 Base Sepolia 공개 테스트넷 검증 및 재현 절차

로컬 `anvil`(chainId 31337) 측정은 `paper/artifacts/onchain_gas.json`에 있다. 투고용으로 "로컬 EVM을 넘어 **공개 L2 테스트넷에서도 같은 배포·정산 경로가 동작한다**"는 증거를 추가하기 위한 절차를 아래에 고정한다. 이 절차는 사용자가 명시적으로 승인한 테스트 전용 예외이며, 실제 자산·실제 USDC·외부 facilitator는 사용하지 않는다. 실측값은 `paper/artifacts/testnet_base_sepolia.json`에 기록한다.

**대상 네트워크**

| 항목 | 값 |
| --- | --- |
| 네트워크 | Base Sepolia Testnet (공개 테스트넷) |
| `chainId` | `84532` |
| RPC | `https://sepolia.base.org` |
| 탐색기 | `https://sepolia.basescan.org` |
| 통화 | 테스트 ETH (실제 자산 아님) |

**사전 준비**

1. 저장소 루트에서 `cp .env.example .env` 후 `.env`의 `TESTNET_PRIVATE_KEY`에 **테스트 전용 지갑**의 개인키를 넣는다. 실제 자산이 있는 지갑 키는 절대 쓰지 않는다.
2. 그 지갑으로 Base Sepolia Faucet에서 테스트 ETH를 받는다. 배포 2건 + 정산 5건이면 `0.001 ETH` 이하로 충분하다.
3. `.env`가 커밋되지 않는지 확인한다: `.gitignore`의 `.env`·`.env.*`로 제외되고 `!.env.example`만 추적된다(`git check-ignore -v .env .env.example`). 개인키·지갑 주소는 어떤 파일에도 커밋하지 않는다.
4. Foundry 설치 후 `cd contracts && forge build`로 컴파일을 확인한다.

**실행 (배포 + A2 통과 정산 5건)**

```bash
cd contracts
export ANVIL_PRIVATE_KEY=$(grep '^TESTNET_PRIVATE_KEY=' ../.env | cut -d= -f2)
export ETH_RPC_URL=$(grep '^BASE_SEPOLIA_RPC_URL=' ../.env | cut -d= -f2)

forge script script/AnvilSettlement.s.sol:AnvilSettlementScript \
  --rpc-url "$ETH_RPC_URL" --broadcast --slow -vv
```

PowerShell에서는 환경 변수 주입만 바꾼다.

```powershell
cd contracts
$env:ANVIL_PRIVATE_KEY = (((Get-Content ../.env | Select-String '^TESTNET_PRIVATE_KEY=') -split '=',2)[1]).Trim()
$env:ETH_RPC_URL = (((Get-Content ../.env | Select-String '^BASE_SEPOLIA_RPC_URL=') -split '=',2)[1]).Trim()
forge script script/AnvilSettlement.s.sol:AnvilSettlementScript --rpc-url $env:ETH_RPC_URL --broadcast --slow -vv
```

- `contracts/script/AnvilSettlement.s.sol`은 로컬 anvil과 동일한 순서를 그대로 실행한다: `MockUSDC` 배포 → `InsuranceSettlement` 배포(facilitator = 실행 지갑, 건당 한도 5 mUSDC) → 정책 `keccak256("anvil-policy")` 한도 20 mUSDC 설정 → EIP-3009 `transferWithAuthorization` 서명으로 `settle` 5건(A2 게이트가 허용한 정산과 같은 경로).
- 서명자는 스크립트 내부의 공개 상수 테스트 키(`0xA11CE…0001`)이고 토큰은 테스트용 `MockUSDC`다. 공개 테스트넷에서만 쓰는 값이며 실제 자산과 무관하다.
- 브로드캐스트 산출물은 `contracts/broadcast/`(git 제외)에 생성되므로, 커밋할 값은 아래 JSON으로 옮겨 적는다.

**결과 기록**

`paper/artifacts/testnet_base_sepolia.json`에 아래 필드로 기록한다(`policy_id`는 `keccak256("anvil-policy")` 값). 개인키·니모닉은 어떤 필드에도 넣지 않는다.

```json
{
  "network": "base-sepolia",
  "chain_id": 84532,
  "rpc_url": "https://sepolia.base.org",
  "explorer": "https://sepolia.basescan.org",
  "measured_at_utc": "<ISO-8601>",
  "git_commit": "<short hash>",
  "contracts": {
    "mock_usdc": "0x...",
    "insurance_settlement": "0x..."
  },
  "policy_id": "0x...",
  "per_transaction_limit": "5000000",
  "coverage_limit": "20000000",
  "n": 5,
  "transactions": [
    {
      "claim_index": 0,
      "claim_id": "0x...",
      "tx_hash": "0x...",
      "block_number": 0,
      "gas_used": 0,
      "status": "success",
      "basescan_url": "https://sepolia.basescan.org/tx/0x..."
    }
  ],
  "gas_summary": {"min": 0, "p50": 0, "mean": 0, "max": 0},
  "status": "measured on Base Sepolia testnet",
  "note": "테스트 전용 MockUSDC·합성 청구. 실제 자산 이동 없음. 개인키 미기록."
}
```

**원고 반영**

- `paper/draft_en.md`의 온체인 검증 절에 로컬 anvil(`chainId 31337`) 결과 다음으로 테스트넷 5건의 TX 해시와 BaseScan 링크를 인용한다.
- `paper/summary_ko.md`에도 같은 사실을 한 단락 추가한다.

**현재 상태 (2026-12-06):** 실측 완료. 실행 commit `60e6d5a`, `MockUSDC` `0x8859e67894efde66bdd5551527ef79c6234c1b6d`, `InsuranceSettlement` `0xc460b5a0973b69fc5dc56627fe8d2a8b349f9e25`, settle 5건 모두 receipt status `success`이며 TX hash와 BaseScan 링크는 `paper/artifacts/testnet_base_sepolia.json`에 기록했다. receipt gasUsed 요약은 min/p50/mean/max `107182/107194/114026.8/141382`이다(2026-12-15 nearest-rank로 재계산, `CHANGES.md` 참조).

---

## 11. 저자 확인 필요 (Open Questions)

1. **데이터 출처:** 합성 원장만으로 갈지, 실제 약관 조항(예: 실제 상품 약관의 대기기간·면책 조항)을 인용해 시나리오 근거를 강화할지
2. **시나리오 범위:** S1–S4 4종으로 고정할지, "수취인 불일치(계약자 ≠ 수익자)"를 S5로 추가할지 — **결정(2026-12-16, Paul):** S5는 문서 결속(A3, `paper/jisa/s5_experiment_plan.md`)에 쓴다. 수취인 불일치는 S6 후보로 옮기고 이번 개정에서는 다루지 않는다.
3. **성능 목표:** 게이트 지연 목표(10 ms 가설)를 실제 운영 요구수준(보험사 배치 정산 주기)에 맞출지
4. **후속편 분리 시점:** PQC를 별도 논문으로 확정(권장) — 본 저장소에는 훅만 유지
5. **투고 시기:** 순환담보 논문(`E2`) 마무리 후 착수 일정

---

## 부록 A. `TO-VERIFY` 목록 (원문 대조 필요)

| ID | 항목 | 확정 방법 |
| --- | --- | --- |
| TV-1 | L1–L5 문헌 서지·수치 | 원문 PDF/arXiv 대조 |
| TV-2 | x402 스펙 버전·헤더 필드명(`X-PAYMENT`, `X-PAYMENT-RESPONSE`) | x402 공식 스펙 문서 |
| TV-3 | EIP-3009 필드·EIP-712 도메인 구성 | EIP 원문 |
| TV-4 | `ML-DSA-65` 서명·공개키 크기, ECDSA 크기 | NIST FIPS 204 |
| TV-5 | `ecrecover` gas, calldata gas 규칙 | EVM 옐로페이퍼/클라이언트 구현 |
| TV-6 | USDC EIP-3009 지원 범위(체인별) | Circle 문서 |

## 부록 B. 로그·산출물 규격

```
results/raw/<run_id>/
├── config.json      # arm, scenario, n, seed, git_commit, versions, host, start/end ts
├── events.jsonl     # 1줄 = 1요청: request_id, label, decision, reason_code, latency_us, gas, tx_hash
├── metrics.json     # sig_bytes, calldata_bytes, verify_gas (per-request arrays)
└── summary.json     # 혼동행렬, BR, FPR, Wilson CI, 지연 백분위
```

`run_id = <UTC timestamp>-<arm>-<scenario>-s<seed>-<short commit>`
