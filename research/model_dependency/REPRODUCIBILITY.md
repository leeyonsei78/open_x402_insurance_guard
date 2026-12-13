# 재현성

1. [`execution_guide_ko.md`](execution_guide_ko.md)로 실행한다. 고정 기본 설정은 [`config/phase01.json`](config/phase01.json), 모델 인벤토리는 각 run에 기록된다. 기본 데이터·추론 시드는 각각 42다.
2. `run_id`는 정렬된 UTF-8 JSON 기준 설정·데이터·등록 코드·환경·Ollama 모델 인벤토리 각각의 SHA-256을 재해시한다. 절대 경로·시각·프로세스 ID는 조건 해시에서 빼며, 체크포인트 세션의 commit은 별도 기록한다. 파라미터 4096은 요청 문맥이며 모델 고유 최대와 로드된 러너 문맥을 따로 남긴다.
3. 전송 시작과 응답/오류를 하나의 JSONL에 저장한다. 매 이벤트 `fsync` 후 동일 볼륨에서 원자적 치환하므로 프로세스 중단 시 이전 완전 스냅샷을 읽는다. `-Resume`은 시작만 있는 요청의 전송 여부를 불명으로 남기고 최초 시도를 다시 쓰지 않는다. 같은 조건의 완료본은 추가 추론 없이 파생물을 생성한다. 코드·환경·모델·설정·데이터 변경으로 조건이 달라지면 별도 run이다.
4. 원본 `benchmark_cases.jsonl`, `benchmark_events.jsonl`, `environment.json`, `model_inventory.json`의 실제 바이트 해시는 manifest에서 검증한다. CSV 빈 셀은 null이고, 기존 `paper/artifacts`는 새 파일과 분리한다.
5. 해시는 데이터 및 코드의 동일성을 확인한다. 런타임·GPU 오프로딩·런너 캐시·스케줄링·다른 프로세스가 생성 결과와 지연의 비트 단위 재현을 보장하지 않는다.

**계측:** `total_latency`는 클라이언트 요청 시작부터 로컬 응답 또는 예외까지의 초. `model_load_time`, `prompt_processing_time`, `generation_time`은 Ollama의 ns 보고값을 초로 환산한다. `tokens_per_second`는 Ollama `eval_count/eval_duration`이다. `output_tokens`는 서버의 생성 평가량이며 추론 토큰을 분리해 보고하지 않으면 `thinking_tokens=null`이다. 자원 샘플 목표 간격은 1초, 실제 상대 시간과 요청별 표본 수를 기록한다. 프로세스 CPU는 확인된 Ollama 프로세스 트리의 CPU 시간 변화/논리 코어, RAM은 RSS 합산이며 공유 페이지를 중복 계산할 수 있다. 시스템 RAM/VRAM의 `peak`는 관측 샘플 최대다. `nvidia-smi`는 시스템 GPU/VRAM 및 가능한 경우 프로세스 VRAM을 제공한다. 프로세스 연산률은 미측정이다. Ollama `/api/ps`의 배치 추정은 주 모델의 실제 레이어 오프로딩을 과대표현할 수 있으며, 별도 러너 감사와 함께 해석한다. 실측 시 이 호스트의 OS 및 보조 개발 작업을 전용 계측 서버처럼 격리하지 않았다.
