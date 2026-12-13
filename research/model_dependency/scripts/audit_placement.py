"""Compare /api/ps placement with primary runner layer counts; export no raw logs."""

from __future__ import annotations

import argparse
import json
import os
import re
from datetime import datetime
from pathlib import Path

from .storage import read_jsonl, write_csv, write_text

LOAD = re.compile(r'^time=(\S+).*msg="loading model via llama-server"')
ARCH = re.compile(r"general\.architecture\s+str\s*=\s*(\S+)")
LAYERS = re.compile(r"load_tensors: offloaded (\d+)/(\d+) layers to GPU")
BUFFER = re.compile(
    r"load_tensors:\s+(CUDA0|CUDA_Host|CPU(?:_Mapped)?) model buffer size\s*=\s*([\d.]+) MiB"
)


def windows(path: Path) -> list[dict]:
    """A single runner can load a primary model plus auxiliary components."""
    loads = []
    current = None
    tensor_set = None
    with path.open(encoding="utf-8", errors="replace") as log:
        for line in log:
            loading = LOAD.search(line)
            if loading:
                current = {"time": datetime.fromisoformat(loading[1]), "sets": []}
                loads.append(current)
                tensor_set = None
            if current is None:
                continue
            arch = ARCH.search(line)
            if arch:
                tensor_set = {"architecture": arch[1], "buffers_mib": {}}
                current["sets"].append(tensor_set)
            if tensor_set is None:
                continue
            layers, buffer = LAYERS.search(line), BUFFER.search(line)
            if layers:
                tensor_set.update(
                    gpu_layers=int(layers[1]), total_layers=int(layers[2])
                )
            if buffer:
                tensor_set["buffers_mib"][buffer[1]] = float(buffer[2])
    return loads


def audit(directory: Path, log_path: Path) -> list[dict]:
    loads = windows(log_path)
    events = read_jsonl(directory / "benchmark_events.jsonl")
    inventory = json.loads((directory / "model_inventory.json").read_bytes())["models"]
    starts = {e["attempt_id"]: e for e in events if e["kind"] == "attempt_started"}
    placements = {
        (e["model_name"], e["phase"]): e["processor"]
        for e in events
        if e["kind"] == "model_placement"
    }
    rows = []
    for e in events:
        if (
            e["kind"] != "attempt_result"
            or e["phase"] not in ("preflight", "warmup")
            or not e.get("request_sent")
        ):
            continue
        start = datetime.fromisoformat(starts[e["attempt_id"]]["recorded_at"])
        end = datetime.fromisoformat(e["recorded_at"])
        matches = [entry for entry in loads if start <= entry["time"] <= end]
        entry = matches[0] if len(matches) == 1 else {}
        tensor_sets = entry.get("sets", [])
        primary = tensor_sets[0] if tensor_sets else {}
        model = e["model_name"]
        arch = inventory[model]["architecture"]
        if primary.get("architecture") != arch:
            primary = {}
        count, total = primary.get("gpu_layers"), primary.get("total_layers")
        inferred = (
            ("CPU" if count == 0 else ("GPU" if count == total else "CPU+GPU"))
            if count is not None
            else None
        )
        rows.append(
            {
                "run_id": e["run_id"],
                "phase": e["phase"],
                "attempt_id": e["attempt_id"],
                "model": model,
                "matched_loads": len(matches),
                "runner_load_at": entry["time"].isoformat() if primary else None,
                "primary_architecture": primary.get("architecture"),
                "primary_gpu_layers": count,
                "primary_layers": total,
                "primary_cuda0_buffer_mib": primary.get("buffers_mib", {}).get("CUDA0"),
                "primary_cuda_host_buffer_mib": primary.get("buffers_mib", {}).get(
                    "CUDA_Host"
                ),
                "primary_reported_placement": inferred,
                "api_reported_placement": placements.get(
                    (model, "preflight" if e["phase"] == "preflight" else "benchmark")
                ),
                "auxiliary_architectures": (
                    [t["architecture"] for t in tensor_sets[1:]] if primary else None
                ),
            }
        )
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument(
        "--log",
        type=Path,
        default=Path(os.getenv("LOCALAPPDATA", ".")) / "Ollama/server.log",
    )
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    rows = audit(args.directory, args.log)
    args.output.mkdir(parents=True, exist_ok=True)
    write_csv(args.output / "runner_placement_audit.csv", rows)
    lines = [
        "# Ollama 배치 교차검증",
        "",
        "생성 요청의 시작–응답 시각 안에서 러너의 타임스탬프가 일치하고 첫 tensor set의 architecture가 모델 인벤토리와 일치할 때만 주 모델의 오프로딩 행을 추출했다. 원본 로그, 로컬 경로 및 시스템 식별 문자열은 기록하지 않았다.",
        "`/api/ps`의 `size_vram/size` 분류와 주 GGUF의 `load_tensors: offloaded X/Y layers to GPU`는 다른 관측이다.",
        "",
        "| 단계 | 모델 | 주 모델 GPU 층/전체 | 주 모델 | API |",
        "|---|---|---:|---|---|",
    ]
    lines.extend(
        f"| {r['phase']} | {r['model']} | {r['primary_gpu_layers']}/{r['primary_layers']} | "
        f"{r['primary_reported_placement']} | {r['api_reported_placement']} |"
        for r in rows
    )
    lines.extend(
        [
            "",
            "Gemma에서 서로 다른 배치가 관측되면 주 모델의 일부 오프로딩을 근거로 해석한다. "
            "같은 러너에 `gemma4-assistant` 보조 모델이 기록되지만 `/api/ps`가 어느 구성요소에 기반하는지는 확정하지 않는다. "
            "이 추출은 레이어 수이며 CPU/GPU 작업량이나 메모리 점유 비율 추정치는 아니다.",
        ]
    )
    write_text(args.output / "runner_placement_audit_ko.md", "\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
