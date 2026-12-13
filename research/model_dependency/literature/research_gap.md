# 체계적 문헌고찰 준비

대상 DB: Web of Science Core Collection, Scopus, IEEE Xplore, ACM Digital Library, arXiv. DB별 지원 필드·연산자와 수집 기간, 언어 제한은 검색 직전에 고정하여 `search_log.csv`에 완전한 문자열 그대로 기록한다. 아직 검색·선별·DOI 확인을 수행하지 않았다.

질의 개념의 초안: `(agentic payment OR autonomous payment OR x402 OR payment agent)` × `(verification OR guardrail OR safety OR evaluation)`; 보험 도메인 확장: `(insurance claim OR claim adjudication OR payout)` × `(language model OR agent)` × `(extract* OR verif* OR pay*)`. DB별 검증된 검색어, 타임스탬프·필터·다운로드 SHA를 보존한다.

포함: 에이전트 지급 승인·실행·도메인 판정·추출 오류를 실증하거나 대조 가능한 검증 층위를 명시한 연구. 프로토콜 사양/도구/프리프린트는 자료 유형을 구분한다. 제외: 금융 지급/보험 청구에 연결되지 않는 일반 텍스트 추출, 중복 기록, 전문에서 평가 방법을 판별할 수 없는 자료(각각 이유 기록). DOI 우선, 없으면 안정 식별자·제목·버전으로 중복 확인.

동일 기준 비교는 최소 10편을 목표로 하되 선정 기준을 완화해 맞추지 않는다. 각 품질 항목은 낮음·일부 우려·높음·정보 부족으로 기록하고, 근거 문장과 위치를 보관한다. 가설적 공백은 **동일 문서에서 규모와 모델 간 추출 오류의 부호를 지급 후보/정산 결과까지 추적하고, 독립 산정액·수취인 검증을 비교한 실측의 범위**다. 검색 전에는 공백을 확정하거나 논문 수를 제시하지 않는다.
