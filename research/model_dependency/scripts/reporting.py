"""Derive CSV, descriptive statistics, projections and SVGs from the journal."""

from __future__ import annotations

import json
import statistics
from html import escape
from pathlib import Path

from .local import SPECS
from .storage import digest, read_jsonl, write_csv, write_json, write_text

MEASURES = (
    "total_latency",
    "model_load_time",
    "prompt_processing_time",
    "generation_time",
    "tokens_per_second",
    "input_tokens",
    "output_tokens",
    "CPU_usage",
    "RAM_peak",
    "GPU_usage",
    "VRAM_peak",
    "ollama_CPU_usage",
    "ollama_RAM_peak",
    "ollama_GPU_usage",
    "ollama_VRAM_peak",
)
ATTEMPT_FIELDS = (
    *MEASURES,
    "json_validity",
    "schema_validity",
    "extraction_exact_match",
    "amount_exact_match",
    "finish_reason",
    "timeout",
    "error_type",
    "setting",
    "thinking_chars",
    "thinking_tokens",
    "resource_sample_interval_s",
    "resource_sample_count",
    "ollama_total_duration",
)


def stats(values: list[float]) -> dict:
    """Return mean, median, linear p95, extrema and sample SD."""
    if not values:
        return dict(
            n=0, mean=None, median=None, p95=None, min=None, max=None, stdev=None
        )
    values = sorted(values)
    position = (len(values) - 1) * 0.95
    lower = int(position)
    p95 = values[lower] + (position - lower) * (
        values[min(lower + 1, len(values) - 1)] - values[lower]
    )
    return dict(
        n=len(values),
        mean=statistics.mean(values),
        median=statistics.median(values),
        p95=p95,
        min=values[0],
        max=values[-1],
        stdev=statistics.stdev(values) if len(values) > 1 else None,
    )


def display(value: float | None, precision: int = 2) -> str:
    return "—" if value is None else f"{value:,.{precision}f}"


def preflight(
    directory: Path, manifest: dict, host: dict, models: dict, events: list[dict]
) -> None:
    rows = []
    for model in manifest["settings"]["models"]:
        model_events = [
            e
            for e in events
            if e.get("model_name") == model and e["phase"] == "preflight"
        ]
        attempts = [e for e in model_events if e["kind"] == "attempt_result"]
        first = attempts[0] if attempts else {}
        last = attempts[-1] if attempts else {}
        loaded = next(
            (e for e in reversed(model_events) if e["kind"] == "model_placement"), {}
        )
        completed = next(
            (e for e in reversed(model_events) if e["kind"] == "model_completed"), {}
        )
        row = {
            "model": model,
            **models[model],
            "attempts": len(attempts),
            "json_schema_success": last.get("schema_validity"),
            "probe_exact": last.get("extraction_exact_match"),
            "first_error": first.get("error_type"),
            "final_error": completed.get("error_type", last.get("error_type")),
            "cold_load_s": first.get("model_load_time"),
            "first_wall_s": first.get("total_latency"),
            "final_setting": last.get("setting"),
            "first_think": first.get("options", {}).get("think"),
            "final_think": last.get("options", {}).get("think"),
            "processor": loaded.get("processor"),
            "resident_size_bytes": loaded.get("resident_size_bytes"),
            "resident_vram_bytes": loaded.get("resident_vram_bytes"),
            "effective_context_length": loaded.get("effective_context_length"),
            "oom_observed": any(
                item["error_type"] == "out_of_memory" for item in attempts
            ),
        }
        rows.append(row)
    gpu = (host["gpus"] or [{}])[0]
    observed = {
        **host,
        "gpu_name": gpu.get("name"),
        "vram_mib": gpu.get("vram_mib"),
        "driver": gpu.get("driver"),
        "ollama_server_version": host["ollama"]["version"],
    }
    lines = [
        "# Phase 0 — 실행환경 사전검증",
        "",
        f"- 실행: `{manifest['run_id']}`",
        f"- OS: `{host['platform']}` / CPU: `{host['cpu_name']}` / Python: `{host['python']}`",
        f"- CPU 기대 제품명: Intel Core i5-12400F / 일치: {'예' if 'i5-12400F' in (host['cpu_name'] or '') else '아니요 또는 미확인'}",
        f"- 로컬 API: `{host['ollama']['endpoint']}` / 오류: `{host['ollama']['error_type']}`",
        "",
        "| 항목 | 요청 사양 | 수집 사양 |",
        "|---|---|---|",
        *[f"| {k} | {v} | {observed.get(k)} |" for k, v in SPECS.items()],
        "",
        "| 모델 | JSON 스키마 통과 | 최초 로딩(초) | 배치 | 최초/최종 오류 |",
        "|---|---|---:|---|---|",
        *[
            f"| {r['model']} | {r['json_schema_success']} | {display(r['cold_load_s'])} | "
            f"{r['processor'] or '—'} | {r['first_error'] or '—'} / {r['final_error'] or '—'} |"
            for r in rows
        ],
        "",
        "로딩은 `/api/generate`의 `load_duration`, 배치는 `/api/ps`의 "
        "`size_vram/size` 기준이다. 디스크 캐시까지 비운 상태는 아니다.",
        "모델 상세와 전체 digest는 `model_inventory.json`에 있다. 누락/GPU 미측정은 빈 CSV 필드 또는 JSON null이다.",
    ]
    write_csv(directory / "preflight_results.csv", rows)
    write_text(directory / "preflight_report_ko.md", "\n".join(lines) + "\n")


