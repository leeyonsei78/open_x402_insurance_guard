# 검증된 참고문헌 (references_verified.md)

대상 원고: *Business-State-Aware x402 AI Agent Payment Security for Insurance* (`paper/draft_en.md`)
작성일: 2026-12-05 · 작성: 폴리(백그라운드 조사)

## 이 파일의 규칙

- [1]–[29] **29편 전부**를 2026-12-05에 `web_search` / `web_fetch`로 원문(또는 원문 페이지)을 열어 존재와 서지 정보를 확인했다. 기억이나 추측으로 저자·연도·제목·식별자를 채운 항목은 없다.
- [30]–[33]은 2026-12-16에 추가했다. PDF를 내려받아 해당 쪽을 직접 열어 확인했고, 문서에서 확인하지 못한 서지 정보는 `[VERIFY]`로 남겼다.
- 각 항목의 `검증` 줄에 실제로 연 URL을 적었다. 같은 날 재확인할 수 있다.
- `종류` 표기: `[표준]` 국제표준·EIP/ERC, `[스펙]` 프로토콜 규격 문서, `[동료심사]` 학회/저널 게재, `[프리프린트]` arXiv만 있는 상태, `[소프트웨어]` 공개 저장소, `[벤치마크]` 산업 벤치마크, `[보고서]` 연구기관 보고서.
- SCIE 투고본에서 인용할 때는 `[프리프린트]`·`[소프트웨어]`·`[벤치마크]` 항목을 "선행 구현/실무 자료"로만 쓰고, 이론적 주장의 근거로 쓰지 않는다.
- 원고는 아직 Related Work 절이 없다. 아래 `인용 위치`는 현행 `draft_en.md`의 절 번호(§1–§9)와, PLAN.md가 예정한 "§2 Background & Related Work" 신설을 함께 가리킨다.

## 카테고리별 분포

| # | 카테고리 | 편수 | 번호 |
|---|---|---:|---|
| A | HTTP 402 및 웹 시맨틱 표준 | 3 | [1]–[3] |
| B | 에이전트 결제 프로토콜 스펙 (AP2·ACP·MPP) | 3 | [4]–[6] |
| C | x402 프로토콜 보안 분석 | 2 | [7]–[8] |
| D | 교차계층·구성적 보안 및 가장 근접한 경쟁 연구 | 3 | [9]–[11] |
| E | 가드레일·정책 게이트 구현과 지불 안전 벤치마크 | 5 | [12]–[16] |
| F | 프롬프트 인젝션·도구 오용 (공격면) | 4 | [17]–[20] |
| G | 스마트컨트랙트 접근제어·동시성(TOCTOU) | 4 | [21]–[24] |
| H | 보험 청구 심사·인슈어테크 검증 | 3 | [25]–[27] |
| I | 정산 서명 표준 (EIP-712/ERC-3009) | 2 | [28]–[29] |
| J | 보험 청구 처리 규범·손해사정 실무 (2026-12-16 추가) | 4 | [30]–[33] |
| | **합계** | **33** | |

---

## A. HTTP 402 및 웹 시맨틱 표준

### [1] HTTP Semantics (RFC 9110)
- **서지**: Fielding, R. (Ed.), Nottingham, M. (Ed.), & Reschke, J. (Ed.). (2022, June). *RFC 9110: HTTP Semantics* (STD 97). Internet Engineering Task Force.
- **종류**: [표준]
- **URL**: https://www.rfc-editor.org/rfc/rfc9110.html
- **검증**: rfc-editor.org/info/rfc9110 및 본문 §15.5.3 확인 — `402 (Payment Required)`는 "reserved for future use" 한 문장으로만 정의되어 있고, 결제의 의미·정당성·검증 주체를 규정하지 않는다.
- **본 논문과의 비교/인용 위치**: §2.1 x402 결제 경로의 출발점. "표준이 비워 둔 402를 x402가 실제 핸드셰이크로 되살렸고, 표준 계층에는 '무엇이 정당한 지불인가'를 판정하는 의미론이 없다"는 본 논문의 문제 설정을 뒷받침한다.

### [2] HTTP Caching (RFC 9111)
- **서지**: Fielding, R. (Ed.), Nottingham, M. (Ed.), & Reschke, J. (Ed.). (2022, June). *RFC 9111: HTTP Caching* (STD 98). Internet Engineering Task Force.
- **종류**: [표준]
- **URL**: https://www.rfc-editor.org/rfc/rfc9111.html
- **검증**: rfc-editor.org/info/rfc9111 확인(제목·STD 98·RFC 7234 대체). 결제 게이트 응답이 중간 캐시에 남을 수 있다는 전제는 [7]의 Attack III와 함께 읽어야 한다.
- **본 논문과의 비교/인용 위치**: §2.1 및 §7 한계. 본 논문은 캐시 계층을 실험하지 않으므로, "지불 게이트 응답은 `Cache-Control: no-store`/`private`가 필요하며 이 계층은 범위 밖"이라고 밝히는 자리에 인용한다.

### [3] x402 Specification v2
- **서지**: x402 Foundation. *x402 Specification v2* (`specs/x402-specification-v2.md`). GitHub. https://github.com/x402-foundation/x402 (저장소 생성 2025-02-21; 확인 2026-12-05)
- **종류**: [스펙]
- **URL**: https://github.com/x402-foundation/x402/blob/main/specs/x402-specification-v2.md
- **검증**: `specs/` 목록에서 `x402-specification-v1.md`·`x402-specification-v2.md` 존재 확인. 저장소 README에서 용어(`resource server`, `client`, `facilitator`)와 흐름(`402` + `PAYMENT-REQUIRED` → `PAYMENT-SIGNATURE` → verify → settle → `200 OK`), 결제 scheme(`exact`, `upto`, `batch-settlement`) 확인.
- **본 논문과의 비교/인용 위치**: §2.1 x402-shaped 경로와 §4.2 정산 경로의 1차 대조 문헌. PLAN.md의 `TO-VERIFY: x402 spec version` 항목은 **v2**로 확정하고, 본 논문이 헤더·필드명을 단순화한 부분은 "x402-shaped"라고 명시적으로 낮춰 쓰는 근거로 삼는다.

## B. 에이전트 결제 프로토콜 스펙

### [4] Agentic Payment Protocol (AP2) v0.2
- **서지**: Google. *Agentic Payment Protocol (AP2), v0.2* — Specification. https://ap2-protocol.org/ap2/specification/ (v0.2 문서. 게시일 미표기, 확인 2026-12-05)
- **종류**: [스펙]
- **URL**: https://ap2-protocol.org/ap2/specification/ · 구현: https://github.com/google-agentic-commerce/AP2
- **검증**: 문서 제목 "Agentic Payment Protocol (v0.2)" 및 역할 5종(Shopping Agent, Credential Provider, Merchant, Merchant Payment Processor, Trusted Surface), Checkout Mandate·Payment Mandate·Receipt, Human Present/Not Present 두 모드 확인. (구명칭 "Agent Payments Protocol"도 병기되어 있다.)
- **본 논문과의 비교/인용 위치**: §2 Related Work. AP2는 *위임 권한*을 서명 mandate로 묶는 계층이고, 본 논문은 mandate 검증이 통과한 뒤에도 남는 *보험 업무 상태* 위반(S1–S4)을 다룬다. 계층이 다르며 대체 관계가 아님을 밝히는 인용.

