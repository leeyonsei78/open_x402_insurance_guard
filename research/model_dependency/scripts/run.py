"""Phase 0/1 driver: model inventory, serial inference, and resumable observation."""

from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
import time
from pathlib import Path

from . import reporting
from .cases import PREFLIGHT_SCHEMA, SCHEMA, SYSTEM, build_cases, prompt, score
from .local import PORT, LocalError, Ollama, Sampler, environment, inventory, placement
from .storage import Journal, atomic, canonical, digest, exclusive, utc, write_json

PROJECT = Path(__file__).resolve().parents[1]
CONFIG = PROJECT / "config/phase01.json"
ROOT = PROJECT.parents[1]
PREFLIGHT_PROMPT = 'Copy the integer 7 into the field "value" and return only JSON.'
PREFLIGHT_CASE = "preflight-json"
NONRETRY = {"model_not_installed", "nonlocal_model", "out_of_memory"}


def git(*args: str) -> str:
    return subprocess.check_output(
        ["git", *args], cwd=ROOT, text=True, encoding="utf-8"
    ).strip()


def load_config(path: Path, data_seed: int | None) -> dict:
    config = json.loads(path.read_bytes())
    if data_seed is not None:
        config["data_seed"] = data_seed
    if config["models"] != json.loads(CONFIG.read_bytes())["models"]:
        raise ValueError(
            "Phase 0/1 requires the fixed seven-model cohort in cohort order"
        )
    if (
        type(config["max_retries"]) is not int
        or not 0 <= config["max_retries"] <= 2
        or config["timeout_s"] <= 0
        or config["resource_sample_interval_s"] <= 0
        or config["num_predict"] <= 0
        or config["fallback_num_predict"] <= config["num_predict"]
        or config["num_ctx"] <= 0
        or type(config["think"]) is not bool
    ):
        raise ValueError("Invalid inference settings")
    return config


def options_for(config: dict, capabilities: list[str] | None) -> dict:
    return {
        "format": "json_schema",
        "think": config["think"] if "thinking" in (capabilities or []) else None,
        "options": {
            k: config[k] for k in ("temperature", "seed", "num_ctx", "num_predict")
        },
    }


def retry_options(previous: dict, config: dict) -> dict:
    updated = {**previous["options"], "options": dict(previous["options"]["options"])}
    error = previous.get("error_type")
    if error == "thinking_option_unsupported":
        updated["think"] = None
    if error == "output_truncated":
        updated["options"]["num_predict"] = config["fallback_num_predict"]
    return updated


def ns_seconds(value: int | None) -> float | None:
    return value / 1e9 if type(value) is int else None


