# x402 지급 연구 재현성 기록 | 2026-12-13 KST

이 기록은 Phase 0·1 보고를 받은 뒤 작성한 사후 감사다. 사전등록 또는 독립 재현 완료로 인용하지 않는다. 기준 원본은 548b65215a1ec14b25582676215b62f5e01b40b1. 연구자는 아래 수치의 원본과 해시, 분석 경로, 실패 기록을 함께 제공한다. [Claude 검증 및 후속 실험](CLAUDE_RUNBOOK.md)

## 1. 원격 증거에서 직접 확인한 범위

저장소 루트에서 Python 3.10 이상으로 `python research/review_20261213/check_baseline.py` 실행. 네 파일의 CRLF만 LF로 변환한 SHA-256을 아래 출력과 대조한다. PASS는 지정한 검사 통과만 의미한다. 파일이 바뀌면 원본 커밋에서 재검사한다.

```
0d4dde889f0bed9ed7a68a9eccad9a9b10138f96af50714bc08d6cb7ae160aa1 e2e_llm_stress_events.jsonl
0b13f9e937206e4b9a788a00e84daac5ac2b087789a932745dbcd2eee83b3202 e2e_llm_stress_manifest.json
A2 allowed non-exact VALID IDs: ['V0-44-0', 'V0-44-1', 'V0-44-2', 'V0-44-3', 'V0-44-4', 'V0-44-5', 'V0-44-6', 'V0-44-7', 'V0-44-8', 'V0-44-9']
95dca1ce214a864670e64c8fa1d26e92affb8925d136a49f08654fa6dec026cc e2e_llm_clean_run_metrics.csv
fe6c08c30c646cf4e20ec1955d7d4eeacf2164962cdc22423df9c4e21dfe0b23 mixed_independent_summary.json
PASS: stress event pairs and summary consistency only. No settlement, direction or Phase 1 verification.
```

- stress 이벤트 100행은 50개 사례의 A1/A2 쌍이다. 동일 추출 해시·라벨·일치 여부를 대조했다. A2는 무효 40건을 차단하고 정상 10건을 승인했다. 승인된 10건 모두 추출 불일치. 50건 중 불일치 44건이며 manifest의 변경 필드는 amount 44건뿐이다. 행별 원문액과 정산액은 이 검사로 확정할 수 없다.
- clean A2 집계 220건 추출 일치율 1.0. 혼합 요약 3군 × 9,000회는 동일 사례 재생이다. 업무 무효 5,000건 중 A1 0건, A2 5,000건 차단. 정적 무효 3,000건은 양쪽 모두 차단. 두 요약은 원시 행 전체를 독립 재산출한 결과와 구분한다.
- 기존 clean과 stress의 문서 조건과 시드가 달라 모델 간 인과 비교를 금한다. clean이라는 이름으로 모든 문서가 교란 없는 문서라고 가정하지 않는다.

## 2. 로컬 실행자 제공 기록 | 아래 4절에서 부분 검증

보고된 코드 커밋 231fca12da49d2a20e70112431ef0a807ad96bb0, run phase01-d4ab29633001eea255c4b4f0, research/x402-model-dependency-v1. 최초 감사 시점에 GitHub에서 이 커밋을 조회할 수 없었다. 실행 당시 코드와 최종 커밋의 일치 여부는 별도 확인한다.

- Windows 11, i5-12400F 6C/12T, RAM 31.84 GiB, RTX 3050 6144 MiB, driver 610.88, Python 3.13.3, Ollama 0.40.21, 모두 Q4_K_M. 7개 모델 JSON 검사 통과. 워밍업 1회 도구 120초 제한으로 중단, 동일 run 재개. 최초 측정 70/70 성공, 재시도 0, 모든 필드와 원문액 일치. Python 34, Foundry 6 통과 보고. 승인·정산 미실행.
- 모델별 10문서 평균 초 및 전체 시스템 RAM/VRAM의 요청별 관측 최고치 평균. 프로세스 GPU 수치는 미측정이다.

|모델|초|RAM GiB|VRAM MiB|
|---|---:|---:|---:|
|EXAONE 7.8B|6.45|12.51|5033|
|Llama 8B|4.49|12.50|4968|
|DeepSeek R1 8B|7.08|13.28|4965|
|Gemma 12B|9.67|17.52|5710|
|Qwen 14B|23.08|16.79|4986|
|Gemma 26B|6.26|26.15|5749|
|Qwen 32B|62.28|26.63|4848|