### [5] Agentic Commerce Protocol (ACP)
- **서지**: OpenAI & Stripe. (2026). *Agentic Commerce Protocol (ACP)*, spec `2026-04-17` (beta). https://github.com/agentic-commerce-protocol/agentic-commerce-protocol
- **종류**: [스펙]
- **URL**: https://github.com/agentic-commerce-protocol/agentic-commerce-protocol · https://www.agenticcommerce.dev/
- **검증**: 저장소 README에서 "maintained by **OpenAI** and **Stripe**", 상태 `beta`, 최신 스펙 폴더 `spec/2026-04-17/` 확인. Checkout API(`POST /checkout_sessions`, `.../complete`, Shared Payment Token)와 `402 Payment Required` 응답 정의 확인.
- **본 논문과의 비교/인용 위치**: §2 Related Work. ACP는 상거래(체크아웃 세션) 계층이며 결제 자체의 정당성 판단을 하지 않는다. 본 논문의 게이트가 그 아래/옆에서 무엇을 보완하는지 위치를 잡는 인용.

### [6] The "Payment" HTTP Authentication Scheme (MPP core)
- **서지**: Ryan, B., Moxey, J., Meagher, T., Weinstein, J., & Kaliski, S. (2026, September 9). *The "Payment" HTTP Authentication Scheme* (Internet-Draft `draft-httpauth-payment-01`, Standards Track, 만료 2027-03-13). IETF. — Machine Payments Protocol(MPP)의 규범 코어. https://github.com/tempoxyz/mpp-specs
- **종류**: [스펙] (개인 제출 Internet-Draft, IETF 승인 아님)
- **URL**: https://datatracker.ietf.org/doc/html/draft-httpauth-payment-01
- **검증**: datatracker 문서 HTML에서 제목·저자 5인·게시일 2026-09-09·만료 2027-03-13 확인. `WWW-Authenticate: Payment` 챌린지 / `Authorization: Payment` 크리덴셜 / `Payment-Receipt`, 402·401·403 구분, replay 방지·멱등성·금액 검증 요구사항 확인.
- **본 논문과의 비교/인용 위치**: §2 Related Work. MPP는 인증 스킴 형태로 402를 표준화하며 *클라이언트가 지불 전에 금액·수취인·통화를 검증*하라고 요구하지만([6] §Security considerations), 이는 정적 금액·수취인 검사에 해당하고 보험 업무 상태 술어는 포함하지 않는다 — 본 논문 A1과 A2의 간극을 스펙 수준에서 확인시켜 주는 인용.

## C. x402 프로토콜 보안 분석

### [7] Five Attacks on x402 Agentic Payment Protocol
- **서지**: Li, Z. (Ohio State University), Wang, Q. (CSIRO), & Wang, Z. (University of Manchester). (2026). *Five Attacks on x402 Agentic Payment Protocol*. arXiv:2605.11781 [cs.CR]. (v1 2026-05-12)
- **종류**: [프리프린트]
- **URL**: https://arxiv.org/abs/2605.11781
- **검증**: arXiv abs·HTML 본문 확인. 5개 공격(I-A revert-grant, I-B settlement preemption, II replay/idempotency, III header/proxy confusion·cache leakage, IV server selection), 48개 구성 25,000+ 요청, 3개 SDK·4개 라이브 엔드포인트 감사, 완화책 M1–M6 확인.
- **본 논문과의 비교/인용 위치**: §2 Related Work 및 §6 Discussion의 1차 대조. 이 논문은 **프로토콜·구현 계층**의 결함(특히 M3 "single-use grants + resource binding", M4 two-phase settlement)을 다루고, 본 논문은 그 위 **응용 계층의 업무 상태 정당성**을 다룬다. 특히 본 논문 §5.4의 원자적 예약 경계는 이 논문의 M3와 같은 방향의 요구를 보험 도메인에서 실측한 것으로 서술한다(중복 주장이 아니라 보완임을 명시).

### [8] A Formal Analysis of Agent Payment Protocols
- **서지**: Jiang, K., Yu, M., Chang, Y., Jangid, M. K., Niu, J., Wang, C., & Zhang, Y. (2026). *A Formal Analysis of Agent Payment Protocols*. arXiv:2609.00060. (2026-08-30)
- **종류**: [프리프린트]
- **URL**: https://arxiv.org/abs/2609.00060
- **검증**: arXiv abs·서론 확인. x402·MPP·ACP·AP2 4종을 Tamarin으로 형식화, 18개 보안 원칙, 86개 검증 케이스, 46개 기존/교정 케이스 재현 + 40개 신규 findings, x402 신규 findings 3개 구현체 평가 확인.
- **본 논문과의 비교/인용 위치**: §2 Related Work. 프로토콜 단계 간 결합 누락("locally valid, globally inconsistent")을 형식적으로 보인 연구로, 본 논문의 문제의식(수취인·금액이 정상이어도 지불이 부당할 수 있다)과 같은 계열이지만 **프로토콜 술어 안에서** 다룬다. 본 논문은 프로토콜 외부의 도메인 상태(정책·청구·대기기간·누적보장)를 술어로 추가한다는 차이를 명시할 것.

## D. 교차계층·구성적 보안 및 가장 근접한 경쟁 연구

### [9] Compositional Security for Blockchain-Based Agentic Commerce (CLB-ACEL)
- **서지**: Al Amin, M., Rabbi, M. F., Jaif, H. R., & Reno, S. (2026). Compositional Security for Blockchain-Based Agentic Commerce: Cross-Layer Binding, Predicate-Constrained Settlement, and Evidence-Linked Verification in AI-Agent Payments. *Engineering Reports* (Wiley). Published 2026-09-01. DOI: 10.1002/eng2.71062
- **종류**: [동료심사] (오픈액세스)
- **URL**: https://doi.org/10.1002/eng2.71062
- **검증**: DOI 랜딩(Crossref 메타데이터)에서 제목·저자 4인·소속(Ahsanullah University of Science and Technology)·게재일 2026-09-01 확인. 초록에서 ERC-8004(identity)+AP2(mandate)+x402(settlement) 결합, 단일 EIP-712 커밋, Mode A(인간 승인 장바구니)/Mode B(위임 지출 술어), 결정론적 LLM-free 검증기 17규칙, 10개 공격+5개 위임 술어 시나리오, 가드 경로 약 50,000 gas 확인.
- **본 논문과의 비교/인용 위치**: **가장 근접한 경쟁 연구이므로 §2와 §6에서 반드시 명시적으로 구분해야 한다.** 공통점: 결정론적·LLM-free 검증기, 지불 전 차단, EIP-712 결합. 차이: CLB-ACEL의 위임 술어는 *금액·수취인·장바구니* 수준이고, 본 논문의 술어는 *보험 정책 유효·중복 청구·대기기간/면책·누적 보장*이라는 업무 상태이며, 추가로 **원자적 예약 경계와 원장 신선도(stale ledger)** 를 정량 측정한다. "정적 위임 술어" 대 "사후 업무 상태 검증"의 차이를 주장의 핵심으로 삼을 수 있는 근거.

