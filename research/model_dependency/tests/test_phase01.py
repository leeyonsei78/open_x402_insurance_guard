"""Exercise the Phase 0/1 entry point with an offline Ollama double."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pytest

from research.model_dependency.scripts import run
from research.model_dependency.scripts.audit_placement import windows
from research.model_dependency.scripts.cases import (
    FIELD_LABELS,
    build_cases,
    prompt,
    score,
)
from research.model_dependency.scripts.local import LocalError, classify
from research.model_dependency.scripts.storage import Journal, read_jsonl, write_json
from research.model_dependency.scripts.verify import verify


class FakeOllama:
    def __init__(self, models: list[str]) -> None:
        self.models = models
        self.loaded = None
        self.calls: list[dict] = []
        self.failures = {}
        self.crash_on = None

    def request(self, path: str, body: dict, *, timeout: float) -> dict:
        assert path == "/api/generate"
        assert timeout == 600
        model = body["model"]
        assert self.loaded in (None, model)
        self.loaded = model
        self.calls.append(body)
        if self.crash_on and self.crash_on(body):
            self.crash_on = None
            raise KeyboardInterrupt
        if model in self.failures and "청구서:" in body["prompt"]:
            raise LocalError(self.failures[model], self.failures[model])
        values = {"value": 7}
        if "청구서:" in body["prompt"]:
            text = body["prompt"].split("청구서:\n")[1]
            values = {
                field: text.split(f"\n{label}: ", 1)[1].split("\n", 1)[0]
                for field, label in FIELD_LABELS.items()
            }
            values["requested_amount"] = int(values["requested_amount"])
        return {
            "response": json.dumps(values),
            "done": True,
            "done_reason": "stop",
            "load_duration": 0,
            "eval_duration": 100_000_000,
            "eval_count": 10,
        }

    def running(self) -> list[dict]:
        return (
            [{"name": self.loaded, "size": 2, "size_vram": 1, "context_length": 4096}]
            if self.loaded
            else []
        )

    def unload(self, model: str, timeout: float) -> None:
        assert self.loaded in (None, model)
        self.loaded = None


class NoSampler:
    samples: list[dict] = []

    def __init__(self, *_: object) -> None:
        pass

    def __enter__(self) -> NoSampler:
        return self

    def __exit__(self, *_: object) -> None:
        pass

    def metrics(self) -> dict:
        return {}


@pytest.fixture
def rig(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> tuple:
    settings = run.load_config(run.CONFIG, None)
    api = FakeOllama(settings["models"])
    entries = {
        name: {
            "installed": True,
            "digest": f"{i:064x}",
            "parameters": i,
            "architecture": "fixture",
            "context_length": 4096,
            "quantization": "fixture",
            "error_type": None,
            "capabilities": ["thinking"] if i == 0 else ["completion"],
        }
        for i, name in enumerate(settings["models"])
    }
    server = {"endpoint": "loopback-double", "version": "fixture", "error_type": None}
    host = {"gpus": [], "platform": "fixture", "python": "fixture", "cpu_name": None}
    monkeypatch.setattr(run, "Ollama", lambda: api)
    monkeypatch.setattr(run, "environment", lambda: host.copy())
    monkeypatch.setattr(
        run, "inventory", lambda api, models: (server, {"models": entries})
    )
    monkeypatch.setattr(run, "Sampler", NoSampler)
    monkeypatch.setattr(run.tempfile, "gettempdir", lambda: str(tmp_path))
    return settings, api, entries, tmp_path


def test_cases_deterministic_and_labels_do_not_enter_prompt() -> None:
    a, b = build_cases(42), build_cases(43)
    assert a == build_cases(42) and a != b
    assert Counter(c["label"] for c in a) == {"VALID": 5, "INVALID": 5}
    assert len({c["scenario"] for c in a if c["label"] == "INVALID"}) == 5
    for c in a:
        wire_text = prompt(c["document"])
        assert c["scenario"] not in wire_text
        assert "policy_payable_amount" not in wire_text
        if c["label"] == "INVALID":
            assert (
                c["policy_payable_amount"]
                == 0
                < c["expected_extraction"]["requested_amount"]
            )
    assert any(
        c["policy_payable_amount"] < c["expected_extraction"]["requested_amount"]
        for c in a
        if c["label"] == "VALID"
    )


@pytest.mark.parametrize(
    "text, error, syntax",
    [
        ('{"field":"one", "requested_amount":7}', None, True),
        ('{"field":"one",', "invalid_json", False),
        ('{"requested_amount":7}', "missing_fields", True),
        ('{"field":"one","requested_amount":true}', "invalid_fields", True),
        ('{"field":"one","field":"two","requested_amount":7}', "invalid_json", False),
        ('{"field":"one","requested_amount":NaN}', "invalid_json", False),
    ],
)
def test_strict_scoring(text: str, error: str | None, syntax: bool) -> None:
    result = score(text, {"field": "one", "requested_amount": 7})
    assert result["error_type"] == error and result["json_validity"] is syntax


def test_full_entrypoint_and_deduplication(rig: tuple) -> None:
    config, api, _, output = rig
    assert run.run(config, output, False) == 0
    directory = next(output.glob("phase01-*"))
    result = verify(directory, require_complete=True)
    assert result["first_requests"] == result["initial_successes"] == 70
    assert len(api.calls) == 84
    assert run.run(config, output, True) == 0
    assert len(api.calls) == 84
    assert run.run({**config, "data_seed": 43}, output, False) == 0
    assert len(list(output.glob("phase01-*"))) == 2


def test_inflight_recovery_does_not_replay_initial(rig: tuple) -> None:
    config, api, _, output = rig
    first_document = build_cases(42)[0]["document"]
    api.crash_on = lambda request: first_document in request["prompt"]
    with pytest.raises(KeyboardInterrupt):
        run.run(config, output, False)
    directory = next(output.glob("phase01-*"))
    before = (directory / "benchmark_events.jsonl").read_bytes()
    with pytest.raises(ValueError, match="use -Resume"):
        run.run(config, output, False)
    assert run.run(config, output, True) == 3
    assert (directory / "benchmark_events.jsonl").read_bytes().startswith(before)
    events = read_jsonl(directory / "benchmark_events.jsonl")
    unknown = [e for e in events if e.get("error_type") == "interrupted_unknown"]
    assert len(unknown) == 1 and unknown[0]["attempt_index"] == 0
    assert any(
        e["kind"] == "attempt_result"
        and e["phase"] == "benchmark"
        and e["case_id"] == unknown[0]["case_id"]
        and e["model_name"] == unknown[0]["model_name"]
        and e["attempt_index"] == 1
        and e["success"]
        for e in events
    )
    with pytest.raises(ValueError, match="69/70"):
        verify(directory, require_complete=True)


def test_timeout_missing_model_and_nonfatal_model_failure(rig: tuple) -> None:
    config, api, entries, output = rig
    missing, timeout, oom, *_ = config["models"]
    entries[missing].update(installed=False, error_type="model_not_installed")
    api.failures.update({timeout: "timeout", oom: "out_of_memory"})
    assert run.run(config, output, False) == 3
    directory = next(output.glob("phase01-*"))
    s = json.loads((directory / "benchmark_summary.json").read_bytes())
    assert s["initial_requests"] == 60 and s["skipped"] == 10
    assert s["initial_successes"] == 40 and s["initial_failures"] == 20
    assert s["models"][1]["retries"] == 20 and s["models"][2]["retries"] == 0
    assert not any(body["model"] == missing for body in api.calls)
    assert any(
        e.get("timeout") is True
        for e in read_jsonl(directory / "benchmark_events.jsonl")
    )
    assert classify("model requires more system memory") == "out_of_memory"


def test_truncation_retries_use_separate_settings(tmp_path: Path) -> None:
    config = run.load_config(run.CONFIG, None)
    previous = {
        "options": run.options_for(config, ["thinking"]),
        "error_type": "output_truncated",
    }
    changed = run.retry_options(previous, config)
    assert previous["options"]["options"]["num_predict"] == 512
    assert changed["options"]["num_predict"] == 2048 and changed["think"] is False
    journal = Journal(tmp_path / "events.jsonl", "fixture")
    start = journal.add(
        "attempt_started",
        attempt_id="1",
        phase="benchmark",
        model_name="test",
        case_id="x",
        attempt_index=0,
        options=changed,
        setting="baseline",
    )
    assert start["seq"] == 1
    journal.reconcile()
    journal.reconcile()
    assert len(journal.events) == 2


def test_missing_results_detected(rig: tuple) -> None:
    config, _, _, output = rig
    assert run.run(config, output, False) == 0
    directory = next(output.glob("phase01-*"))
    path = directory / "benchmark_summary.json"
    summary = json.loads(path.read_bytes())
    summary["models"][0]["initial_requests"] -= 1
    write_json(path, summary)
    with pytest.raises(ValueError, match="counters disagree"):
        verify(directory, require_complete=True)


def test_runner_placement_distinguishes_primary_and_auxiliary(tmp_path: Path) -> None:
    path = tmp_path / "server.log"
    path.write_text(
        'time=2026-12-13T12:00:00.123+09:00 level=INFO msg="loading model via llama-server"\n'
        "llama_model_loader: - kv   0: general.architecture str = gemma4\n"
        "load_tensors: offloaded 22/49 layers to GPU\n"
        "load_tensors: CUDA0 model buffer size = 3528.64 MiB\n"
        "llama_model_loader: - kv   0: general.architecture str = gemma4-assistant\n"
        "load_tensors: offloaded 5/5 layers to GPU\n",
        encoding="utf-8",
    )
    primary, auxiliary = windows(path)[0]["sets"]
    assert (primary["gpu_layers"], primary["total_layers"]) == (22, 49)
    assert primary["buffers_mib"]["CUDA0"] == 3528.64
    assert auxiliary["gpu_layers"] == auxiliary["total_layers"] == 5