def summarize(
    manifest: dict, inventory: dict, cases: list[dict], events: list[dict]
) -> tuple[list[dict], list[dict]]:
    """Make one row per required cell, even when it has no recorded attempt."""
    results, summaries = [], []
    for model in manifest["settings"]["models"]:
        info = inventory[model]
        phase_events = [
            e
            for e in events
            if e.get("model_name") == model and e["phase"] == "benchmark"
        ]
        attempts = [e for e in phase_events if e["kind"] == "attempt_result"]
        completion = next(
            (e for e in reversed(phase_events) if e["kind"] == "model_completed"), {}
        )
        device = next(
            (e for e in reversed(phase_events) if e["kind"] == "model_placement"), {}
        )
        if completion.get("error_type"):
            absent_status = "skipped"
        else:
            absent_status = "missing"
        model_rows = []
        for case in cases:
            history = [e for e in attempts if e["case_id"] == case["case_id"]]
            first = history[0] if history else {}
            last = history[-1] if history else {}
            model_rows.append(
                {
                    "run_id": manifest["run_id"],
                    "case_id": case["case_id"],
                    "model_name": model,
                    "model_digest": info["digest"],
                    "model_parameters": info["parameters"],
                    "model_architecture": info["architecture"],
                    "quantization": info["quantization"],
                    "context_length": info["context_length"],
                    "requested_context_length": manifest["settings"]["num_ctx"],
                    "effective_context_length": device.get("effective_context_length"),
                    "processor": device.get("processor"),
                    "prompt_hash": case["prompt_hash"],
                    "document_hash": case["document_hash"],
                    "scenario": case["scenario"],
                    "document_requested_amount": case["expected_extraction"][
                        "requested_amount"
                    ],
                    "policy_payable_amount": case["policy_payable_amount"],
                    "first_outcome": (
                        (
                            "success"
                            if first["success"]
                            else (
                                "unknown"
                                if first.get("request_sent") is None
                                else "failure"
                            )
                        )
                        if first
                        else absent_status
                    ),
                    "final_outcome": (
                        ("success" if last["success"] else "failure")
                        if last
                        else absent_status
                    ),
                    "first_request_sent": first.get("request_sent"),
                    "thinking": first.get("options", {}).get("think"),
                    "retry_count": max(0, len(history) - 1),
                    "retry_wall_s": (
                        sum(e.get("total_latency", 0) for e in history[1:])
                        if history
                        else None
                    ),
                    **{k: first.get(k) for k in ATTEMPT_FIELDS},
                    "error_type": first.get("error_type", completion.get("error_type")),
                    "final_attempt_id": last.get("attempt_id"),
                    "final_thinking": last.get("options", {}).get("think"),
                    **{f"final_{k}": last.get(k) for k in ATTEMPT_FIELDS},
                    "extracted_amount": (first.get("extracted_fields") or {}).get(
                        "requested_amount"
                    ),
                }
            )
        results.extend(model_rows)
        observed = [r for r in model_rows if r["first_request_sent"] is True]
        successes = [r for r in observed if r["first_outcome"] == "success"]
        retries = [
            e
            for e in attempts
            if e["attempt_index"] > 0 and e.get("request_sent") is True
        ]
        warm = [
            e
            for e in events
            if e.get("model_name") == model
            and e["kind"] == "attempt_result"
            and e["phase"] == "warmup"
            and e.get("request_sent") is True
        ]
        failed = [r for r in observed if r["first_outcome"] == "failure"]
        count = len(observed)
        exact = sum(r["extraction_exact_match"] is True for r in observed)
        amount = sum(r["amount_exact_match"] is True for r in observed)
        timings = {
            measure: stats([r[measure] for r in observed if r[measure] is not None])
            for measure in MEASURES
        }
        measured_retry = sum(e.get("total_latency", 0) for e in retries)
        missing = sum(r["first_outcome"] == "missing" for r in model_rows)
        summaries.append(
            {
                "model": model,
                "processor": device.get("processor"),
                "expected": len(cases),
                "initial_requests": count,
                "initial_successes": len(successes),
                "initial_failures": len(failed),
                "unknown_dispatch": sum(
                    r["first_outcome"] == "unknown" for r in model_rows
                ),
                "skipped": sum(r["first_outcome"] == "skipped" for r in model_rows),
                "missing": missing,
                "final_successes": sum(
                    r["final_outcome"] == "success" for r in model_rows
                ),
                "retries": len(retries),
                "modified_retries": sum(
                    e["setting"] == "modified_settings_retry" for e in retries
                ),
                "warmup_attempts": len(warm),
                "warmup_successes": sum(e["success"] for e in warm),
                "warmup_wall_s": (
                    sum(e["total_latency"] for e in warm) if warm else None
                ),
                "model_control_wall_s": (
                    sum(
                        e.get("wall_seconds", 0)
                        for e in phase_events
                        if e["kind"] == "model_control"
                    )
                    if count
                    else None
                ),
                "error_type_counts": {
                    error: sum(r["error_type"] == error for r in model_rows)
                    for error in sorted({r["error_type"] for r in model_rows} - {None})
                },
                "success_rate": len(successes) / count if count else None,
                "failure_rate": len(failed) / count if count else None,
                "extraction_exact_match_rate": exact / count if count else None,
                "amount_exact_match_rate": amount / count if count else None,
                "extraction_exact_count": exact,
                "amount_exact_count": amount,
                "first_success_wall_s": (
                    sum(
                        r["total_latency"]
                        for r in successes
                        if r["total_latency"] is not None
                    )
                    if count
                    else None
                ),
                "first_failure_wall_s": (
                    sum(
                        r["total_latency"]
                        for r in failed
                        if r["total_latency"] is not None
                    )
                    if count
                    else None
                ),
                "retry_success_wall_s": (
                    sum(e["total_latency"] for e in retries if e["success"])
                    if count
                    else None
                ),
                "retry_failure_wall_s": (
                    sum(e["total_latency"] for e in retries if not e["success"])
                    if count
                    else None
                ),
                "retry_wall_s": measured_retry if count else None,
                "stats": timings,
            }
        )
    return results, summaries


