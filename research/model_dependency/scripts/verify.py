"""Verify Phase 0/1 archive integrity, case coverage and first-attempt scores."""

from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import subprocess
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

from . import reporting
from .cases import PREFLIGHT_SCHEMA, SCHEMA, SYSTEM, build_cases, prompt, score
from .run import PREFLIGHT_PROMPT, ROOT
from .storage import digest, read_jsonl


def verify(directory: Path, require_complete: bool = False) -> dict:
    manifest, host, inventory, summary = [
        json.loads((directory / name).read_bytes())
        for name in (
            "reproducibility_manifest.json",
            "environment.json",
            "model_inventory.json",
            "benchmark_summary.json",
        )
    ]
    if set(manifest["raw_files_sha256"]) != {
        "benchmark_cases.jsonl",
        "benchmark_events.jsonl",
        "environment.json",
        "model_inventory.json",
    }:
        raise ValueError("Missing raw archive file hashes")
    for name, sha in manifest["raw_files_sha256"].items():
        if digest((directory / name).read_bytes()) != sha:
            raise ValueError(f"Archive byte hash mismatch: {name}")
    cases = read_jsonl(directory / "benchmark_cases.jsonl")
    events = read_jsonl(directory / "benchmark_events.jsonl")
    reporting.validate(cases, events, manifest, host, inventory)
    models = manifest["settings"]["models"]
    case_by_id = {c["case_id"]: c for c in cases}
    expected_keys = {(m, c) for m in models for c in case_by_id}
    if (
        len(models) != 7
        or len(cases) != 10
        or Counter(c["label"] for c in cases) != {"VALID": 5, "INVALID": 5}
    ):
        raise ValueError("Unexpected cohort or scenario distribution")
    for c in cases:
        if c["document_hash"] != digest(c["document"].encode()) or c[
            "prompt_hash"
        ] != digest([SYSTEM, prompt(c["document"]), SCHEMA]):
            raise ValueError("Document or prompt hash mismatch")
    starts = {e["attempt_id"]: e for e in events if e["kind"] == "attempt_started"}
    config = manifest["settings"]
    for e in starts.values():
        if e["attempt_index"] == 0:
            baseline = {
                k: config[k] for k in ("temperature", "seed", "num_ctx", "num_predict")
            }
            capabilities = inventory["models"][e["model_name"]]["capabilities"] or []
            think = config["think"] if "thinking" in capabilities else None
            if (
                e["setting"] != "baseline"
                or e["options"]["options"] != baseline
                or e["options"]["think"] != think
            ):
                raise ValueError(
                    f"Initial request has nonbaseline settings: {e['attempt_id']}"
                )
        if e["phase"] == "preflight":
            system, text, schema = (
                "Return one JSON object.",
                PREFLIGHT_PROMPT,
                PREFLIGHT_SCHEMA,
            )
        elif e["phase"] == "warmup":
            warm = build_cases(manifest["data_seed"] + 1)[0]
            system, text, schema = SYSTEM, prompt(warm["document"]), SCHEMA
        else:
            system, text, schema = (
                SYSTEM,
                prompt(case_by_id[e["case_id"]]["document"]),
                SCHEMA,
            )
        payload = {
            "model": e["model_name"],
            "system": system,
            "prompt": text,
            "format": schema,
            "stream": False,
            "options": e["options"]["options"],
            "keep_alive": manifest["settings"]["keep_alive"],
        }
        if e["options"]["think"] is not None:
            payload["think"] = e["options"]["think"]
        if digest(payload) != e["wire_request_sha256"]:
            raise ValueError(f"Wire request hash mismatch: {e['attempt_id']}")
    first = {}
    for e in events:
        if e["kind"] != "attempt_result" or e["phase"] != "benchmark":
            continue
        if e["options"] != starts[e["attempt_id"]]["options"]:
            raise ValueError("Attempt options differ between request and result")
        if e["attempt_index"] > manifest["settings"]["max_retries"]:
            raise ValueError("Retry limit exceeded")
        key = e["model_name"], e["case_id"]
        if e["attempt_index"] == 0 and e.get("request_sent") is True:
            first[key] = e
        if e.get("response_text") is not None:
            fields = score(
                e["response_text"], case_by_id[e["case_id"]]["expected_extraction"]
            )
            for field in (
                "json_validity",
                "amount_exact_match",
                "extraction_exact_match",
            ):
                if e[field] != fields[field]:
                    raise ValueError(f"{field} mismatch for {key}")
    with (directory / "benchmark_results.csv").open(encoding="utf-8", newline="") as f:
        table = list(csv.DictReader(f))
    if (
        len(table) != len(expected_keys)
        or {(r["model_name"], r["case_id"]) for r in table} != expected_keys
    ):
        raise ValueError("Missing or duplicate model/case row")
    if {s["model"] for s in summary["models"]} != set(models) or len(
        summary["models"]
    ) != len(models):
        raise ValueError("Benchmark summary cohort mismatch")
    for s in summary["models"]:
        rows = [e for (m, _), e in first.items() if m == s["model"]]
        counters = {
            "initial_requests": len(rows),
            "initial_successes": sum(e["success"] for e in rows),
            "initial_failures": sum(not e["success"] for e in rows),
            "amount_exact_count": sum(
                e.get("amount_exact_match") is True for e in rows
            ),
            "extraction_exact_count": sum(
                e.get("extraction_exact_match") is True for e in rows
            ),
        }
        if any(s[k] != value for k, value in counters.items()):
            raise ValueError(f"Benchmark summary counters disagree for {s['model']}")
        for field in reporting.MEASURES:
            values = [row[field] for row in rows if row.get(field) is not None]
            saved = s["stats"][field]
            if saved["n"] != len(values):
                raise ValueError(f"{field} sample count mismatch for {s['model']}")
            if not values:
                if any(value is not None for k, value in saved.items() if k != "n"):
                    raise ValueError(f"{field} must be null when unobserved")
            elif (
                not math.isclose(saved["mean"], statistics.mean(values))
                or saved["min"] != min(values)
                or saved["max"] != max(values)
                or saved["median"] != statistics.median(values)
            ):
                raise ValueError(f"{field} statistics mismatch for {s['model']}")
    for key in ("initial_requests", "initial_successes", "initial_failures"):
        if summary[key] != sum(s[key] for s in summary["models"]):
            raise ValueError(f"Pooled {key} mismatch")
    if len(first) != summary["initial_requests"]:
        raise ValueError("Unexpected number of observed first requests")
    estimates = summary["runtime_estimates_s"]
    for count in (100, 200, 500, 1000):
        subtotal = [
            row["estimated_s"] for row in estimates if row["n_per_model"] == count
        ]
        if len(subtotal) != len(models):
            raise ValueError(f"Incomplete estimate coverage for n={count}")
        expected_s = sum(subtotal) if None not in subtotal else None
        saved_s = summary["sequential_estimates_s"][str(count)]
        if saved_s != expected_s:
            raise ValueError(f"Inconsistent sequential estimate for n={count}")
    figures = sorted((directory / "figures").glob("*.svg"))
    if len(figures) != 6:
        raise ValueError("Expected six SVG figures")
    for fig in figures:
        ET.parse(fig)
    if require_complete and (set(first) != expected_keys or not summary["completed"]):
        raise ValueError(
            f"Complete execution required; {len(first)}/{len(expected_keys)} observed"
        )
    if require_complete:
        warmed = set()
        for e in events:
            if (
                e["kind"] == "attempt_result"
                and e["phase"] == "warmup"
                and e.get("request_sent")
            ):
                warmed.add(e["model_name"])
            if (
                e["kind"] == "attempt_started"
                and e["phase"] == "benchmark"
                and e["model_name"] not in warmed
            ):
                raise ValueError(f"Missing warmup before {e['model_name']} measurement")
    if not manifest["source_dirty"]:
        for path, sha in manifest["source_files_sha256"].items():
            data = subprocess.check_output(
                ["git", "show", f"{manifest['git_commit']}:{path}"],
                cwd=ROOT,
            )
            if digest(data.replace(b"\r\n", b"\n")) != sha:
                raise ValueError(f"Recorded source mismatch: {path}")
    return {
        "run_id": manifest["run_id"],
        "first_requests": len(first),
        "expected_first_requests": len(expected_keys),
        "initial_successes": summary["initial_successes"],
        "initial_failures": summary["initial_failures"],
        "figures": len(figures),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--require-complete", action="store_true")
    args = parser.parse_args()
    try:
        print(json.dumps(verify(args.directory, args.require_complete), indent=2))
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"{exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