class Experiment:
    def __init__(self, api: Ollama, journal: Journal, config: dict, host: dict) -> None:
        self.api = api
        self.journal = journal
        self.config = config
        self.host = host

    def attempt(
        self,
        model: str,
        phase: str,
        case: dict,
        index: int,
        options: dict,
        setting: str,
    ) -> dict:
        case_id = case["case_id"]
        request = {
            "model": model,
            "system": case["system"],
            "prompt": case["prompt"],
            "format": case["schema"],
            "stream": False,
            "options": options["options"],
            "keep_alive": self.config["keep_alive"],
        }
        if options["think"] is not None:
            request["think"] = options["think"]
        event_keys = {
            "attempt_id": f"{len(self.journal.events) + 1:04d}",
            "phase": phase,
            "model_name": model,
            "case_id": case_id,
            "attempt_index": index,
            "options": options,
            "setting": setting,
        }
        self.journal.add(
            "attempt_started", **event_keys, wire_request_sha256=digest(request)
        )
        packet: dict = {}
        error = detail = None
        with Sampler(
            self.config["resource_sample_interval_s"], bool(self.host["gpus"])
        ) as monitor:
            started = time.perf_counter()
            try:
                packet = self.api.request(
                    "/api/generate", request, timeout=self.config["timeout_s"]
                )
            except LocalError as exc:
                error, detail = exc.kind, str(exc)
            wall = time.perf_counter() - started
        text = packet.get("response")
        thinking = packet.get("thinking")
        rated = (
            score(text if isinstance(text, str) else None, case["expected"])
            if not error
            else {}
        )
        finish = packet.get("done_reason")
        if not error:
            error = rated["error_type"]
            if packet.get("done") is not True:
                error = "incomplete_api_response"
            elif finish == "length":
                error = "output_truncated"
        rated.pop("error_type", None)
        generation = ns_seconds(packet.get("eval_duration"))
        out_tokens = packet.get("eval_count")
        return self.journal.add(
            "attempt_result",
            **event_keys,
            **rated,
            **monitor.metrics(),
            request_sent=True,
            success=error is None,
            error_type=error,
            error_detail=detail,
            response_text=text,
            thinking_text=thinking,
            thinking_chars=len(thinking) if isinstance(thinking, str) else None,
            thinking_tokens=None,
            input_tokens=packet.get("prompt_eval_count"),
            output_tokens=out_tokens,
            model_load_time=ns_seconds(packet.get("load_duration")),
            prompt_processing_time=ns_seconds(packet.get("prompt_eval_duration")),
            generation_time=generation,
            ollama_total_duration=ns_seconds(packet.get("total_duration")),
            total_latency=wall,
            tokens_per_second=(
                out_tokens / generation
                if generation and out_tokens is not None
                else None
            ),
            timeout=error == "timeout",
            finish_reason=finish,
            resource_samples=monitor.samples,
        )

    def unload(self, model: str, phase: str, action: str) -> bool:
        started = time.perf_counter()
        try:
            self.api.unload(model, self.config["timeout_s"])
        except LocalError as exc:
            self.journal.add(
                "model_control",
                model_name=model,
                phase=phase,
                action=action,
                success=False,
                error_type=exc.kind,
                error_detail=str(exc),
                wall_seconds=time.perf_counter() - started,
            )
            return False
        self.journal.add(
            "model_control",
            model_name=model,
            phase=phase,
            action=action,
            success=True,
            wall_seconds=time.perf_counter() - started,
        )
        return True

    def prepare(self, model: str, phase: str) -> str | None:
        try:
            loaded = self.api.running()
        except LocalError as exc:
            self.journal.add(
                "model_control",
                model_name=model,
                phase=phase,
                action="ps",
                success=False,
                error_type=exc.kind,
                error_detail=str(exc),
            )
            return exc.kind
        if any(row["name"] != model for row in loaded):
            self.journal.add(
                "model_control",
                model_name=model,
                phase=phase,
                action="ps",
                success=False,
                error_type="other_model_loaded",
            )
            return "other_model_loaded"
        if loaded and not self.unload(model, phase, "unload_before"):
            return "unload_failed"
        return None

    def measure(self, model: str, phase: str, case: dict, entry: dict) -> dict:
        key = {"model_name": model, "phase": phase, "case_id": case["case_id"]}
        history = [
            event
            for event in self.journal.events
            if event["kind"] == "attempt_result"
            and all(event[k] == v for k, v in key.items())
        ]
        baseline = options_for(self.config, entry["capabilities"])
        while len(history) <= self.config["max_retries"]:
            if history and (
                history[-1]["success"] or history[-1]["error_type"] in NONRETRY
            ):
                break
            if history and history[-1]["error_type"] in {
                "timeout",
                "interrupted_unknown",
            }:
                if not self.unload(model, phase, "drain_before_retry"):
                    break
            options = retry_options(history[-1], self.config) if history else baseline
            setting = (
                ("baseline" if not history else "same_settings_retry")
                if options == baseline
                else "modified_settings_retry"
            )
            history.append(
                self.attempt(model, phase, case, len(history), options, setting)
            )
        return history[-1]

    def snapshot_placement(self, model: str) -> dict:
        try:
            return placement(self.api.running(), model)
        except LocalError as exc:
            return {"placement_error": exc.kind, **placement([], model)}

    def run_cohort(self, entries: dict, cases: list[dict], phase: str) -> None:
        probe = dict(
            case_id=PREFLIGHT_CASE,
            system="Return one JSON object.",
            prompt=PREFLIGHT_PROMPT,
            schema=PREFLIGHT_SCHEMA,
            expected={"value": 7},
        )

        def model_input(case: dict) -> dict:
            return dict(
                case_id=case["case_id"],
                system=SYSTEM,
                prompt=prompt(case["document"]),
                schema=SCHEMA,
                expected=case["expected_extraction"],
            )

        inputs = [model_input(case) for case in cases]
        warm_input = model_input(build_cases(self.config["data_seed"] + 1)[0])
        for model, entry in entries.items():
            if any(
                e["kind"] == "model_completed"
                and e["phase"] == phase
                and e["model_name"] == model
                for e in self.journal.events
            ):
                continue
            print(f"[{phase}] {model}", flush=True)
            error = entry["error_type"] or self.prepare(model, phase)
            if error:
                self.journal.add(
                    "model_completed", model_name=model, phase=phase, error_type=error
                )
                continue
            if phase == "preflight":
                event = self.measure(model, phase, probe, entry)
                self.journal.add(
                    "model_placement",
                    model_name=model,
                    phase=phase,
                    **self.snapshot_placement(model),
                )
                error = event["error_type"]
            else:
                session = len(self.journal.events) + 1
                warm = dict(warm_input, case_id=f"warmup-{session}")
                self.measure(model, "warmup", warm, entry)
                for idx, case in enumerate(inputs, 1):
                    event = self.measure(model, phase, case, entry)
                    print(
                        f"  {idx}/{len(inputs)} {case['case_id']}: {event['error_type'] or 'OK'}",
                        flush=True,
                    )
                self.journal.add(
                    "model_placement",
                    model_name=model,
                    phase=phase,
                    **self.snapshot_placement(model),
                )
            self.unload(model, phase, "unload_after")
            self.journal.add(
                "model_completed", model_name=model, phase=phase, error_type=error
            )