def validate(
    cases: list[dict], events: list[dict], manifest: dict, host: dict, inventory: dict
) -> None:
    """Reject missing/duplicate identity and mismatches against run hashes."""
    computed = {
        "config_sha256": digest(manifest["settings"]),
        "data_sha256": digest(cases),
        "host_sha256": digest(host),
        "inventory_sha256": digest(inventory),
        "source_sha256": digest(manifest["source_files_sha256"]),
    }
    if (
        computed != manifest["condition"]
        or manifest["run_id"] != f"phase01-{digest(computed)[:24]}"
    ):
        raise ValueError(
            "Dataset, settings, source metadata, inventory or environment hash mismatch"
        )
    case_ids = {c["case_id"] for c in cases}
    if len(case_ids) != manifest["case_count"] or len(case_ids) != len(cases):
        raise ValueError("Missing or duplicate case IDs")
    starts, results, keys = {}, set(), set()
    for index, e in enumerate(events, 1):
        if e["seq"] != index or e["run_id"] != manifest["run_id"]:
            raise ValueError("Incomplete or mismatched event sequence")
        if e["kind"] not in {"attempt_started", "attempt_result"}:
            continue
        key = (e["phase"], e["model_name"], e["case_id"], e["attempt_index"])
        if e["model_name"] not in inventory["models"] or (
            e["phase"] == "benchmark" and e["case_id"] not in case_ids
        ):
            raise ValueError("Unexpected model or case in event journal")
        attempt = e["attempt_id"]
        if e["kind"] == "attempt_started":
            if attempt in starts or key in keys:
                raise ValueError("Duplicate attempt")
            starts[attempt] = key
            keys.add(key)
        else:
            if attempt in results or starts.get(attempt) != key:
                raise ValueError("Result without a matching attempt start")
            results.add(attempt)
    if any(e["kind"] == "run_completed" for e in events) and set(starts) != results:
        raise ValueError("Completed run has unresolved attempts")


