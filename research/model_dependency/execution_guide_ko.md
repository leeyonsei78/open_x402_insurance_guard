# Windows 실행 가이드

이 저장소 루트에서 Python 3.11 이상을 사용한다. 의존성이 설치되어 있지 않으면 `python -m pip install -r research/model_dependency/requirements.txt`로 고정 의존성을 준비한다. 로컬 Ollama가 실행 중이며 미리 설치된 모델 태그가 있어야 한다. 스크립트는 모델을 다운로드하지 않는다.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\research\model_dependency\run_phase01.ps1
```

중단된 동일 조건 재개:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\research\model_dependency\run_phase01.ps1 -Resume
```

`-Config`, `-DataSeed`, `-Output`, `-Python`을 필요할 때 제공한다. `-Output`을 동일 위치로 유지해야 실행 중복을 감지한다. 설정을 바꾸면 새 run_id가 만들어진다. `-Resume`은 완료된 run을 다시 호출해도 모델 재추론을 하지 않는다. `-Config` 미지정 기본은 `config/phase01.json`이다.

- 모델별 진행과 케이스 순서를 표준 출력에 남긴다. 장시간 실행 세션은 개별 요청의 600초 제한과 별개로 전체 실험을 수용하는 실행 시간을 할당한다. 콘솔에서 실행 중인 다른 Ollama 생성 작업을 종료하고, 외부에서 요청을 보내지 않는 동일 호스트 조건을 유지한다.
- `connection_error`: Ollama 실행 및 `127.0.0.1:11434/api/version` 확인. `model_not_installed`: 기대 태그와 `ollama list`를 비교한다. `other_model_loaded`: 다른 작업이 형성한 runner가 제거된 이후 다시 시도한다. 자원 제한·미설치·서버 실패 증적은 삭제하지 않는다. 환경 복구 후 인벤토리 변화가 없는 완료 실패 조건을 다시 측정해야 하면 별도 `-Output`에 복제 실험으로 실행해 원본과 구분한다.
- 종료코드 0: 최초 요청 전수 기록, 2: 실행/구성 오류, 3: 기대한 최초 요청 수가 확보되지 않음. 호출 실패, 재시도, 워밍업은 전수 충족과 별도 판단한다.

```powershell
python -m pytest -q
forge test --root contracts --offline
python -m research.model_dependency.scripts.audit_legacy
python -m research.model_dependency.scripts.verify research/model_dependency/results/phase01-d4ab29633001eea255c4b4f0 --require-complete
```

`audit_legacy`는 `results/raw/e2e_llm_{clean_run,stress}_checkpoint/`를 찾아 과거 합성 추출을 검증한다. 체크포인트 없는 복제본에서는 행별 금액 변경을 독립 재생성할 수 없으므로 기존 커밋된 감사 JSON을 참조하거나 별도 `--output`으로 공개 증적 범위만 대조한다. `verify`에서는 경로를 해당 run으로 바꿔 실제 로그·데이터·분모 및 소스 기록을 검증한다.

같은 PC에 해당 시각의 Ollama 서버 로그가 남아 있으면 `python -m research.model_dependency.scripts.audit_placement <run-경로> --output <감사-경로>`로 `/api/ps`와 주 모델 레이어 오프로딩을 대조할 수 있다. 꺾쇠 자리표시는 실제 경로로 바꾼다. 기본 로그는 `%LOCALAPPDATA%\Ollama\server.log`이며 `--log`로 지정할 수 있다. 원본 로그를 복제하지 않는다.
