# CLAUDE.md

이 저장소의 **단일 진실 원천(single source of truth)** 은 [`AGENTS.md`](AGENTS.md)입니다.
Claude 계열 도구는 `AGENTS.md`를 먼저 읽고, 아래 요약은 빠른 참조용입니다(충돌 시 `AGENTS.md` 우선).

## 핵심 규칙 요약

1. **논지:** 수취인·금액이 정상이어도 보험 업무 상태가 무효인 x402 지급 요청은 기존 가드레일(지출 한도·수취인 화이트리스트·프롬프트 인젝션 필터)을 통과한다. 이를 `BusinessStateGuardrail`로 막고 측정한다.
2. **실험군 분리:** `A0` 무방어 / `A1` 정적 가드레일 / `A2` 업무 상태 가드레일 / `A3` 문서 결속 가드레일(A1 → S5 → S1–S4, 변형 `full`·`amount`) — 동일 인터페이스, `--arm` 플래그로만 전환. A2는 A1의 상위집합이고, A3는 A2를 바꾸지 않고 추가한 arm이다.
3. **0원 환경:** Foundry `anvil` + MockUSDC(EIP-3009) + Python x402 시뮬레이터. 메인넷·유료 API·실자금·개인정보 금지.
4. **수치 조작 금지:** 실행하지 않은 값은 `TODO(measure)` / `미실행`. 모든 표·그림은 스크립트 산출물. N≥100, 평균±표준편차·95% CI 보고. **예외:** 결과가 입력과 고정 픽스처에서 산술적으로 결정되는 결정론적 픽스처 결과(예: JISA 원고 Table 9 stale-ledger)는 신뢰구간 대신 결정론적 결과임을 명시한다.
5. **오탐 동시 보고:** 차단율과 함께 정상 청구 오탐률을 항상 보고한다.
6. **재현성:** `results/raw/<run_id>/config.json`에 arm·seed·N·git commit·버전 기록. 커밋 안 된 코드의 수치는 논문에 쓰지 않는다.
7. **PQC 훅:** 서명은 `Signer` 인터페이스로만 접근(`simulator/signing.py`). 후속편에서 `ML-DSA`로 교체해 가스·지연을 측정한다.

## 문서 우선순위

`PLAN.md` (연구 설계) > `AGENTS.md` (작업 규칙) > `README.md` (개요)

## 빠른 명령

```bash
# Foundry
cd contracts && forge build && forge test

# 로컬 체인
anvil --port 8545 --chain-id 31337

# 시뮬레이터 (M2 이후)
python -m simulator.runner --arm A2 --scenario S2 --n 100 --seed 42
```