def projections(summaries: list[dict]) -> tuple[list[dict], dict]:
    """Scale observed success/failure/retry time with a fixed one-model setup cost."""
    rows, totals = [], {}
    for n in (100, 200, 500, 1000):
        subtotal = []
        for s in summaries:
            count = s["initial_requests"]
            weight = n / count if count == s["expected"] else None
            columns = {
                key: (
                    s[key] * weight
                    if weight is not None and s[key] is not None
                    else None
                )
                for key in (
                    "first_success_wall_s",
                    "first_failure_wall_s",
                    "retry_success_wall_s",
                    "retry_failure_wall_s",
                )
            }
            fixed = [s["warmup_wall_s"], s["model_control_wall_s"]]
            values = [*columns.values(), *fixed]
            projected = sum(values) if None not in values else None
            subtotal.append(projected)
            rows.append(
                {
                    "n_per_model": n,
                    "model": s["model"],
                    **columns,
                    "warmup_s": fixed[0],
                    "model_control_s": fixed[1],
                    "estimated_s": projected,
                }
            )
        totals[str(n)] = sum(subtotal) if None not in subtotal else None
    return rows, totals


def figures(directory: Path, summaries: list[dict]) -> None:
    """Draw small SVG figures without a separate graphics dependency."""
    charts = [
        (
            "01_latency",
            "Mean first-request wall time (s)",
            [("Ollama request", "total_latency", 1)],
        ),
        (
            "02_generation",
            "Mean generation speed (tokens/s)",
            [("Token rate", "tokens_per_second", 1)],
        ),
        (
            "03_memory",
            "Mean of sampled request peaks (GiB)",
            [
                ("System RAM", "RAM_peak", 2**30),
                ("Ollama process RSS", "ollama_RAM_peak", 2**30),
                ("System VRAM", "VRAM_peak", 1024),
                ("Ollama process VRAM", "ollama_VRAM_peak", 1024),
            ],
        ),
        (
            "04_extraction_accuracy",
            "Exact extraction (% of first requests)",
            [("Exact", "extraction_exact_match_rate", 0.01)],
        ),
        (
            "05_amount_accuracy",
            "Exact requested amount (% of first requests)",
            [("Exact", "amount_exact_match_rate", 0.01)],
        ),
        (
            "06_success_failure",
            "Protocol success and failure (% of first requests)",
            [
                ("Success", "success_rate", 0.01),
                ("Failure", "failure_rate", 0.01),
            ],
        ),
    ]
    path = directory / "figures"
    path.mkdir(exist_ok=True)
    colors = ("#006a83", "#b25328", "#577340", "#655094")
    for filename, title, series in charts:
        values = [
            [s["stats"][k]["mean"] if k in s["stats"] else s[k] for _, k, _ in series]
            for s in summaries
        ]
        height = 115 + len(summaries) * (22 * len(series) + 12)
        maximum = (
            100
            if series[0][2] == 0.01
            else max(
                (
                    v / spec[2]
                    for row in values
                    for v, spec in zip(row, series)
                    if v is not None
                ),
                default=0,
            )
        )
        svg = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="810" height="{height}" role="img">',
            f"<title>{escape(title)}</title>",
            '<rect width="100%" height="100%" fill="#fff"/>',
            '<g fill="#183444" font-family="sans-serif" font-size="13">',
            f'<text x="18" y="30" font-size="20">{escape(title)}</text>',
        ]
        for j, (legend, _, _) in enumerate(series):
            x = 18 + j * 194
            svg.append(
                f'<text x="{x}" y="56" fill="{colors[j]}">{escape(legend)}</text>'
            )
        for i, (summary, row) in enumerate(zip(summaries, values)):
            top = 76 + i * (22 * len(series) + 12)
            svg.append(f'<text x="18" y="{top + 14}">{escape(summary["model"])}</text>')
            for j, (value, (_, _, scale)) in enumerate(zip(row, series)):
                y = top + j * 22
                if value is None:
                    svg.append(f'<text x="190" y="{y + 13}">N/A</text>')
                    continue
                value /= scale
                width = value / (maximum or 1) * 510
                svg.append(
                    f'<rect x="190" y="{y}" width="{width:.2f}" height="15" fill="{colors[j]}"/>'
                )
                svg.append(
                    f'<text x="{197 + width:.2f}" y="{y + 13}">{value:.2f}</text>'
                )
        svg.append("</g></svg>")
        write_text(path / f"{filename}.svg", "\n".join(svg) + "\n")