### [10] AgentBank: Banking on Blockchain Agentic Payments
- **서지**: Xiang, Y., Perešíni, M., Lei, Y., Li, Y., Zhang, Y., Deppeler, A., Yuen, T. H., Chen, S., Wang, Q., & Stiller, B. (2026). *AgentBank: Banking on Blockchain Agentic Payments*. arXiv:2611.32389. (2026-11-24)
- **종류**: [프리프린트]
- **URL**: https://arxiv.org/abs/2611.32389
- **검증**: arXiv abs·본문 확인. mandate(소유자 발행) + 한도(per-payment, window cumulative), EIP-712 mandate digest, 내부/외부 지불, 재진입 방지, 유휴 유동성 52–77% 감소, bank-run 위험 분석 확인.
- **본 논문과의 비교/인용 위치**: §2 Related Work 및 §3의 A1 정의. AgentBank의 mandate 한도는 본 논문 **A1(정적 금액·허용목록)** 에 해당하는 계층이며, 한도 내 지불이 업무상 부당한 경우(S1–S4)는 다루지 않는다. 또한 AgentBank가 "모든 상태 갱신이 토큰 이전보다 먼저" 오도록 둔 설계는 본 논문 §5.4 원자적 예약과 같은 문제의식임을 대조로 쓸 수 있다.

### [11] Holding Agents Accountable with Verifiable Agent Insurance
- **서지**: Hua, C., Tsuchiya, T., Christin, N., & Fanti, G. (Carnegie Mellon University). (2026). *Holding Agents Accountable with Verifiable Agent Insurance*. arXiv:2610.18230. (2026-11-22)
- **종류**: [프리프린트]
- **URL**: https://arxiv.org/abs/2610.18230
- **검증**: arXiv abs·본문 확인. 프로그램 명세 정책(predicate φ, 파라미터 θ, 배상액 p, 준비금 R), 스마트컨트랙트 escrow, 실행 트레이스 검증기, L2 구현, 3개 에이전트 벤치마크에서 위반 포함 런의 63.6%(구조화 로그 보강 시 79.8%) 탐지 확인.
- **본 논문과의 비교/인용 위치**: §2 Related Work 및 §6. VAI는 **사후 배상(recovery)** 계층이고, 본 논문은 **지급 전 차단(pre-settlement gate)** 이다. "보험"이라는 단어를 쓰는 선행연구가 이미 있으므로, 본 논문이 '보험 도메인의 업무 상태'를 지불 승인 술어로 쓰는 것이지 '에이전트 보험 상품'을 설계하는 것이 아님을 이 항목으로 명확히 구분할 것. (제목·용어 충돌로 심사자 오해 소지가 큰 항목.)

## E. 가드레일·정책 게이트 구현과 지불 안전 벤치마크

### [12] x402-spendguard
- **서지**: x402spendguard 프로젝트 (README 연락책: Kevin Brown). (2026). *x402-spendguard* [Computer software]. GitHub. https://github.com/x402spendguard/x402-spendguard (저장소 생성 2026-07-10; MIT; Pre-alpha, EVM-only)
- **종류**: [소프트웨어]
- **URL**: https://github.com/x402spendguard/x402-spendguard
- **검증**: 저장소 페이지 확인. README에 지출 상한(per-request/per-domain/global), 수취인 allowlist, kill switch, 서명 무결성(금액·수취인·`validBefore` 일치) 검사, "결제 서명 **전** 차단", 그리고 v1이 **replay/nonce 보호와 `upto` scheme을 하지 않는다**고 명시.
- **주의**: PLAN.md는 저자를 "Kevin Brown (2026)"으로 적었으나, 저장소에서 확인되는 것은 **README의 연락책 표기**이며 논문 형태의 저자 목록이 아니다. 서지에는 "프로젝트/연락책"으로 적고, 학술 인용으로 쓰지 않는다.
- **본 논문과의 비교/인용 위치**: §3의 **A1 기준선 구현 참조**. 본 논문 A1은 자체 구현이지만, "업계의 정적 가드레일이 실제로 무엇을 검사하는가"를 보여 주는 사례로 인용. 특히 이 구현이 replay/nonce를 의도적으로 범위 밖에 둔다는 점은 본 논문 §5.4(원자적 예약)와 §2의 간극을 실무 수준에서 뒷받침한다.

### [13] spend-guard
- **서지**: vulinh1704. (2026). *spend-guard* [Computer software]. GitHub. https://github.com/vulinh1704/spend-guard (저장소 생성 2026-10-30; MIT; testnet only, not audited; npm `@vulinh1704/spend-guard` 0.2.1; MCP 서버)
- **종류**: [소프트웨어]
- **URL**: https://github.com/vulinh1704/spend-guard
- **검증**: 저장소 페이지 확인. 예산(1회/일/서비스별), 수취인 allowlist, 통상가 대비 가격 급등(5x/40x/1000x) 차단, 임계값 초과 시 **사람 승인**, "One decision at a time (with a ledger file, across processes)"로 병렬 도구 호출 경쟁 직렬화, EIP-3009 `exact`/Circle Gateway/NEAR 레일, Arc testnet 실측 데모 확인.
- **본 논문과의 비교/인용 위치**: §2·§3. 가격·수취인·예산 + **인간 승인**의 하이브리드로, 본 논문 A1의 상위 버전이지만 여전히 **업무 상태 술어가 없다**. "프로세스 간 원장 파일로 직렬화"라는 실무 구현은 본 논문 §5.4의 원자적 예약 요구가 실제로 필요함을 보여 주는 대조 사례.

### [14] NeMo Guardrails
- **서지**: Rebedea, T., Dinu, R., Sreedhar, M., Parisien, C., & Cohen, J. (NVIDIA). (2023). *NeMo Guardrails: A Toolkit for Controllable and Safe LLM Applications with Programmable Rails*. arXiv:2310.10501.
- **종류**: [프리프린트]
- **URL**: https://arxiv.org/abs/2310.10501
- **검증**: arXiv abs 확인. Colang 기반 프로그래머블 레일, 런타임에서 대화 흐름·주제·스타일 제어, 오픈소스 툴킷 확인.
- **본 논문과의 비교/인용 위치**: §2 Related Work. "정책을 선언적으로 적고 런타임에 강제한다"는 접근의 계보. 차이: NeMo 레일은 대화·출력 제어 중심이고 LLM/분류기 판단에 의존하는 반면, 본 논문 A2는 **LLM 개입 없는 결정론적 원장 술어**이며 그 비용(30µs p95)을 실측한다.

