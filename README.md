# open_x402_insurance_guard

**Business-State-Aware x402 AI Agent Payment Security for Insurance**
보험 업무 상태 기반 x402 AI 에이전트 결제 보안 — 재현 가능한 0원 로컬 실험 저장소

[![status](https://img.shields.io/badge/status-Submitted%20to%20JISA-brightgreen)](#-현재-상태)
[![cost](https://img.shields.io/badge/experiment%20cost-0%20KRW-brightgreen)](#-0원-로컬-테스트베드)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25375255.svg)](https://doi.org/10.5281/zenodo.25375255)
[![visibility](https://img.shields.io/badge/repo-public-brightgreen)](#)

> **한 줄 요지** — x402 결제 가드레일은 *누구에게 얼마를* 보내는지는 잘 막지만,
> *그 지급이 보험 업무상 정당한지*(실효·해지 계약, 중복 청구, 대기기간/면책, 누적 지급한도)는
> 막지 못한다. 본 연구는 그 빈틈을 **업무 상태 기반 정책 게이트(Business-State Policy Gate)** 로
> 메우고, 3개 기준선을 통제된 조건에서 비교 측정한다.

---

## 1. 연구 개요 (Overview)

| 항목 | 내용 |
| --- | --- |
| 주제 | 보험 업무 상태 기반(Business-State-Aware) x402 AI 에이전트 결제 보안 |
| 문제 | 수취인·금액이 모두 정상이어도 업무 상태가 무효인 지급 요청은 기존 가드레일을 통과한다 |
| 방법 | Foundry(Anvil/Forge) + Python으로 x402 HTTP 402 결제 흐름과 보험 업무 상태를 모사하고, 3개 실험군을 비교 |
| 지표 | 무효 청구 차단율(Block Rate), 정상 청구 오탐률(False Positive Rate), 지연 오버헤드(Latency) |
| 비용 | 외부 데이터·유료 API·실자금 없이 **0원** (로컬 EVM + 표준 라이브러리) |
| 후속편 | x402 초소액 결제에서의 **PQC(`ML-DSA`) 서명 크기·EVM 가스 병목** 실측 (모듈 교체로 연결) |
| 투고 현황 | 2026-12-18 *Journal of Information Security and Applications* (JISA, Elsevier · Subscription $0) 투고 완료 (`28f1a4fc-32c1-45a6-8f50-8a5921eecf44`) |
| 아카이브 | Zenodo DOI [`10.5281/zenodo.25375255`](https://doi.org/10.5281/zenodo.25375255) · Release [`x402-guard-v1.0`](https://github.com/leeyonsei78/open_x402_insurance_guard/releases/tag/x402-guard-v1.0) |

전체 연구 설계는 **[`PLAN.md`](PLAN.md)**, AI 코딩 에이전트용 작업 규칙은 **[`AGENTS.md`](AGENTS.md)** 를 참고.

## 2. 디렉터리 구조 (Layout)

```
open_x402_insurance_guard/
├── README.md          # 이 문서: 개요 · 실행법
├── PLAN.md            # 연구 설계서 (RQ, 위협모형, 아키텍처, 실험 프로토콜, PQC 확장)
├── AGENTS.md          # AI 코딩 에이전트 작업 규칙
├── CLAUDE.md          # Claude 계열 도구용 진입점 (→ AGENTS.md)
├── paper/             # 논문 원고 (Markdown/LaTeX), 그림, 참고문헌
├── contracts/         # Foundry 프로젝트: MockUSDC(EIP-3009), 보험 정산 컨트랙트
├── simulator/         # Python: x402 흐름·업무 상태 검증기·결정론/LLM 실험 러너
└── tests/             # 시나리오·단위 테스트, 회귀 픽스처
```

| 경로 | 역할 | 채울 시점 |
| --- | --- | --- |
| `paper/` | 원고(`main.md`), 표·그림 생성 스크립트, `references.bib` | M3 이후 수치가 확정될 때 |
| `contracts/` | `MockUSDC.sol`(EIP-3009 `transferWithAuthorization`), `InsuranceSettlement.sol` | M1 |
| `simulator/` | `agent.py`, `resource_server.py`, `facilitator.py`, `policy_gate.py`, `business_state.py`, `runner.py`, `ollama_client.py`, `e2e_llm.py` | M1–M4 |
| `tests/` | 4개 공격 시나리오 + 정상 대조군, 결정론적 시드 픽스처 | M2 |

> M0 저장소 뼈대와 M1 온체인 소스, M2 시뮬레이터 핵심 경로를 구현 중입니다. 실험 결과 원본은
> `.gitignore` 정책에 따라 로컬에서만 생성하며, 실행하지 않은 수치는 문서에 기입하지 않습니다.

## 3. 0원 로컬 테스트베드 (Zero-cost testbed)

실자금·실계정·개인정보를 **일절 사용하지 않습니다.** 모든 결제는 로컬 Anvil 체인의 Mock USDC로만 이루어집니다.

| 구성요소 | 도구 | 대체하는 실제 대상 | 비용 |
| --- | --- | --- | --- |
| 결제 체인 | Foundry `anvil` (로컬 EVM) | Base/Ethereum 메인넷 | 0원 |
| 결제 토큰 | `MockUSDC` + EIP-3009 `transferWithAuthorization` | 실제 USDC | 0원 |
| 결제 프로토콜 | Python `http.server`/`FastAPI` 기반 402 왕복 | x402 facilitator 네트워크 | 0원 |
| 업무 상태 | JSON/YAML로 정의한 합성 계약·사고·청구 원장 | 보험사 코어 시스템 | 0원 |
| 서명 | `eth_account`(EIP-712) → 후속편에서 `liboqs`/`ML-DSA` | 지갑 서명 | 0원 |

**전제 설치:** Python 3.11+, [Foundry](https://book.getfoundry.sh/getting-started/installation) (`forge`, `anvil`, `cast`), Node.js는 선택.

## 4. 빠른 시작 (Quickstart)

집 PC(Windows PowerShell)에서:

```powershell
git clone https://github.com/leeyonsei78/open_x402_insurance_guard.git
cd open_x402_insurance_guard
```

> `AGENTS.md`를 읽지 않는 도구라면 세션 첫 메시지에 `AGENTS.md와 PLAN.md를 읽고 시작하라`를 붙이세요.

원고 수치의 재계산 방법과 스크립트 목록은
[`scripts/verify/README.md`](scripts/verify/README.md)에 있습니다(JISA 원고 기준).

### 로컬 Ollama E2E 실험

Ollama를 설치하고 모델을 준비한 뒤, 루프백 API만 사용한다.

```powershell
ollama pull qwen2.5:14b
python -m simulator.e2e_llm --model qwen2.5:14b `
  --valid-cases 100 --invalid-per-scenario 30 `
  --llm-workers 2 `
  --checkpoint-dir results/raw/e2e_llm_checkpoint `
  --output-dir paper/artifacts --progress
```

이 명령은 합성 비정형 청구서 220건(정상 100건, S1–S4 각 30건)을
모델에 한 건씩 전달한다. S1–S4 중 일부에는 정적 필터 정규식에 걸리지
않는 간접 프롬프트 인젝션을 삽입한다. 모델 추출은 문서당 한 번만 수행하고
같은 추출 결과를 A1과 A2에 재사용한다. 최종 업무상태 판정은 Ollama가
아니라 결정론적 게이트가 담당한다. 비정상 JSON 응답은 최대 2회 재요청하며
재시도 횟수와 누적 모델 지연을 metrics/events에 남긴다. 중단 후에는 같은
커밋·설정으로 `--resume`을 붙여 완료된 문서부터 재개할 수 있다.

주요 산출물은 [`paper/artifacts/e2e_llm_metrics.csv`](paper/artifacts/e2e_llm_metrics.csv),
[`e2e_llm_events.jsonl`](paper/artifacts/e2e_llm_events.jsonl),
[`e2e_llm_manifest.json`](paper/artifacts/e2e_llm_manifest.json) 및
[`e2e_llm_experiment_log.md`](paper/artifacts/e2e_llm_experiment_log.md)이며,
추가 검증 결과는 [`e2e_llm_clean_run_metrics.csv`](paper/artifacts/e2e_llm_clean_run_metrics.csv)와
[`e2e_llm_stress_metrics.csv`](paper/artifacts/e2e_llm_stress_metrics.csv)에
분리되어 있다. Base Sepolia 검증 결과는
[`testnet_base_sepolia.json`](paper/artifacts/testnet_base_sepolia.json)에 기록한다.
A1/A2 비교의 독립 검증 결과는
[`mixed_independent_summary.json`](paper/artifacts/mixed_independent_summary.json),
seed별 지표는
[`mixed_independent_seed_metrics.csv`](paper/artifacts/mixed_independent_seed_metrics.csv)에
기록한다.
실제 실행 전에는 원고에 수치를 추가하지 않는다. Ollama가 실행 중이지 않으면
`http://127.0.0.1:11434`를 확인하고, 호출 timeout 기본값은 1,800초(30분)다.
더 긴 추론에는 `--timeout-s 3600`처럼 늘릴 수 있다. 네트워크 모델이나 외부
facilitator는 사용하지 않는다.

## 5. 실험군 (Arms)

| Arm | 이름 | 방어 내용 | 기대 |
| --- | --- | --- | --- |
| **A0** | No Guardrail | 아무 검증 없이 402 요청 수락 | 무효 청구 100% 통과(기준선) |
| **A1** | Static Spend & Allowlist Guardrail | 금액 한도 + 수취인 화이트리스트 + 프롬프트 인젝션 필터 | 무효 청구 대부분 통과 (본 논문의 핵심 반증 대상) |
| **A2** | Business-State-Aware Guardrail | A1 + 계약 상태·사고 이력·대기기간/면책·누적 한도 검증 | 무효 청구 차단, 정상 청구 오탐 최소 |

세 Arm은 **동일한 시나리오·동일한 시드·동일한 하드웨어**에서 실행하며, 코드 경로만 다르게 유지합니다(`--arm A0|A1|A2`).

## 6. 현재 상태 (Status)

- [x] 저장소 생성 및 뼈대(`README`, `PLAN`, `AGENTS`, `CLAUDE`, 4개 디렉터리)
- [x] M1 구현 — `MockUSDC`(EIP-3009)·`InsuranceSettlement`·Foundry 테스트 소스
- [x] M2 핵심 구현 — Python 402 왕복·합성 원장·A0/A1/A2 가드레일·결정 로그 러너
- [x] M1 종료 검증 — Foundry `forge test` 통과 및 로컬 Anvil 정산 artifact 확인
- [x] M3 — 4개 시나리오 × N회 반복 실측, 표·그림 생성
- [x] M4 — 로컬 Ollama E2E 에이전트 실험 및 원고 초고(`paper/draft_en.md`) 반영
- [x] JISA 투고 — 2026-12-18 *Journal of Information Security and Applications* (JISA, Subscription $0) 투고 완료 (`28f1a4fc-32c1-45a6-8f50-8a5921eecf44`) · Zenodo DOI(`10.5281/zenodo.25375255`) 반영 완료
- [ ] 후속편 — PQC(`ML-DSA`) 서명 모듈 교체, 가스·지연 병목 측정

## 7. English summary

This repository hosts a reproducible, zero-cost testbed for **business-state-aware payment
authorization of x402 AI agents in insurance**. Existing x402 guardrails enforce *spend limits,
recipient allowlists, and prompt-injection filtering*; they do not detect that a payment request,
while well-formed and correctly addressed, is **invalid with respect to insurance business state**
(lapsed or cancelled policy, duplicate claim, waiting/exclusion period, cumulative coverage limit).
We implement the x402 HTTP 402 round trip and EIP-3009 settlement locally with Foundry + Python and
compare three arms — no guardrail, static spend/allowlist guardrail, and business-state-aware
guardrail — on block rate, false-positive rate, and latency overhead. A follow-up study replaces the
ECDSA signer with an `ML-DSA` module to measure signature-size and EVM gas bottlenecks for
micropayments.

## 8. 인용·라이선스 (Citation & License)

- 라이선스: 미정 (공개 저장소, 라이선스 추후 확정)
- 아카이브 인용: `10.5281/zenodo.25375255` (`x402-guard-v1.0`)

## 9. 주의 (Safety)

- 실제 보험사 시스템, 실계정, 고객 개인정보, 실자금을 **사용하지 않습니다.** 모든 데이터는 합성(synthetic)입니다.
- 본 저장소의 공격 시나리오는 **자체 테스트베드에 대한 방어 검증** 목적이며, 제3자 시스템을 향한 사용을 금합니다.