def run(config: dict, output: Path, resume: bool) -> int:
    api = Ollama()
    with exclusive(Path(tempfile.gettempdir()) / f"x402-model-dependency-{PORT}.lock"):
        host = environment()
        server, models = inventory(api, config["models"])
        host["ollama"] = server
        cases = build_cases(config["data_seed"])
        source_paths = [
            PROJECT / "scripts" / name
            for name in ("cases.py", "local.py", "reporting.py", "run.py", "storage.py")
        ] + [
            PROJECT / "requirements.txt",
            PROJECT / "run_phase01.ps1",
            ROOT / "simulator/mixed_scenario.py",
            ROOT / "simulator/scenario.py",
            ROOT / "simulator/ledger.py",
            ROOT / "simulator/models.py",
        ]
        source = {
            p.relative_to(ROOT).as_posix(): digest(
                p.read_bytes().replace(b"\r\n", b"\n")
            )
            for p in source_paths
        }
        condition = {
            "config_sha256": digest(config),
            "data_sha256": digest(cases),
            "source_sha256": digest(source),
            "host_sha256": digest(host),
            "inventory_sha256": digest(models),
        }
        run_id = f"phase01-{digest(condition)[:24]}"
        directory = output / run_id
        directory.mkdir(parents=True, exist_ok=True)
        journal = Journal(directory / "benchmark_events.jsonl", run_id)
        manifest_path = directory / "reproducibility_manifest.json"
        if manifest_path.exists():
            manifest = json.loads(manifest_path.read_bytes())
            if manifest["condition"] != condition:
                raise ValueError("Existing manifest does not match this condition")
            if any(e["kind"] == "run_completed" for e in journal.events):
                reporting.generate(directory)
                print(f"Completed condition already exists: {directory}", flush=True)
                return reporting.exit_code(directory)
            if not resume:
                raise ValueError(f"Existing checkpoint; use -Resume: {directory}")
        elif journal.events:
            raise ValueError("Journal has no matching manifest")
        else:
            manifest = {
                "run_id": run_id,
                "condition": condition,
                "source_files_sha256": source,
                "git_commit": git("rev-parse", "HEAD"),
                "source_dirty": bool(git("status", "--porcelain", "--", *source)),
                "started_at": utc(),
                "ended_at": None,
                "settings": config,
                "data_seed": config["data_seed"],
                "environment_file": "environment.json",
                "inventory_file": "model_inventory.json",
                "concurrency": 1,
                "case_count": len(cases),
                "expected_initial_requests": len(cases) * len(config["models"]),
            }
            write_json(directory / "environment.json", host)
            write_json(directory / "model_inventory.json", models)
            atomic(
                directory / "benchmark_cases.jsonl",
                b"".join(canonical(c) + b"\n" for c in cases),
            )
            write_json(manifest_path, manifest)
        print(f"[run] {run_id} | seed={config['data_seed']} | {directory}", flush=True)
        journal.reconcile()
        journal.add("session_started", git_commit=git("rev-parse", "HEAD"))
        experiment = Experiment(api, journal, config, host)
        try:
            experiment.run_cohort(models["models"], cases, "preflight")
            reporting.preflight(
                directory, manifest, host, models["models"], journal.events
            )
            experiment.run_cohort(models["models"], cases, "benchmark")
            journal.add("run_completed")
        finally:
            reporting.generate(directory)
        return reporting.exit_code(directory)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=CONFIG)
    parser.add_argument("--output", type=Path, default=PROJECT / "results")
    parser.add_argument("--data-seed", type=int)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    try:
        return run(
            load_config(args.config, args.data_seed), args.output.resolve(), args.resume
        )
    except (OSError, RuntimeError, ValueError) as exc:
        parser.exit(2, f"Phase 0/1: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
