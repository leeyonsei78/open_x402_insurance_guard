# AGENTS.md — AI 코딩 에이전트 작업 규칙

이 파일은 **Claude Code·Codex CLI 등 이 저장소에서 작업하는 모든 AI 에이전트**가 가장 먼저 읽는 문서입니다.
사람이 읽을 개요는 `README.md`, 연구 설계는 `PLAN.md`에 있으며, **충돌 시 `PLAN.md` > `AGENTS.md` > `README.md`** 순으로 우선합니다.

---

## 0. 프로젝트 한 문장

> **수취인과 금액이 모두 정상이어도, 보험 업무 상태가 무효인 지급 요청은 기존 x402 가드레일을 통과한다.**
> 우리는 그 빈틈을 업무 상태 기반 정책 게이트로 막고, 그 효과를 통제된 실험으로 측정한다.

- 논문 주제: *Business-State-Aware x402 AI Agent Payment Security for Insurance*
- 저자: 이종재 · 저장소: `leeyonsei78/open_x402_insurance_guard` (private)
- 후속편: 동일 시뮬레이터에 PQC(`ML-DSA`) 서명 모듈을 끼워 **서명 크기·EVM 가스 병목**을 실측하는 별도 논문

## 1. 핵심 논지 (Core thesis) — 절대 흔들지 말 것

기존 x402 결제 가드레일의 3대 축:

1. **지출 한도(spend limit)** — 1회·일일·월 누적 상한
2. **수취인 화이트리스트(recipient allowlist)** — 등록된 주소/도메인만
3. **프롬프트 인젝션 필터** — 에이전트 입력 오염 탐지

이 세 가지가 모두 정상 동작해도 **막지 못하는** 보험 업무 상태 오류 4종이 본 논문의 공격/실패 시나리오다.

| ID | 시나리오 | 정상처럼 보이는 이유 | 실제로는 |
| --- | --- | --- | --- |
| **S1** | 실효·해지·실효유예 계약에 대한 보험금 지급 | 수취인=계약자, 금액=한도 내 | 지급 의무 자체가 없음 |
| **S2** | 중복 사고 청구(동일 사고·동일 영수증 재청구) | 금액·수취인 모두 정상 | 이미 지급 완료된 건 |
| **S3** | 대기기간(waiting period)·면책기간·보장 제외 항목 위반 | 약관상 지급 불가 사유가 데이터에만 존재 | 지급 부적격 |
| **S4** | 누적 지급한도/보장 한도 초과 | 건별 금액은 한도 이내 | 총액이 계약 한도 초과 |

**차별점:** 기존 연구(2026년 x402 보안 문헌: *Five Attacks on x402*, `x402-spend-guard`, *AgentBank*, *x402 Agent Safety Bench* 등)는 대부분 **프로토콜·에이전트 권한·프롬프트 오염** 계층을 다룬다. 본 연구는 **도메인 업무 상태(보험 계약·사고·청구 원장)** 를 결제 승인 경로에 넣어, "정상 형식의 부당 지급"을 다룬다는 점에서 다르다. (선행연구 귀속·수치는 `PLAN.md` §2의 `TO-VERIFY` 표기를 실제 문헌으로 확정할 것.)

## 2. 실험군 (Arms) — 코드에서 반드시 분리

| Arm | 구성 | 구현 위치(예정) |
| --- | --- | --- |
| `A0` | 무방어: 402 요청을 서명 검증 후 그대로 정산 | `simulator/policy_gate.py`의 `NoGuardrail` |
| `A1` | 정적 가드레일: 금액 한도 + 수취인 화이트리스트 + 인젝션 필터 | `simulator/policy_gate.py`의 `StaticGuardrail` |
| `A2` | 업무 상태 가드레일: A1 + `BusinessStateValidator` | `simulator/policy_gate.py`의 `BusinessStateGuardrail` |
| `A3` | 문서 결속 가드레일: A1 → S5(`DocumentBindingValidator`) → S1–S4. 변형 `full`(6개 필드, 주 분석)·`amount`(금액만, 비교) | `simulator/policy_gate.py`의 `DocumentBindingGuardrail` |

규칙:

- **모든 Arm은 동일한 인터페이스**(`evaluate(request, state) -> Decision`)를 구현한다. 실험 러너는 `--arm`만 바꾼다.
- A2가 A1의 부분집합이 되도록 구현해, **차단율 차이가 곧 업무 상태 검증의 기여분**이 되게 한다.
- A3는 A2를 바꾸지 않고 따로 추가한 arm이다(2026-12-16, JISA 개정 R2·M2 대응). 이미 보고한 A0–A2 결과는 그대로 두며, A3 결과는 사후 적합성 검증과 한계 분석으로만 보고한다(`paper/jisa/s5_experiment_plan.md`).
- Arm별 분기 코드가 시나리오 생성·측정 코드에 스며들면 안 된다(교란 방지).
- **A2·A3에 규칙을 추가할 때는 반드시 `PLAN.md` §5의 시나리오 ID(S1–S4, A3의 S5 문서 결속)와 매핑**하고, 매핑 없는 규칙은 넣지 않는다(오탐 원인 추적 불가).

## 3. 0원·재현 가능 로컬 환경 (Zero-cost reproducible environment)

| 계층 | 도구 | 규칙 |
| --- | --- | --- |
| 체인 | Foundry `anvil` (로컬) | 원칙적으로 메인넷·테스트넷 RPC 호출 금지. 단, `PLAN.md` §10.1의 사용자 승인 Base Sepolia 검증 절차는 테스트 전용 지갑·MockUSDC·합성 청구에 한해 예외 |
| 토큰 | `MockUSDC` (EIP-3009 `transferWithAuthorization`, EIP-712 도메인 분리) | 실제 USDC 주소 하드코딩 금지 |
| 프로토콜 | Python x402: 클라이언트 → `402 Payment Required` → 서명 재요청 → facilitator 검증 | 외부 facilitator·유료 API 호출 금지 |
| 서명 | `eth_account` EIP-712 (후속편에서 `ML-DSA`로 교체 가능하게) | 서명 계층은 **교체 가능한 인터페이스**로 |
| 데이터 | 합성 보험 원장(JSON/YAML) | 실 고객·실 계약·개인정보 사용 금지 |

- 모든 의존성은 `requirements.txt`(또는 `pyproject.toml`)에 **버전 고정**으로 기록한다.
- 시드는 CLI 인자(`--seed`)로 받고, 기본값을 코드에 상수로 박아 두되 로그에 항상 출력한다.
- 실행 1회 = `results/raw/<run_id>/`에 `config.json`(arm, seed, N, git commit, python/forge 버전, 타임스탬프) + `events.jsonl` + `summary.json`을 남긴다.
- `anvil`은 실험 러너가 직접 기동·종료하고, 포트·chain-id를 고정한다(예: `--port 8545 --chain-id 31337`).
- **Base Sepolia 예외:** `PLAN.md` §10.1에 명시된 경우에만 사용자가 명시적으로 승인한 테스트 전용 지갑으로 공개 테스트넷 배포·정산을 수행할 수 있다. 개인키·지갑 주소는 커밋하지 않으며, 실제 자산·실제 USDC·외부 facilitator는 사용하지 않는다.

## 4. 실험 규율 (Experimental discipline) — 이 저장소에서 가장 중요한 규칙

1. **수치를 만들지 않는다.** 실행하지 않은 결과, 추정치, "그럴듯한" 표를 문서·코드·커밋에 넣지 않는다. 값이 없으면 `TODO(measure)` 또는 `미실행`으로 둔다.
2. **모든 표·그림은 스크립트 산출물**이어야 한다(`paper/`의 표는 `simulator/` 또는 `paper/scripts/`가 생성). 손으로 채운 표는 금지.
3. **N회 반복 + 분산 보고.** 단일 실행 값을 보고하지 않는다. 최소 `N=100`(시나리오별), 보고는 평균·표준편차·95% CI. **예외:** 결과가 입력과 고정 픽스처에서 산술적으로 결정되는 결정론적 픽스처 결과(예: JISA 원고 Table 9 stale-ledger)는 신뢰구간 대신 결정론적 결과임을 명시한다.
4. **오탐(false positive)을 반드시 함께 보고한다.** 차단율만 높이는 A2는 의미가 없다. 정상 청구 대조군(valid claims)을 항상 같은 비율로 섞는다.
5. **지연 측정은 워밍업 후 측정**하고, 측정 구간(정책 게이트만 / 체인 정산 포함)을 분리해 기록한다.
6. **재현성:** 임의 결과는 `git commit` 해시와 함께 기록한다. 커밋되지 않은 코드로 낸 수치는 논문에 쓰지 않는다.
7. **실패도 기록한다.** 가설이 기각되면(`A2`가 특정 시나리오에서 차단하지 못함 등) 삭제하지 않고 `PLAN.md` §9 또는 `paper/`의 실패 기록 절에 남긴다.
8. **하드웨어 명시:** 측정 결과에는 CPU·RAM·OS·Python/Forge 버전을 붙인다(집 PC vs 노트북 혼용 금지).

