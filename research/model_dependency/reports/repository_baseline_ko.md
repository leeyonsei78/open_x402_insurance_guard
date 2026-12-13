# 기존 저장소와 연구 경계

- 작업 착수: `main...origin/main`, `548b65215a1ec14b25582676215b62f5e01b40b1`; 추적·미추적 변경이 없는 상태였다. `origin`은 `https://github.com/leeyonsei78/open_x402_insurance_guard.git`(fetch/push). 기존 동명 브랜치가 없어 `research/x402-model-dependency-v1`을 만들었다.
- 설계의 우선순위는 저장소의 `PLAN.md` → `AGENTS.md` → `README.md`에 따른다. 기존 M3 결정론 실험과 M4 E2E 및 혼합 시험 산출물은 `paper/artifacts/`, 원고는 `paper/draft_en.md`에 있다. 기존 마일스톤에서 이미 측정한 결과와 이번 확장 연구의 파일럿을 분리했다.
- 지급 경로: `simulator/agent.py` → `resource_server.py` → `policy_gate.py` / `business_state.py` / `ledger.py` → `facilitator.py` 및 서명 계층. `models.py`는 wire·요청 타입, `scenario.py`와 `mixed_scenario.py`는 독립 합성 픽스처, `runner.py`는 재현 실행, `boundary.py`는 경쟁상태·원장 freshness 측정이다.
- LLM 경로: `ollama_client.py`가 로컬 추론을 호출하고 `e2e_llm.py`가 후보 추출·공통 후보의 A1/A2 비교와 체크포인트를 연결한다. 새 파일럿은 `mixed_scenario.py`의 합성 원장 픽스처를 재사용한다. 추론 원시 토큰·시간·모델 배치 메타데이터가 필요해 Phase 0/1용 루프백 API 계층을 별도로 두었다.
- 기존 `tests/`는 정책 게이트, 402 및 서명 흐름, HTTP 어댑터, 경계 실험, 혼합 생성기, Ollama/E2E를 검사한다. 기준선 `python -m pytest -q`: 21/21 통과. `forge test --root contracts --offline`: 6/6 통과. 계약 검증 시 외부 RPC는 사용하지 않았다.
- 공개 E2E 로그와 로컬 체크포인트의 과거 재검증 결과는 [`legacy_revalidation_ko.md`](legacy_revalidation_ko.md)와 대응 JSON을 참조한다.
