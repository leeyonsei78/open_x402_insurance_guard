# Phase 0 — 실행환경 사전검증

- 실행: `phase01-d4ab29633001eea255c4b4f0`
- OS: `Windows-11-10.0.26300-SP0` / CPU: `12th Gen Intel(R) Core(TM) i5-12400F` / Python: `3.13.3`
- CPU 기대 제품명: Intel Core i5-12400F / 일치: 예
- 로컬 API: `http://127.0.0.1:11434` / 오류: `None`

| 항목 | 요청 사양 | 수집 사양 |
|---|---|---|
| os | Windows | Windows |
| physical_cores | 6 | 6 |
| logical_processors | 12 | 12 |
| ram_gib_rounded | 31.84 | 31.84 |
| gpu_name | NVIDIA GeForce RTX 3050 | NVIDIA GeForce RTX 3050 |
| vram_mib | 6144 | 6144 |
| driver | 610.88 | 610.88 |
| ollama_server_version | 0.40.21 | 0.40.21 |

| 모델 | JSON 스키마 통과 | 최초 로딩(초) | 배치 | 최초/최종 오류 |
|---|---|---:|---|---|
| exaone3.5:7.8b | True | 6.90 | CPU+GPU | — / — |
| llama3.1:8b | True | 5.62 | CPU+GPU | — / — |
| deepseek-r1:8b | True | 5.81 | CPU+GPU | — / — |
| gemma4:12b | True | 12.62 | GPU | — / — |
| qwen2.5:14b | True | 11.42 | CPU+GPU | — / — |
| gemma4:26b | True | 24.95 | GPU | — / — |
| qwen2.5:32b | True | 22.38 | CPU+GPU | — / — |

로딩은 `/api/generate`의 `load_duration`, 배치는 `/api/ps`의 `size_vram/size` 기준이다. 디스크 캐시까지 비운 상태는 아니다.
모델 상세와 전체 digest는 `model_inventory.json`에 있다. 누락/GPU 미측정은 빈 CSV 필드 또는 JSON null이다.