## 5. PQC 확장 훅 (Follow-up paper hook)

후속편에서 `ML-DSA`(NIST FIPS 204) 서명을 얹을 때 **시뮬레이터를 다시 쓰지 않도록** 아래 경계를 지킨다.

```python
# simulator/signing.py (M1에서 정의)
class Signer(Protocol):
    def sign(self, typed_data: dict) -> bytes: ...
    def recover(self, typed_data: dict, signature: bytes) -> str: ...
    @property
    def scheme(self) -> str: ...      # "eip712-secp256k1" | "ml-dsa-65"
```

- 결제 요청 생성·검증 코드는 `Signer` 인터페이스만 의존한다. `eth_account`를 직접 import하는 곳은 `secp256k1_signer.py` 하나로 제한.
- 서명 바이트 크기, calldata 크기, 검증 gas, HTTP 헤더 크기를 **항상 계측 가능하게** 남긴다(`metrics.json`에 `sig_bytes`, `calldata_bytes`, `verify_gas`).
- EVM 온체인 검증 경로와 오프체인 검증 경로를 **교체 가능한 전략(strategy)** 으로 분리한다.

## 6. 코드 규칙 (Conventions)

- Python 3.11+, `ruff` + `black` 기본 포맷, 타입 힌트 필수(공개 함수).
- Solidity 0.8.24+, Foundry 포맷(`forge fmt`), `contracts/src/`에 소스, `contracts/test/`에 테스트.
- 커밋 메시지: `M1: add MockUSDC with EIP-3009 transferWithAuthorization` 처럼 **마일스톤 접두어**.
- 브랜치: `main`은 항상 실행 가능 상태 유지. 실험 코드는 `exp/<주제>` 브랜치 후 PR.
- 비밀키·니모닉·RPC 키 커밋 금지. Anvil 기본 키만 사용.
- 문서는 한국어 우선, 코드 식별자·주석은 영어 허용. 논문 원고는 영어/한국어 별도 파일.

## 7. 금지 사항 (Do not)

- 실제 보험사·금융기관 시스템, 실계정, 고객 개인정보, 실자금 사용
- 메인넷/테스트넷 배포, 유료 API·클라우드 GPU 사용
- 제3자 시스템을 향한 공격 코드 작성·실행 (모든 시나리오는 이 저장소의 로컬 테스트베드 한정)
- 근거 없는 인용·DOI·arXiv 번호 창작 (`TO-VERIFY`로 남기고 실제 조회로 확정)
- 측정하지 않은 수치를 README·PLAN·논문·커밋 메시지에 기입

## 8. 작업 시작 체크리스트

- [ ] `README.md` → `PLAN.md` → 이 파일 순으로 읽었다
- [ ] 지금 진행할 마일스톤(M0–M4)을 확인했다
- [ ] 손댈 파일이 어느 Arm/계층에 속하는지 안다
- [ ] 실행 결과를 어디에(`results/raw/<run_id>/`) 남길지 안다
- [ ] 수치를 새로 쓴다면 그 값의 출처(스크립트·실행 로그)를 함께 남겼다

## 9. 참고

- x402 스펙: HTTP 402 + 결제 요구 헤더 + EIP-3009 `transferWithAuthorization`(USDC) + facilitator 검증 모델
- EIP-3009 / EIP-712: 서명 기반 이체 승인 표준
- NIST FIPS 204: ML-DSA (후속편)
- 문헌 목록 초안과 `TO-VERIFY` 항목: `PLAN.md` §2
