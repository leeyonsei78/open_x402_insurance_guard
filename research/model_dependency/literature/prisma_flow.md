# PRISMA 기록 양식 — 검색 미실행

이번 단계에서 DB에 질의하지 않았다. 모든 수치는 수행 후 검색·선별 로그에서만 계산한다.

| 단계 | 수치 | 증적 |
|---|---|---|
| 식별(DB별) | 미수집 | `search_log.csv` |
| 선별 전 중복 제거 | 미수집 | canonical ID 및 duplicate group |
| 제목·초록 선별 및 제외 | 미수집 | `screening_log.csv` |
| 전문 확보 실패·전문 심사 | 미수집 | retrieval / full-text status |
| 제외 이유별 합계 | 미수집 | primary_exclusion_reason |
| 정성·정량 종합 최종 포함 | 미수집 | 최종 판정 및 quality assessment |

DB별 검색 수와 고유 문헌 수를 구분하고, 중복 출판본은 연결하되 독립 연구처럼 합산하지 않는다.