- 두 Gemma의 API 표기와 러너 배치가 달랐고 러너 기준 7개 모두 CPU/GPU 분할 보고. 처리속도는 출력 길이·추론 모드·로딩·캐시·배치와 함께 해석한다. 크기만으로 설명하지 않는다.
- 기존 stress 정상 10건의 원문 초과 및 인메모리 정산은 로컬 보고다. 승인 로그, 재생 계산, 당시 실제 상태 변경 로그를 구분한다. 온체인 정산·약관상 초과지급·현실 손실로 확대하지 않는다.
- 독립 문서는 최대 10개다. 모델 반복을 합쳐 70개 독립 사례로 간주하지 않는다. 천장효과로 성능 순위와 동등성을 판단할 수 없다. 독립·동일확률 가정에서만 0/10 오류의 양측 95% Clopper–Pearson 상한은 약 30.85%다. 설계 사례는 모집단 추정에 부적합하다.

## 3. 증거 보존 및 심사 대응

각 주장에 원본 경로, 커밋, 바이트 SHA-256, 재계산 명령, 분자·분모, 검증자와 검증일, 불일치 사유를 연결한다. 새 결과는 별도 run에 보관한다. 저장소 비공개 시 심사자가 실제로 받을 수 있는 합성 재현 패키지와 접근 방법을 투고 전 확인한다. 개인정보·실제 거래·자격증명·절대 사용자 경로는 배포하지 않는다. IRB 면제 승인을 추정하지 않는다.

문헌고찰은 별도 작업이다. 예비 arXiv 검색 구절 수를 DB 논문 수로 사용하지 않는다. DB·검색식·검색일·전체 내보내기·중복·제외 사유·철회 확인·PRISMA 흐름과 최소 10편 동일 기준 비교를 보존한다. AI 도구의 개발 및 검토 역할을 밝히고 최종 판정은 연구자가 확인한다.

## 4. 원격 반영 후 후속 검증 | 기준 a10926afbeca834feee3ef7a74c778bdbf9c1798

연구 브랜치에서 직접 내려받은 산출물에 대해 두 검사기를 실행했다. `python research/review_20261213/check_phase01.py`는 벤치마크 코드 비의존 재집계다. 아래 해시는 LF 정규화 기준이다.

```
f7660ddd44ab755f15eb1bae6296b2460db1f0d29b09c10dc2ac9bf548bc1b8a benchmark_cases.jsonl
0576504ee8148fba9e63ae7541ee308c77b240a4ba93b470ff6f7ea4501a09e3 benchmark_events.jsonl
1e5cc1094a772b5648a038f11286670ba359f40e0a1ed371d92e5f5773f55d55 benchmark_summary.csv
exaone3.5:7.8b 10 6.45
llama3.1:8b 10 4.488
deepseek-r1:8b 10 7.083
gemma4:12b 10 9.673
qwen2.5:14b 10 23.083
gemma4:26b 10 6.262
qwen2.5:32b 10 62.278
0d4dde889f0bed9ed7a68a9eccad9a9b10138f96af50714bc08d6cb7ae160aa1 e2e_llm_stress_events.jsonl
c5027466a8dabd0d9273e0ea02a17b32999fa62216c34480109a99e8dff5b5ef legacy_llama_stress_a2_valid_settlement.csv
PASS: saved outputs and replay CSV arithmetic only {'original': 38000000, 'replay': 90000000, 'delta': 52000000}
```

7모델 × 10문서의 시작·결과 조합이 각 1개다. 저장된 응답 텍스트를 JSON으로 다시 파싱한 결과 제공 정답의 7필드와 70/70 일치했다. 문서 해시와 모델별 total_latency 평균도 대조했다. 정답 정의 자체, 실제 전송 본문, 로그 작성 전 누락, 하드웨어, 독립 재추론은 이 검사로 확인하지 않았다. 두 시작 이벤트에 기록된 실행 커밋은 ed4e572b27771b5c408901199466fa3df125f7ac다. 실행 시점 미커밋 변경 여부는 추가 점검한다.

기존 A2 정상 10개 ID와 HTTP 200을 CSV와 연결했다. 합성 최소 단위로 원문 총 38,000,000, 재생 정산 90,000,000, 차이 +52,000,000. CSV의 settled_amount는 사후 재생에서 얻은 잔액 증가분으로 분류한다. 기존 HTTP 200이 당시 잔액을 직접 증명하지 않는다. 체크포인트와 당시 원장 원본은 이 원격 검증에 포함되지 않았다. 전 사례에서 추출액과 재생액이 같고 원문보다 컸다는 산술만 확인했다. 독립 약관 정답이 없어 과다지급 손실을 계산할 수 없다.