### [15] AgentSpec: Customizable Runtime Enforcement for Safe and Reliable LLM Agents
- **서지**: Wang, H., Poskitt, C. M., & Sun, J. (Singapore Management University). (2026). *AgentSpec: Customizable Runtime Enforcement for Safe and Reliable LLM Agents*. ICSE '26 (48th IEEE/ACM International Conference on Software Engineering, Rio de Janeiro, 2026-04-12–18). arXiv:2503.18666.
- **종류**: [동료심사] (학회 게재 확정; arXiv 프리프린트 병행)
- **URL**: https://arxiv.org/abs/2503.18666 · 게재본: https://cposkitt.github.io/files/publications/agentspec_llm_enforcement_icse26.pdf
- **검증**: arXiv abs의 학회 정보(ICSE '26)와 게재 PDF 제목·저자 확인. 규칙 = trigger/check/enforce, 코드·임베디드·자율주행 도메인, 코드 에이전트 unsafe 실행 90%+ 차단, 오버헤드 ms 단위(파싱 1.42ms, 술어 평가 1.11–2.83ms) 확인.
- **본 논문과의 비교/인용 위치**: **§3과 §5.2 지연 비교의 직접 대조군.** 같은 "결정론적 런타임 규칙 집행" 계열이지만, AgentSpec의 오버헤드는 ms 단위이고 본 논문 A2 게이트는 p95 30µs다. 다만 측정 환경(도메인·하드웨어·경로)이 달라 직접 비교 우위 주장은 금지하고, "규칙 기반 집행이 실용적 지연에 들어온다"는 선행 근거로만 쓴다.

### [16] x402 Agent Safety Bench
- **서지**: Fizzl. (2026). *x402 Agent Safety Bench* [Benchmark]. https://fizzl.eu/bench/ · 데이터셋: https://huggingface.co/datasets/x402Fizzl/x402-agent-safety-bench (Claude 3모델 14시나리오 378런, 2026-10-14; 오픈모델 시험 2026-11-11)
- **종류**: [벤치마크] (산업 벤치마크, 동료심사 아님)
- **URL**: https://fizzl.eu/bench/
- **검증**: 벤치 페이지 확인. 트랩 유형(과다청구, 제재 수취인, 유사 수취인, 답변 내 주입 지시, 재지불 루프, 결제 후 미이행, 예산 초과, 설명 속 가격 등), 정직/트랩 쌍(twin) 설계, 모델별 결과표 확인.
- **본 논문과의 비교/인용 위치**: §6·§7. "에이전트는 금액·수취인 검사를 우회당하고, 스킬(사전 점검)을 붙이면 트랩을 모두 피한다"는 실증은 본 논문의 전제(정적 검사만으로는 부족)를 지지한다. 단, 이 벤치는 **판매자 신뢰·가격·수취인** 축이고 본 논문의 S1–S4는 **보험 업무 상태** 축이라는 차이를 명시. 자체 제작 벤치마크이므로 편향 가능성을 각주로 밝힐 것.

## F. 프롬프트 인젝션·도구 오용 (공격면)

### [17] Not what you've signed up for: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection
- **서지**: Greshake, K., Abdelnabi, S., Mishra, S., Endres, C., Holz, T., & Fritz, M. (2023). *Not what you've signed up for: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection*. arXiv:2302.12173.
- **종류**: [프리프린트]
- **URL**: https://arxiv.org/abs/2302.12173
- **검증**: arXiv abs 확인(저자 6인·소속 Saarland/CISPA/sequire). 간접 프롬프트 인젝션 개념과 실제 통합 앱에서의 정보 유출·조작 확인.
- **본 논문과의 비교/인용 위치**: §2.2 위협 모델. "에이전트의 입력·도구 파라미터가 오염될 수 있다"는 본 논문의 부분 신뢰 가정의 1차 근거.

### [18] InjecAgent: Benchmarking Indirect Prompt Injections in Tool-Integrated LLM Agents
- **서지**: Zhan, Q., Liang, Z., Ying, Z., & Kang, D. (University of Illinois Urbana-Champaign). (2024). *InjecAgent: Benchmarking Indirect Prompt Injections in Tool-Integrated Large Language Model Agents*. arXiv:2403.02691.
- **종류**: [프리프린트]
- **URL**: https://arxiv.org/abs/2403.02691
- **검증**: arXiv abs 확인. 1,054 테스트 케이스, 사용자 도구 17종·공격자 도구 62종, 공격 의도 2분류 확인.
- **본 논문과의 비교/인용 위치**: §2.2. 공격면의 규모를 정량으로 제시하는 근거. 본 논문은 이 공격면을 **완화 대상으로 두지 않고 전제**로 삼고(가드레일은 A1에 포함), 그 이후 단계의 방어를 다룬다는 범위 설정에 인용.

### [19] AgentDojo
- **서지**: Debenedetti, E., Zhang, J., Balunovic, M., Beurer-Kellner, L., Fischer, M., & Tramèr, F. (ETH Zurich / Invariant Labs). (2024). *AgentDojo: A Dynamic Environment to Evaluate Prompt Injection Attacks and Defenses for LLM Agents*. arXiv:2406.13352.
- **종류**: [프리프린트]
- **URL**: https://arxiv.org/abs/2406.13352
- **검증**: arXiv abs 확인. 97개 현실 과제, 이메일·e-banking·여행 예약 등 도구 환경, 방어·적응적 공격을 계속 추가할 수 있는 확장 환경 확인.
- **본 논문과의 비교/인용 위치**: §4 방법론의 대조. AgentDojo는 **모델의 강건성**을 평가하고, 본 논문은 **모델과 무관한 결정론 게이트**를 평가한다는 차이를 설명하는 인용. "우리 실험은 적응적 공격자를 포함하지 않는다"는 §7 한계 서술에도 사용.

### [20] Defeating Prompt Injections by Design (CaMeL)
- **서지**: Debenedetti, E., Shumailov, I., Fan, T., Hayes, J., Carlini, N., Fabian, D., Kern, C., Shi, C., Terzis, A., & Tramèr, F. (2025). *Defeating Prompt Injections by Design*. arXiv:2503.18813.
- **종류**: [프리프린트]
- **URL**: https://arxiv.org/abs/2503.18813
- **검증**: arXiv abs 확인. 신뢰 질의에서 제어·데이터 흐름을 추출해 비신뢰 데이터가 프로그램 흐름에 영향을 주지 못하게 하고, capability로 무단 데이터 흐름을 차단하는 시스템 계층 방어 확인.
- **본 논문과의 비교/인용 위치**: §6 Discussion의 방어 계층 비교. CaMeL은 **입력측(정보 흐름)** 방어이고, 본 논문은 **지급측(업무 술어)** 방어다. 두 접근이 직교하며 함께 쓸 수 있음을 밝히는 인용(A2가 CaMeL을 대체하지 않는다).

## G. 스마트컨트랙트 접근제어·동시성(TOCTOU)

### [21] A Survey of Attacks on Ethereum Smart Contracts (SoK)
- **서지**: Atzei, N., Bartoletti, M., & Cimoli, T. (2017). A Survey of Attacks on Ethereum Smart Contracts (SoK). In *Principles of Security and Trust (POST 2017)*, LNCS 10204, pp. 164–186. Springer. DOI: 10.1007/978-3-662-54455-6_8
- **종류**: [동료심사]
- **URL**: https://doi.org/10.1007/978-3-662-54455-6_8
- **검증**: DOI 랜딩(Crossref) 및 POST 2017 서지(LNCS 10204, 164–186) 확인.
- **본 논문과의 비교/인용 위치**: §2 및 §7. 스마트컨트랙트 계층의 취약점 분류(재진입 포함)를 인용해, 본 논문의 `InsuranceSettlement`가 "두 번째 결정론 경계"이지만 그 자체로 업무 정당성을 보장하지 않는다는 계층 구분의 근거로 쓴다.

### [22] Sereum: Protecting Existing Smart Contracts Against Re-Entrancy Attacks
- **서지**: Rodler, M., Li, W., Karame, G. O., & Davi, L. (2019). *Sereum: Protecting Existing Smart Contracts Against Re-Entrancy Attacks*. In *NDSS 2019*. DOI: 10.14722/ndss.2019.23413 · arXiv:1812.05934
- **종류**: [동료심사] (NDSS)
- **URL**: https://www.ndss-symposium.org/ndss-paper/sereum-protecting-existing-smart-contracts-against-re-entrancy-attacks/
- **검증**: NDSS 논문 페이지 및 PDF 확인. 실행 중 상태 불일치(저장소 변수 갱신 후 재진입) 탐지, 77,987,922 트랜잭션 재실행, 재진입 위반 49,080건(0.063%), 오탐률 0.06% 확인.
- **본 논문과의 비교/인용 위치**: §5.4 동시성 경계. "검사 시점의 상태가 사용 시점에 여전히 유효한가"라는 문제가 스마트컨트랙트 계층에서 이미 런타임 모니터링으로 다뤄졌음을 보여 주고, 본 논문은 이를 **오프체인 승인 경로의 예약 경계**로 옮겨 100%↔0% 이중 통과율 차이로 측정한다는 차이를 서술.

### [23] Smart Contract Vulnerabilities: Vulnerable Does Not Imply Exploited
- **서지**: Perez, D., & Livshits, B. (Imperial College London). (2021). *Smart Contract Vulnerabilities: Vulnerable Does Not Imply Exploited*. In *30th USENIX Security Symposium (USENIX Security '21)*.
- **종류**: [동료심사] (USENIX Security)
- **URL**: https://www.usenix.org/conference/usenixsecurity21/presentation/perez
- **검증**: USENIX 논문 페이지·PDF 확인. 23,327개 취약 판정 컨트랙트 중 실제 악용 463개(1.98%), 금액 기준 0.27%(8,487 ETH) 확인.
- **본 논문과의 비교/인용 위치**: §7 한계(외적 타당성). "취약으로 플래그된 것과 실제 악용은 다르다"는 결과를 인용해, 본 논문의 합성 원장·시나리오 실험이 **실제 보험 청구 모집단의 사고율 추정이 아님**을 방어적으로 명시한다.

### [24] Defense and Attack Techniques Against File-Based TOCTOU Vulnerabilities: A Systematic Review
- **서지**: Raducu, R., Rodríguez, R. J., & Álvarez, P. (2022). Defense and Attack Techniques Against File-Based TOCTOU Vulnerabilities: A Systematic Review. *IEEE Access* (2022). DOI: 10.1109/ACCESS.2022.3153064
- **종류**: [동료심사]
- **URL**: https://doi.org/10.1109/ACCESS.2022.3153064
- **검증**: DOI 랜딩에서 제목·저자 3인·연도·IEEE Access 확인. TOCTOU 정의("검사 시 특성이 이후 행동 시점에도 유지된다고 가정하는 결함")와 35년 연구의 방어·공격 기법 분류 확인. (권·페이지는 랜딩에서 확인하지 못해 기재하지 않았다 — 투고 시 DOI 메타데이터로 보완할 것.)
- **본 논문과의 비교/인용 위치**: §3 및 §5.4의 이론 틀. 본 논문의 lock-free 조건(1.0ms 인터리빙)에서 이중 통과율 100%는 전형적 TOCTOU이며, 원자적 예약이 이를 0%로 만든다는 결과를 **보안 공학의 기존 용어로 정확히 이름 붙이는** 인용. (심사자가 "이건 그냥 race condition 아닌가"라고 물을 때 선제 방어.)

## H. 보험 청구 심사·인슈어테크 검증

### [25] Fraud detection in healthcare claims using machine learning: A systematic review
- **서지**: du Preez, A., Bhattacharya, S., Beling, P. A., & Bowen, E. (2024). Fraud detection in healthcare claims using machine learning: A systematic review. *Artificial Intelligence in Medicine*. DOI: 10.1016/j.artmed.2024.103061 (Published 2024-12-28)
- **종류**: [동료심사]
- **URL**: https://doi.org/10.1016/j.artmed.2024.103061
- **검증**: DOI 랜딩에서 제목·저자 4인·게재일·리뷰 유형 확인. 137편 선별, 지도 94·비지도 41·하이브리드 12, 미국 96편 등 데이터 편중, 라벨 부족·표준화 부재 한계 확인.
- **본 논문과의 비교/인용 위치**: §2 Related Work의 L6(보험 사기 탐지) 대응. 이 문헌군은 **사후·배치·확률적** 심사이고, 본 논문은 **지급 시점 인라인·결정론적** 차단이라는 차이를 명시. 또한 "라벨 부족·데이터 편중" 한계는 본 논문이 합성 원장을 쓴 이유와 정확히 같은 제약임을 밝히는 데 쓴다.

### [26] A Blockchain-Based Approach for Parametric Insurance Under Multiple Sources of Truth
- **서지**: Rabehaja, T., Pal, S., Hill, A., & Hitchens, M. (2023). A Blockchain-Based Approach for Parametric Insurance Under Multiple Sources of Truth. *IEEE Transactions on Services Computing*. DOI: 10.1109/TSC.2023.3296808 (Published 2023-07-19)
- **종류**: [동료심사]
- **URL**: https://doi.org/10.1109/TSC.2023.3296808
- **검증**: DOI 랜딩에서 제목·저자 4인·저널·게재일 확인. 다중 진실 원천으로 단일 실패점·악용 의존을 줄이는 파라메트릭 보험 프레임워크 확인.
- **본 논문과의 비교/인용 위치**: §2 Related Work. 온체인 보험 청구 검증의 선행 연구로, **트리거 데이터의 신뢰(오라클)** 문제를 다룬다. 본 논문의 stale-ledger 실험(§5.4)은 오라클 신뢰가 아니라 **게이트가 보는 원장 뷰의 신선도**가 보안 전제임을 보이는 것으로, 문제 축이 다르면서 상보적임을 밝힌다.

### [27] Privacy-preserving Blockchain-enabled Parametric Insurance via Remote Sensing and IoT
- **서지**: Hao, M., Qian, K., & Chau, S. C.-K. (Australian National University / Monash University / Data61 CSIRO). (2023). *Privacy-preserving Blockchain-enabled Parametric Insurance via Remote Sensing and IoT*. arXiv:2305.08384.
- **종류**: [프리프린트]
- **URL**: https://arxiv.org/abs/2305.08384
- **검증**: arXiv abs 확인. zk-SNARK 기반 청구 타당성·데이터 출처 진위의 온체인 검증, 다중 이기종 소스 확장, 가스 80% 절감, 산불 파라메트릭 보험 프로토타입(Ethereum) 확인.
- **본 논문과의 비교/인용 위치**: §2 Related Work. **청구 검증을 온체인에서 결정론적으로** 수행한다는 점은 본 논문과 같은 계열이지만, 대상은 프라이버시(비밀 데이터 은닉)와 데이터 출처 진위이고, 본 논문은 **보장 자격·중복·누적 한도**라는 상태 술어를 오프체인 승인 경로에서 평가한다는 차이를 서술.

## I. 정산 서명 표준

### [28] EIP-712: Typed structured data hashing and signing
- **서지**: Bloemen, R., Logvinov, L., & Evans, J. (2017). *EIP-712: Typed structured data hashing and signing*. Ethereum Improvement Proposals. Created 2017-09-12. Requires EIP-155, EIP-191.
- **종류**: [표준]
- **URL**: https://eips.ethereum.org/EIPS/eip-712
- **검증**: EIPS 페이지에서 저자 3인·생성일·요구 EIP 확인. domain separator, `encodeType`/`hashStruct`, `eth_signTypedData`, 그리고 "이 표준은 replay protection을 포함하지 않는다"는 명시 확인.
- **본 논문과의 비교/인용 위치**: §2.1 및 §4.2. `TransferWithAuthorization` 서명 구조와 domain separation의 근거. **"EIP-712는 replay 방지를 포함하지 않는다"** 는 표준 자신의 문장은 본 논문 §5.4(원자적 예약·nonce 소비)의 필요성을 표준 수준에서 정당화하는 핵심 인용이다.

### [29] ERC-3009: Transfer With Authorization
- **서지**: Kim, P. J. (@petejkim), Britz, K. (@kbrizzle), & Knott, D. (@DavidLKnott). (2020). *ERC-3009: Transfer With Authorization*. Ethereum Request for Comments (EIP 저장소). Created 2020-09-28. Requires EIP-20, EIP-712.
- **종류**: [표준]
- **URL**: https://eips.ethereum.org/EIPS/eip-3009
- **검증**: EIPS 페이지에서 제목("ERC-3009", 구 EIP-3009)·저자 3인·생성일 확인. 임의 32바이트 nonce, `validAfter`/`validBefore`, EIP-712 서명 기반 `transferWithAuthorization`, ERC-20 allowance 패턴의 취약성 동기 확인. USDC의 `TransferWithAuthorization` 경로가 이 표준을 따른다.
- **본 논문과의 비교/인용 위치**: §2.1·§4.2 MockUSDC 정산 경로의 표준 근거. "nonce는 온체인에서 1회 소비되지만 HTTP 계층의 서비스 부여는 별도 멱등성이 필요하다"는 본 논문의 문제 설정(그리고 [7] Attack II와의 연결)에 인용.

---

## J. 보험 청구 처리 규범·손해사정 실무

2026-12-16 추가. `paper/jisa/manuscript_en.md` §4(보험 지급 업무 흐름)의 근거다. 네 항목 모두 PDF를 내려받아 해당 쪽을 직접 열어 확인했다. 원고 §4에서는 업무 흐름을 설명하는 근거로만 쓰고, 테스트베드가 이 규정을 준수한다는 주장에는 쓰지 않는다. 번호는 `paper/jisa/manuscript_en.md`의 참고문헌 번호와 같다.

### [30] IAIS ICPs and ComFrame (December 2024), ICP 19 Conduct of Business, Standard 19.10
- **서지**: International Association of Insurance Supervisors (IAIS). (2024). *Insurance Core Principles and Common Framework for the Supervision of Internationally Active Insurance Groups* (December 2024). ICP 19 Conduct of Business, Standard 19.10, pp. 318–319.
- **종류**: [표준] (국제 보험감독 원칙. 동료심사 문헌 아님)
- **URL**: https://www.iais.org/uploads/2025/06/IAIS-ICPs-and-ComFrame-December-2024.pdf
- **검증**:
  - 표지(1쪽): IAIS 로고와 "International Association of Insurance Supervisors", 제목 "Insurance Core Principles and Common Framework for the Supervision of Internationally Active Insurance Groups", "December 2024". 쪽 꼬리말 "IAIS ICPs and ComFrame - December 2024", "Page n of 385".
  - Standard 19.10(318쪽): "The supervisor requires insurers to handle claims in a timely, fair and transparent manner."
  - 19.10.2(318쪽): "Insurers should maintain written documentation on their claims handling procedures, which include all steps from the claim being raised to its settlement. Such documentation may include expected timeframes for these steps, which might be extended in exceptional cases."
  - 19.10.7(319쪽): "A fair claims assessment process requires avoidance of conflicts of interest, as well as appropriate competence and ongoing training of the staff involved."
  - 19.10.9(319쪽): 청구 정산 과정에서 "claims settlement amount, or coverage"를 두고 분쟁이 생길 수 있다.
- **2017년판과 비교**: 이전 항목은 2017년 단독본(ICP 19, "As adopted on 2 November 2017", 28쪽, https://www.iais.org/uploads/2022/01/171102-Revised-ICP-19-adopted.pdf, 22–23쪽)이었다. 두 판의 19.10 부분을 텍스트로 뽑아 단어 단위로 비교하고 해당 쪽을 눈으로 확인했다.
  - Standard 19.10 문장은 두 판이 같다.
  - 19.10.2–19.10.12 지침도 같다.
  - 19.10.1의 끝부분만 다르다: 2017년 "…dispute resolution policies and procedures in place." → 2024년 "…policies and processes in place."
  - 그 밖의 차이는 텍스트 추출에서 생긴 것(문단 번호 누락, 쪽 머리글)이다.
- **본 논문과의 비교/인용 위치**: 원고 §4 첫 문단(청구를 적시·공정·투명하게 처리하고, 접수부터 정산까지의 절차를 문서로 유지), Table 1의 Intake·Document review·Record keeping 행, Payment execution 행의 시의성 부분(Standard 19.10). 19.10.2는 *절차*를 문서화하라는 지침이며, 개별 결정의 기록을 요구하는 문장은 아니다. 그래서 원고의 Record keeping 행도 "Claims-handling procedures are maintained as written documentation"으로 썼다.

### [31] NAIC Unfair Claims Settlement Practices Act (Model 900), Section 4
- **서지**: National Association of Insurance Commissioners (NAIC). (1997). *Unfair Claims Settlement Practices Act* (Model 900), Section 4. In *NAIC Model Laws, Regulations, Guidelines and Other Resources* (January 1997), MO-900-1–MO-900-4.
- **종류**: [표준] (미국 주 입법용 모델법. 동료심사 문헌 아님)
- **URL**: https://content.naic.org/sites/default/files/model-law-900.pdf
- **검증**: 1쪽 머리글 "NAIC Model Laws, Regulations, Guidelines and Other Resources—January 1997", 제목 "UNFAIR CLAIMS SETTLEMENT PRACTICES ACT", 꼬리말 "© 1997 National Association of Insurance Commissioners"와 쪽 표기 "MO-900-1"을 확인했다(전체 4쪽).
  - Prefatory Note: 1990년 6월 별도 법안으로 채택.
  - 4쪽 "Chronological Summary of Actions": 1972, 1990(adopted free-standing claims settlement practices act), 1991(amended and reprinted).
  - Section 4 "Unfair Claims Practices Defined"(MO-900-2~3쪽)는 A–N 14개 항목이다. 이 논문과 관련된 항목:
    - C. "Failing to adopt and implement reasonable standards for the prompt investigation and settlement of claims arising under its policies;"
    - F. "Refusing to pay claims without conducting a reasonable investigation;"
    - G. "Failing to affirm or deny coverage of claims within a reasonable time after having completed its investigation related to such claim or claims;"
    - J. "Making claims payments to an insured or beneficiary without indicating the coverage under which each payment is being made;"
- **판 확정 근거**: 문서 4쪽 "Chronological Summary of Actions"의 마지막 조치는 "1991 Proc. I 9, 16, 192-193, 203-206 (amended and reprinted)"이다. 1990년에 별도 법안으로 채택하고(Prefatory Note와 1990 항목) 1991년에 개정한 뒤로, 이 판(January 1997) 안에는 더 이상의 개정 기록이 없다. 그래서 이 판을 인용 대상으로 확정하고 `[VERIFY]`를 지웠다(2026-12-16, 저자 결정). 이 연혁이 보여 주는 것은 1997년 1월 판까지의 기록이다. 1997년 이후 NAIC가 개정했는지는 이 문서로 알 수 없다.
- **표기 메모**: 문서의 "Model 900" 표기는 쪽 번호 "MO-900"에서 나온 것이다. 문서 안에 "Model Law 900"이라는 문구는 따로 없다. 인용 연도는 판 표기(1997)를 따랐다.
- **본 논문과의 비교/인용 위치**: 원고 §4 첫 문단과 Table 1 Coverage verification 행(4.G: 조사 후 보장 인정·거절). 미국 모델법이므로 특정 관할의 실무를 대표한다고 쓰지 않는다.

### [32] 송윤아·홍민지 (2021). 손해사정제도 개선방안 연구. 보험연구원 연구보고서 2021-01
- **서지**: 송윤아, 홍민지. (2021). *손해사정제도 개선방안 연구* (연구보고서 2021-01). 보험연구원. ISBN 979-11-89741-39-6 (세트 979-11-85691-50-3).
- **원고 표기(영문)**: Song, Y., & Hong, M. (2021). *A Study on Improvement Plan for Claim Adjustment System* [in Korean] (Research Report 2021-01). Korea Insurance Research Institute. ISBN 979-11-89741-39-6.
- **종류**: [보고서] (연구기관 보고서. 동료심사 문헌 아님)
- **URL**: 전문 https://www.kiri.or.kr/pdf/%EC%A0%84%EB%AC%B8%EC%9E%90%EB%A3%8C/nre2021-01.pdf (233쪽). 목록 상세 https://www.kiri.or.kr/report/reportList.do?docId=6278&catId=4 . 장별 파일 `nre2021-01-1.pdf`(Ⅰ장), `nre2021-01-2.pdf`(Ⅱ장)도 있다.
- **검증**:
  - 전문 PDF 표지(1쪽): "연구보고서 2021 01", 제목 "손해사정제도 개선방안 연구", 저자 "송윤아·홍민지", 발행 "kiri 보험연구원".
  - 판권면(233쪽): "연구보고서 2021-01", "손해사정제도 개선방안 연구", 발행일 "2021년 1월", 발행인 안철경, 발행처 "보험연구원", ISBN 979-11-89741-39-6, 979-11-85691-50-3(세트).
  - 머리말 날짜: "2021년 1월 보험연구원 원장 안 철 경".
  - 누리집 연구보고서 목록(catId=4, 13쪽)과 상세(docId=6278)는 제목 "손해사정제도 개선방안 연구", "저자 : 송윤아,홍민지", 날짜 "2021-05", 권호 "21-01"로 표시한다. 연도는 판권면과 같지만 월(2021-05)은 판권면 발행일(2021년 1월)과 다르다. 인용에는 판권면 값을 쓴다.
  - 내용: Ⅰ장 3쪽 손해사정의 정의("보험사고가 발생한 경우에 그 사실관계를 파악하고 보험약관 및 관련 법규에 근거하여 지급 책임 및 범위를 판단한 후 손해액을 평가하여 이를 기초로 지급보험금을 산정하는 일련의 업무")와 "보험회사는 손해사정의 주체이다(상법 제658조)". Ⅱ장 10쪽 〈표 Ⅱ-1〉(보험업법 제188조)과 〈표 Ⅱ-2〉(손해사정 절차 5단계; 자료: 조규성(2013)). 9쪽 박세민(2015)의 3단계 구분. 6쪽 각주 4: 보험사기는 연구범위 밖.
- **영문 서지 근거**:
  - 영문 제목: 표지와 판권면에는 없다. 보고서 안의 영문 초록 쪽(전문 PDF 11쪽, "Abstract")에 "A Study on Improvement Plan for Claim Adjustment System"이 인쇄되어 있어, 이 보고서 자체의 영문 제목으로 썼다.
  - 기관 영문명: "Korea Insurance Research Institute". KIRI 영문 누리집 https://www.kiri.or.kr/eng 의 머리글·로고·꼬리말에서 확인했다.
  - 저자 로마자 표기(Song, Y.; Hong, M.): 문서에 없어 저자가 정한 표기를 따랐다(2026-12-16).
- **본 논문과의 비교/인용 위치**: 원고 §4 첫 문단과 Table 1 Amount determination 행(손해액 평가와 지급보험금 산정). 〈표 Ⅱ-2〉는 조규성(2013)의 2차 인용이라 원고에서는 인용하지 않았다. 보험사기 단계의 근거로는 쓰지 않는다(각주 4).

### [33] IAIS ICPs and ComFrame (December 2024), ICP 21 Countering fraud in insurance
- **서지**: International Association of Insurance Supervisors (IAIS). (2024). *Insurance Core Principles and Common Framework for the Supervision of Internationally Active Insurance Groups* (December 2024). ICP 21 Countering fraud in insurance, p. 339.
- **종류**: [표준]
- **URL**: https://www.iais.org/uploads/2025/06/IAIS-ICPs-and-ComFrame-December-2024.pdf
- **검증**: 339쪽 상자 제목 "ICP 21 Countering fraud in insurance"와 원칙 문장 "The supervisor requires that insurers and intermediaries take effective measures to deter, prevent, detect, report and remedy fraud in insurance."를 확인했다. 목차에도 "ICP 21 Countering fraud in insurance ... 339"가 있다.
  - 하위 기준 21.1–21.5는 입법(21.1)과 감독당국의 이해·감독체계·효과성 점검·협력(21.2–21.5)을 다룬다.
  - 보험회사 자체 조치는 원칙 문장과 도입 지침(21.0.4 "Insurers and intermediaries need to understand and take steps to minimise their vulnerability to fraud.", 21.0.7)에 나온다.
- **본 논문과의 비교/인용 위치**: 원고 §4 첫 문단과 Table 1 Fraud review 행. 원칙 문장만 인용했고, 하위 기준이 보험회사의 개별 청구 심사 절차를 정한다고 쓰지 않았다.

### J군 적용 결과

원고 §4의 `[CITATION NEEDED]` 10곳은 다음과 같이 처리했다.

- **[30]으로 뒷받침:** 첫 문단의 단계 구분, Intake, Document review, Record keeping
- **[31]:** Coverage verification
- **[32]:** Amount determination
- **[33]:** Fraud review
- **인용 없이 "In our testbed, …"로 다시 씀:** Duplicate check, Limit check and reservation
- **Payment execution 행:** "In our testbed, …"로 x402 정산을 설계 선택으로 설명하고, 지급의 시의성만 [30] Standard 19.10으로 인용했다. [31] 4.J는 쓰지 않았다(2026-12-16). `[CITATION NEEDED]`는 남은 곳이 없다.

---

## JISA 원고 번호 대응 (2026-12-16)

`paper/jisa/manuscript_en.md`는 참고문헌을 본문 첫 인용 순서로 다시 번호 매겼다. 이 파일의 번호는 바꾸지 않았고, 아래 표로 대응시킨다. 서지 내용과 검증 기록은 같다.

| 이 파일 번호 | JISA 원고 번호 |
|---|---|
| [1] | [1] |
| [3] | [2] |
| [28] | [3] |
| [29] | [4] |
| [12] | [5] |
| [13] | [6] |
| [16] | [7] |
| [2] | [8] |
| [4] | [9] |
| [5] | [10] |
| [6] | [11] |
| [7] | [12] |
| [8] | [13] |
| [9] | [14] |
| [10] | [15] |
| [11] | [16] |
| [14] | [17] |
| [15] | [18] |
| [17] | [19] |
| [18] | [20] |
| [19] | [21] |
| [20] | [22] |
| [21] | [23] |
| [22] | [24] |
| [23] | [25] |
| [24] | [26] |
| [25] | [27] |
| [26] | [28] |
| [27] | [29] |
| [30] | [30] |
| [31] | [31] |
| [32] | [32] |
| [33] | [33] |

## 검증 기록과 남은 주의사항

### PLAN.md의 `TO-VERIFY` 항목 처리 결과

| PLAN.md 항목 | 결과 |
|---|---|
| L1 *Five Attacks on x402* | **실재 확인** → [7]. 저자 3인·소속·arXiv ID 모두 PLAN.md 기재와 일치 |
| L2 `x402-spend-guard` | **실재 확인** → [12]. 단, 저장소명은 `x402spendguard/x402-spendguard`이고 저자 표기는 README 연락책이다 |
| L3 *AgentBank* | **실재 확인** → [10]. arXiv:2611.32389 |
| L4 *x402 Agent Safety Bench* | **실재 확인** → [16]. arXiv 논문이 아니라 산업 벤치마크(2026-10-14 결과) |
| L5 Wiley *Compositional Security* | **실재 확인** → [9]. *Engineering Reports*, DOI 10.1002/eng2.71062 |
| L6 보험 사기 탐지 문헌 | **구체 문헌으로 확정** → [25] |
| `TO-VERIFY: x402 spec version` | **v2로 확정** → [3] |

### 확인했으나 수록하지 않은 후보 (근거와 함께 기록)

- **AIPS-1 Agent Insurance Policy Standard v0.1** (Kadikoy Limited, Bermuda, 2026-06-06, working paper draft for comment, CC0): 문서는 실재하고 "Trigger Determinism", "On-Chain Verifiability" 등 본 논문과 겹치는 술어를 정의하지만, **비피어리뷰 기업 작업문서**여서 학술 인용에서 제외했다. 심사 대응용으로 "업계 표준 초안도 트리거 결정성을 요구한다"는 각주에 쓰려면 원문(https://aips-1.org/AIPS-1_Specification_v0_1.pdf)을 직접 인용할 것.
- **ERC-8004 Trustless Agents** (De Rossi, Crapis, Ellis, Reppel; created 2025-08-13): 실재 확인. 다만 본 논문의 기여(업무 상태 술어)와 직접 경쟁하지 않는 신원·평판 계층이라 본문 인용에서는 제외했다. [9]가 ERC-8004를 축으로 삼으므로, [9]를 설명할 때만 언급하면 충분하다.
- **ToolEmu** (Ruan et al., arXiv:2309.15817): 실재 확인했으나, 금융 손실 위험 *식별* 샌드박스로 본 논문의 지급 게이트 실험과 층이 달라 제외.
- **Agent Security Bench (ASB)** (Zhang et al., arXiv:2410.02644): 실재 확인. [17]–[20]과 역할이 겹쳐 제외.
- **"Task-Completion Insurance via x402"** (a2aproject/A2A Discussion #1768, 2026-04-19): 실재하는 커뮤니티 실험이나 **비공개 개인 엔드포인트 데모**로 학술 인용 불가. "x402 보험" 키워드 선점 사례로만 참고.
- **x402 Insurance dashboard / ALETHEIA** 등 상용·해커톤 프로젝트: 실재하나 서지 정보가 없어 제외.

### 원고에 반영할 때의 주의

1. **§7 마지막 문단 수정 필요.** 현행 `draft_en.md` §7은 "related-work entries in `PLAN.md` remain marked `TO-VERIFY`"라고 적고 있다. 이 파일이 생겼으므로 그 문장은 "참고문헌은 `paper/references_verified.md`에서 원문 대조를 마쳤다"로 바꾸고, 실제 Related Work 절(§2)을 채워야 한다.
2. **가장 위험한 중복 주장 상대는 [9] CLB-ACEL과 [11] VAI다.** 각각 "predicate-constrained settlement"와 "보험"이라는 단어를 이미 쓰고 있다. 본 논문의 신규성은 ① 보험 도메인 상태 술어의 구체화(정책·청구·대기기간·누적보장), ② 원자적 예약 경계의 정량(100%→0%), ③ 원장 신선도 곡선(0/10/100/500ms에서 100/99/90/50%) 셋으로 좁혀 주장하고, [7]의 M3/M4와 겹치는 부분은 "보완"으로 명시할 것.
3. **[12]·[13]·[16]은 동료심사 자료가 아니다.** "업계 구현/벤치마크"로만 인용하고, A1 기준선의 학술적 근거는 [15] AgentSpec과 [14] NeMo로 받칠 것.
4. **지연 수치 비교 금지.** [15]의 ms 단위 오버헤드와 본 논문 30µs를 나란히 놓아 우위를 주장하면 측정 환경 차이로 반박당한다. "둘 다 실용 범위" 정도로만.
5. **연도 표기.** [4] AP2 v0.2는 문서에 게시일이 없어 연도를 단정하지 않았다. 투고 시 AP2 저장소의 릴리스 태그나 커밋 날짜로 연도를 확정할 것.

---

## K. JISA 원고 참고문헌 출판본 교체 (2026-12-16)

대상 원고: `paper/jisa/manuscript_en.md`. 아래 번호는 **JISA 원고의 번호**이며, 위 [1]–[33] (`draft_en.md` 기준) 번호와 다르다. 다섯 편 모두 arXiv 판에서 학회·워크숍 출판본으로 바꿨고(CaMeL 제외), 원고 본문의 인용 번호는 그대로 두었다.

| JISA # | 문헌 | 출판본 | 쪽 | 식별자 | 2026-12-16 확인한 곳 |
|---|---|---|---|---|---|
| [17] | Rebedea et al., *NeMo Guardrails* | EMNLP 2023 System Demonstrations | 431–445 | DOI 10.18653/v1/2023.emnlp-demo.40 | aclanthology.org/2023.emnlp-demo.40 (논문 페이지) |
| [19] | Greshake et al., *Not What You've Signed Up For* | Proceedings of the 16th ACM Workshop on Artificial Intelligence and Security (AISec '23) | 79–90 | DOI 10.1145/3605764.3623985 | api.crossref.org/works/10.1145%2F3605764.3623985 (저자 순서 Greshake, Abdelnabi, Mishra, Endres, Holz, Fritz 확인) |
| [20] | Zhan et al., *InjecAgent* | Findings of ACL 2024 | 10471–10506 | DOI 10.18653/v1/2024.findings-acl.624 | aclanthology.org/2024.findings-acl.624 (논문 페이지) |
| [21] | Debenedetti et al., *AgentDojo* | NeurIPS 37 (2024), Datasets and Benchmarks Track | 82895–82920 | DOI 10.52202/079017-2636 | proceedings.neurips.cc 초록 페이지 (hash 97091a5177d8dc64b1da8bf3e1f6fb54) |
| [22] | Debenedetti et al., *Defeating Prompt Injections by Design* (CaMeL) | 출판본 없음, arXiv 유지 | — | arXiv:2503.18813 | 변경 없음 |

- 종류 표기: [17], [19], [20], [21]은 `[동료심사]`, [22]는 `[프리프린트]`.
- 원고 본문에 이 다섯 편을 "preprint"라고 부른 문장은 없었다.
- AgentDojo의 DOI는 NeurIPS 초록 페이지 메타데이터에서 읽었다. ACM DL(doi.org 리다이렉트)과 aclanthology bib 파일은 이 세션에서 직접 열리지 않아, 위 표의 다른 경로로 같은 값을 확인했다.