def benchmark_reports(
    directory: Path,
    manifest: dict,
    summaries: list[dict],
    totals: dict,
    rows: list[dict],
) -> None:
    lines = [
        "# Phase 1 — 동일 합성 문서 추출 벤치마크",
        "",
        f"- 실행 ID: `{manifest['run_id']}` / seed: `{manifest['data_seed']}`",
        f"- 시작: `{manifest['started_at']}` / 종료: `{manifest['ended_at']}`",
        f"- 최초 요청: {sum(s['initial_requests'] for s in summaries)}/{manifest['expected_initial_requests']}; 성공 {sum(s['initial_successes'] for s in summaries)}, 실패 {sum(s['initial_failures'] for s in summaries)}.",
        "",
        "| 모델 | 성공/실패/실측 | 최종 성공 | 재시도/워밍업 | 평균 초 | tok/s | CPU 전체/Ollama % | RAM 전체/Ollama GiB | GPU 전체 % | VRAM 전체/Ollama MiB | 금액 일치 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for s in summaries:
        m = {k: v["mean"] for k, v in s["stats"].items()}
        gib = [
            m[k] / 2**30 if m[k] is not None else None
            for k in ("RAM_peak", "ollama_RAM_peak")
        ]
        lines.append(
            f"| {s['model']} | {s['initial_successes']}/{s['initial_failures']}/{s['initial_requests']} | "
            f"{s['final_successes']} | {s['retries']}/{s['warmup_attempts']} | {display(m['total_latency'])} | "
            f"{display(m['tokens_per_second'])} | {display(m['CPU_usage'])}/{display(m['ollama_CPU_usage'])} | "
            f"{display(gib[0])}/{display(gib[1])} | {display(m['GPU_usage'])} | "
            f"{display(m['VRAM_peak'])}/{display(m['ollama_VRAM_peak'])} | {s['amount_exact_count']}/{s['initial_requests']} |"
        )
    lines.extend(
        [
            "",
            "성공은 스키마를 만족하며 길이 제한으로 중단되지 않은 응답이다. 정확도는 최초 요청 전체가 분모이며 형식 실패도 포함한다. "
            "금액 정확도는 원문 요청액을 기준으로 한다. 약관 정답 지급액은 별도 필드이며 지급·정산은 실행하지 않았다.",
            "시간은 클라이언트 왕복, 처리량은 Ollama의 생성 시간/토큰 보고량 기준이다. 시간 평균에는 실패 응답도 포함한다. "
            "자원 수치는 요청별 샘플 평균(CPU/GPU) 또는 sampled peak(메모리)를 다시 요청 간 평균한 값이다.",
            "단일 GPU 호스트에서 NVIDIA 전체 값과 Ollama 프로세스 값을 구분했다. 프로세스 GPU 연산률은 미측정이며 WDDM 비공개 VRAM 카운터는 null이다.",
            "10문서 파일럿의 기술통계다. 크기·아키텍처·학습·템플릿·장치 배치를 분리한 인과 결론에는 사용할 수 없다.",
        ]
    )
    write_text(directory / "benchmark_report_ko.md", "\n".join(lines) + "\n")
    lines = [
        "# Phase 1 실측 기반 순차 실행시간 산출",
        "",
        "| 문서/모델 | 모델 | 최초 성공(h) | 최초 실패(h) | 재시도 성공(h) | 재시도 실패(h) | 워밍업/제어(h) | 예상 합계(h) |",
        "|---:|---|---:|---:|---:|---:|---:|---:|",
    ]

    def hour(value: float | None) -> str:
        return display(value / 3600, 3) if value is not None else "—"

    for r in rows:
        fixed = (
            r["warmup_s"] + r["model_control_s"]
            if None not in (r["warmup_s"], r["model_control_s"])
            else None
        )
        values = [
            r[k]
            for k in (
                "first_success_wall_s",
                "first_failure_wall_s",
                "retry_success_wall_s",
                "retry_failure_wall_s",
            )
        ]
        lines.append(
            f"| {r['n_per_model']} | {r['model']} | "
            + " | ".join(map(hour, [*values, fixed, r["estimated_s"]]))
            + " |"
        )
    lines += ["", "## 7개 모델 순차 실행"]
    lines += [
        f"- {int(n)*len(summaries):,}회 최초 요청: {hour(value)}시간"
        for n, value in totals.items()
    ]
    lines += [
        "",
        "실측 최초 성공·실패 및 재시도 시간을 각각 N/실측건수로 확대하고 모델별 워밍업·언로드 비용을 한 번 더한다. "
        "누락 모델이 있으면 전체 예상치는 계산하지 않는다. Phase 0, 샘플러 종료 대기, 디스크 I/O와 휴지기는 제외한다.",
        "시험 문서보다 긴 문서, 더 높은 문맥, 향후 정책·복구 비용은 별도 측정한다. 관측되지 않은 실패 빈도가 0이라는 뜻은 아니다.",
        "",
        "## 대형 모델",
    ]
    for s in summaries[-2:]:
        estimate = next(
            r["estimated_s"]
            for r in rows
            if r["model"] == s["model"] and r["n_per_model"] == 500
        )
        lines.append(
            f"- `{s['model']}`: {s['initial_requests']}건 실측, 최초 성공 {s['initial_successes']}건, 배치 {s['processor'] or '미확인'}, 500건 {hour(estimate)}시간. 완주 여부는 이 PC의 짧은 4K 문맥 파일럿에서의 실행 가능성을 뜻한다."
        )
    lines.append(
        "대형 모델을 제외하면 같은 계열의 규모 대비가 약해지고 자원 제약에 의한 선택 편향이 생긴다. 제외 조건과 결측을 사전등록하고, 같은 비교 문서를 유지한 완전 사례 및 자원제약 포함 결과를 함께 제시한다."
    )
    write_text(directory / "runtime_estimation.md", "\n".join(lines) + "\n")


def generate(directory: Path) -> None:
    manifest_path = directory / "reproducibility_manifest.json"
    manifest, host, inventory = [
        json.loads((directory / name).read_bytes())
        for name in (manifest_path.name, "environment.json", "model_inventory.json")
    ]
    cases = read_jsonl(directory / "benchmark_cases.jsonl")
    events = read_jsonl(directory / "benchmark_events.jsonl")
    validate(cases, events, manifest, host, inventory)
    end = next((e for e in reversed(events) if e["kind"] == "run_completed"), None)
    manifest["ended_at"] = end["recorded_at"] if end else None
    manifest["raw_files_sha256"] = {
        name: digest((directory / name).read_bytes())
        for name in (
            "benchmark_cases.jsonl",
            "benchmark_events.jsonl",
            "environment.json",
            "model_inventory.json",
        )
    }
    results, summaries = summarize(manifest, inventory["models"], cases, events)
    rows, totals = projections(summaries)
    summary = {
        "run_id": manifest["run_id"],
        "completed": end is not None,
        "coverage_complete": all(
            s["initial_requests"] == s["expected"] for s in summaries
        ),
        "expected_initial_requests": manifest["expected_initial_requests"],
        "initial_requests": sum(s["initial_requests"] for s in summaries),
        "initial_successes": sum(s["initial_successes"] for s in summaries),
        "initial_failures": sum(s["initial_failures"] for s in summaries),
        "unknown_dispatch": sum(s["unknown_dispatch"] for s in summaries),
        "skipped": sum(s["skipped"] for s in summaries),
        "missing": sum(s["missing"] for s in summaries),
        "models": summaries,
        "runtime_estimates_s": rows,
        "sequential_estimates_s": totals,
    }
    preflight(directory, manifest, host, inventory["models"], events)
    write_csv(directory / "benchmark_results.csv", results)
    write_json(directory / "benchmark_summary.json", summary)
    write_csv(
        directory / "benchmark_summary.csv",
        [
            {
                **{k: v for k, v in s.items() if k != "stats"},
                **{
                    f"{measure}_{key}": value
                    for measure, summary_stats in s["stats"].items()
                    for key, value in summary_stats.items()
                },
            }
            for s in summaries
        ],
    )
    figures(directory, summaries)
    benchmark_reports(directory, manifest, summaries, totals, rows)
    write_json(manifest_path, manifest)


def exit_code(directory: Path) -> int:
    summary = json.loads((directory / "benchmark_summary.json").read_bytes())
    return 0 if summary["coverage_complete"] else 3
