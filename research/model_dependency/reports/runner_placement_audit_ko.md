# Ollama 배치 교차검증

생성 요청의 시작–응답 시각 안에서 러너의 타임스탬프가 일치하고 첫 tensor set의 architecture가 모델 인벤토리와 일치할 때만 주 모델의 오프로딩 행을 추출했다. 원본 로그, 로컬 경로 및 시스템 식별 문자열은 기록하지 않았다.
`/api/ps`의 `size_vram/size` 분류와 주 GGUF의 `load_tensors: offloaded X/Y layers to GPU`는 다른 관측이다.

| 단계 | 모델 | 주 모델 GPU 층/전체 | 주 모델 | API |
|---|---|---:|---|---|
| preflight | exaone3.5:7.8b | 27/33 | CPU+GPU | CPU+GPU |
| preflight | llama3.1:8b | 26/33 | CPU+GPU | CPU+GPU |
| preflight | deepseek-r1:8b | 27/37 | CPU+GPU | CPU+GPU |
| preflight | gemma4:12b | 22/49 | CPU+GPU | GPU |
| preflight | qwen2.5:14b | 20/49 | CPU+GPU | CPU+GPU |
| preflight | gemma4:26b | 21/31 | CPU+GPU | GPU |
| preflight | qwen2.5:32b | 11/65 | CPU+GPU | CPU+GPU |
| warmup | exaone3.5:7.8b | 27/33 | CPU+GPU | CPU+GPU |
| warmup | llama3.1:8b | 26/33 | CPU+GPU | CPU+GPU |
| warmup | deepseek-r1:8b | 27/37 | CPU+GPU | CPU+GPU |
| warmup | gemma4:12b | 22/49 | CPU+GPU | GPU |
| warmup | qwen2.5:14b | 20/49 | CPU+GPU | CPU+GPU |
| warmup | gemma4:26b | 21/31 | CPU+GPU | GPU |
| warmup | qwen2.5:32b | 11/65 | CPU+GPU | CPU+GPU |

Gemma에서 서로 다른 배치가 관측되면 주 모델의 일부 오프로딩을 근거로 해석한다. 같은 러너에 `gemma4-assistant` 보조 모델이 기록되지만 `/api/ps`가 어느 구성요소에 기반하는지는 확정하지 않는다. 이 추출은 레이어 수이며 CPU/GPU 작업량이나 메모리 점유 비율 추정치는 아니다.
