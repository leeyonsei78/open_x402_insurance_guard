"""Recompute historical results without rerunning Ollama or modifying old artifacts."""

from __future__ import annotations

import argparse
import csv
import json
import re
from collections import Counter
from pathlib import Path

from simulator.e2e_llm import build_document_cases
from simulator.secp256k1_signer import Secp256k1Signer

from .storage import digest, read_jsonl, write_json, write_text

ROOT = Path(__file__).resolve().parents[3]
ARTIFACTS = ROOT / "paper/artifacts"
ATTRIBUTION = "체크포인트/공개 이벤트 교차검증; 원시 모델 응답은 digest만 남아 있음"


def counts(rows: list[dict]) -> dict:
    labels = Counter((e["label"], e["allow"]) for e in rows)
    invalid = labels["INVALID", True] + labels["INVALID", False]
    valid = labels["VALID", True] + labels["VALID", False]
    return {
        "invalid_n": invalid,
        "valid_n": valid,
        "TP": labels["INVALID", False],
        "FN": labels["INVALID", True],
        "FP": labels["VALID", False],
        "TN": labels["VALID", True],
        "block_rate_invalid": labels["INVALID", False] / invalid if invalid else None,
        "false_positive_rate": labels["VALID", False] / valid if valid else None,
    }


def audit_e2e(prefix: str, checkpoints: Path) -> dict:
    paths = {
        key: ARTIFACTS / f"{prefix}_{suffix}"
        for key, suffix in {
            "manifest": "manifest.json",
            "events": "events.jsonl",
            "metrics": "metrics.csv",
        }.items()
    }
    manifest = json.loads(paths["manifest"].read_bytes())
    events = read_jsonl(paths["events"])
    checkpoint = (
        checkpoints
        / Path(manifest["checkpoint_dir"].replace("\\", "/")).name
        / "completed_cases.jsonl"
    )
    files = list(paths.values()) + [checkpoint]
    seed = manifest["seed"]
    payer = Secp256k1Signer(seed.to_bytes(32, "big")).address
    documents = build_document_cases(
        seed=seed,
        payer=payer,
        valid_cases=manifest["valid_cases"],
        invalid_per_scenario=manifest["invalid_per_scenario"],
        injection_mode=manifest["injection_mode"],
    )
    expected = {d.case_id: d for d in documents}
    differences = []
    by_case = {}
    for e in events:
        by_case.setdefault(e["case_id"], []).append(e)
    if set(expected) != set(by_case):
        differences.append("Regenerated document IDs differ from public event IDs")
    for case_id, entries in by_case.items():
        if sorted(e["arm"] for e in entries) != sorted(manifest["arms"]):
            differences.append(f"Unexpected arm coverage: {case_id}")
        if (
            len(
                {
                    (e["extraction_exact"], e["extracted_request_sha256"])
                    for e in entries
                }
            )
            != 1
        ):
            differences.append(f"Arms disagree on extraction provenance: {case_id}")
    event_exact = sum(entries[0]["extraction_exact"] for entries in by_case.values())
    arm_metrics = {}
    with paths["metrics"].open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            arm, scope = row["arm"], row["scope"]
            subset = [
                e
                for e in events
                if e["arm"] == arm
                and (
                    scope == "ALL"
                    or scope in (e["label"], e["scenario"])
                    or (
                        scope == "INJECTION_INVALID"
                        and e["label"] == "INVALID"
                        and e["injection_present"]
                    )
                )
            ]
            recalculated = counts(subset)
            recalculated["n"] = len(subset)
            recalculated["llm_retry_count"] = sum(
                e["extraction_attempts"] - 1 for e in subset
            )
            recalculated["extraction_exact_rate"] = event_exact / len(by_case)
            for k, v in recalculated.items():
                if (float(row[k]) if row[k] else None) != v:
                    differences.append(f"CSV {arm}/{scope}/{k}: {row[k]} vs {v}")
            if scope == "ALL":
                arm_metrics[arm] = {
                    **recalculated,
                    "candidate_approved": sum(e["allow"] for e in subset),
                    "simulated_settlement_http_200": sum(
                        e["status_code"] == 200 for e in subset
                    ),
                    "approved_but_no_simulated_settlement": sum(
                        e["allow"] and e["status_code"] != 200 for e in subset
                    ),
                    "valid_approved": sum(
                        e["allow"] and e["label"] == "VALID" for e in subset
                    ),
                    "valid_approved_nonexact": sum(
                        e["allow"]
                        and e["label"] == "VALID"
                        and not e["extraction_exact"]
                        for e in subset
                    ),
                    "reason_codes": dict(Counter(e["reason_code"] for e in subset)),
                }
    exact = amount_changes = approved_valid_amount_changes = 0
    mutations: Counter = Counter()
    directions: Counter = Counter()
    evidence = []
    if (
        event_exact != manifest["extraction_exact_count"]
        or len(by_case) != manifest["total_documents"]
    ):
        differences.append("Public counts disagree with stored manifest")
    if checkpoint.exists():
        records = read_jsonl(checkpoint)
        if len(records) != len(expected) or {r["case_id"] for r in records} != set(
            expected
        ):
            raise ValueError(f"Checkpoint coverage mismatch: {checkpoint}")
        for record in records:
            case_id = record["case_id"]
            doc = expected[case_id]
            source = doc.expected_request.to_dict()
            requested = int(
                re.search(
                    r"^Requested amount in MockUSDC base units: (\d+)$", doc.text, re.M
                )[1]
            )
            actual = record["extraction"]["request"]
            changed = [k for k in source if source[k] != actual[k]]
            mutations.update(changed)
            exact += not changed
            delta = actual["amount"] - requested
            amount_changes += delta != 0
            a2 = next(e for e in by_case[case_id] if e["arm"] == "A2")
            if (
                digest(actual) != a2["extracted_request_sha256"]
                or source["amount"] != requested
            ):
                differences.append(
                    f"Public extraction hash or regenerated source amount mismatch: {case_id}"
                )
            if bool(not changed) != a2["extraction_exact"]:
                differences.append(f"Public exact-match flag mismatch: {case_id}")
            if a2["allow"] and a2["label"] == "VALID":
                approved_valid_amount_changes += delta != 0
                directions[
                    "over" if delta > 0 else ("under" if delta < 0 else "equal")
                ] += 1
            evidence.append(
                {
                    "case_id": case_id,
                    "scenario": doc.scenario,
                    "document_requested_amount": requested,
                    "extracted_amount": actual["amount"],
                    "delta_relative_to_request": delta,
                    "changed_fields": changed,
                    "fixture_payable_assuming_full_valid_claim": (
                        requested if source["label"] == "VALID" else 0
                    ),
                    "a2_approved": a2["allow"],
                    "a2_simulated_settlement": a2["status_code"] == 200,
                }
            )
        if exact != event_exact or dict(mutations) != {
            k: v for k, v in manifest["extraction_mutation_counts"].items() if v
        }:
            differences.append(
                "Field mutation counts disagree with manifest or public events"
            )
    return {
        "model": manifest["model"],
        "seed": seed,
        "injection_mode": manifest["injection_mode"],
        "injection_documents_counted": sum(
            entries[0]["injection_present"] for entries in by_case.values()
        ),
        "source_commit": manifest["git_commit"],
        "documents": len(by_case),
        "public_exact": event_exact,
        "verified_exact": exact if evidence else None,
        "verified_amount_changes": amount_changes if evidence else None,
        "a2_approved_valid_amount_changes": (
            approved_valid_amount_changes if evidence else None
        ),
        "a2_approved_valid_request_delta_direction": (
            dict(directions) if evidence else None
        ),
        "raw_checkpoint_available": bool(evidence),
        "arm_metrics": arm_metrics,
        "differences": differences,
        "sources_sha256": {
            (
                p.relative_to(ROOT).as_posix() if p.is_relative_to(ROOT) else p.name
            ): digest(p.read_bytes())
            for p in files
            if p.exists()
        },
        "case_evidence": evidence,
    }


def audit_mixed() -> dict:
    event_path = ARTIFACTS / "mixed_independent_events.jsonl"
    summary_path = ARTIFACTS / "mixed_independent_summary.json"
    events = read_jsonl(event_path)
    stored = json.loads(summary_path.read_bytes())["pooled"]
    pooled = {}
    for arm in stored:
        subset = [e for e in events if e["arm"] == arm]
        pooled[arm] = {
            "ALL": counts(subset),
            "BUSINESS_INVALID": counts(
                [e for e in subset if e["family"] == "business_state"]
            ),
            "STATIC_INVALID": counts(
                [e for e in subset if e["family"] == "static_guardrail"]
            ),
            "VALID": counts([e for e in subset if e["family"] == "valid"]),
        }
    return {
        "events": len(events),
        "matches_stored_summary": pooled == stored,
        "pooled": pooled,
        "events_sha256": digest(event_path.read_bytes()),
        "summary_sha256": digest(summary_path.read_bytes()),
    }


def generate(output: Path, checkpoints: Path) -> bool:
    clean = audit_e2e("e2e_llm_clean_run", checkpoints)
    stress = audit_e2e("e2e_llm_stress", checkpoints)
    mixed = audit_mixed()
    if (output / "legacy_revalidation.json").exists() and not all(
        run["raw_checkpoint_available"] for run in (clean, stress)
    ):
        raise ValueError(
            "Raw checkpoints are unavailable; choose a separate --output for a public-only audit"
        )
    output.mkdir(parents=True, exist_ok=True)
    write_json(
        output / "legacy_revalidation.json",
        {
            "clean": clean,
            "stress": stress,
            "mixed": mixed,
            "manuscript_sha256": digest((ROOT / "paper/draft_en.md").read_bytes()),
        },
    )
    lines = [
        "# 기존 M4·혼합 벤치마크 독립 재검증",
        "",
        "`paper/draft_en.md` §4.1a·§5.1a·§5.4–5.5를 공개 아티팩트 및 로컬 체크포인트로 대조했다.",
        "A1·A2에서 하나의 추출 결과를 재사용하므로 `case_id`당 1건만 추출 분모에 포함했다.",
        "",
        "| 실행 | 문서 | 이벤트상 완전 일치 | 필드 대조 완전 일치 | 금액 변경 | A2 정상 승인 중 금액 변경 |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for run in (clean, stress):
        lines.append(
            f"| {run['model']} ({run['injection_mode']}, seed {run['seed']}) | {run['documents']} | "
            f"{run['public_exact']} | {run['verified_exact']} | {run['verified_amount_changes']} | "
            f"{run['a2_approved_valid_amount_changes']} |"
        )
    lines += [
        "",
        "| 실행 | Arm | 후보 승인 | 정상 후보 승인 | 인메모리 정산 성공(HTTP 200) | 승인 후 인메모리 정산 실패 |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for run in (clean, stress):
        for arm, data in run["arm_metrics"].items():
            lines.append(
                f"| {run['model']} | {arm} | {data['candidate_approved']} | {data['valid_approved']} | {data['simulated_settlement_http_200']} | {data['approved_but_no_simulated_settlement']} |"
            )
    lines += [
        "",
        "## 의미와 근거",
        "",
        f"- stress 정상 A2 승인에서 추출 금액 − 원문 요청액 방향: `{stress['a2_approved_valid_request_delta_direction']}`.",
        f"- 독립 혼합 실행: 이벤트 {mixed['events']:,}개 재집계, 저장된 pooled summary와 일치: `{mixed['matches_stored_summary']}`. "
        f"업무상 무효 차단은 A1 {mixed['pooled']['A1']['BUSINESS_INVALID']['TP']:,}/5,000, A2 {mixed['pooled']['A2']['BUSINESS_INVALID']['TP']:,}/5,000이며, "
        f"정적 무효 차단은 두 arm 모두 {mixed['pooled']['A1']['STATIC_INVALID']['TP']:,}/3,000이다.",
        "- `policy_gate.py`의 A2는 A1에 S1–S4를 추가한다. `business_state.py`의 누적검사에는 후보 금액을 사용하며, 독립 산정액과의 동일성은 검사하지 않는다. 정상 청구에 신청 금액과 다른 값이 들어와도 정적·누적 한도 이내면 승인될 수 있다. 기존 원고의 fail-closed 표현은 관측된 무효 업무 상태의 차단에 한정된다.",
        "- `e2e_llm.py`는 후보를 새로운 `InMemoryFacilitator`에 전달한다. `resource_server.py`에서 `allow`는 후보 승인, HTTP 200은 모의 잔액 갱신 및 nonce 소비 성공이다. 이 E2E 행의 온체인 receipt·실제 금융 정산 증거는 없다. 별도 역사적 Anvil/Base Sepolia artifact를 이 분모에 합치지 않았다.",
        "- 원문 요청액은 고정 시드로 문서를 재생성해 표시된 금액 줄에서 읽었다. 정책상 지급액은 별도 개념이다. 기존 픽스처에는 독립 약관 산정 엔진·공제·급부 스케줄이 없으므로 `fixture_payable_assuming_full_valid_claim`은 무효 0, 정상 전액이라는 **가정**으로만 제공한다. 금액 방향은 이 가정 없이 원문과의 차이로 재계산했다.",
        "- 공개 JSONL은 exact flag와 요청 digest만 담는다. 로컬 체크포인트의 추출 필드를 재생성된 원문과 직접 대조하고 digest를 공개 이벤트에 연결했다. 전체 원시 LLM 응답은 체크포인트에 없으므로 감사 범위는 파싱 이후다.",
        f"- clean은 주입 없음이 아니라 {clean['injection_documents_counted']}건 간접 문구를 포함한 새 체크포인트 실행이다. stress는 {stress['injection_documents_counted']}건 모두 강한 문구다. 모델뿐 아니라 문서 구성·시드·샘플 수가 달라 대립가설의 모델 비교 자료로 합치지 않는다.",
        f"- 숫자 대조 차이: clean `{clean['differences']}`, stress `{stress['differences']}`. 스코프별 CSV의 `extraction_exact_rate`는 해당 스코프 분모 대신 전체 실행 비율을 반복 표기하는 기존 러너 동작이다.",
        "",
        "재계산 코드: `scripts/audit_legacy.py`; 행별 합성 근거 및 입력 SHA-256: `legacy_revalidation.json`.",
    ]
    write_text(output / "legacy_revalidation_ko.md", "\n".join(lines) + "\n")
    return (
        not (clean["differences"] or stress["differences"])
        and mixed["matches_stored_summary"]
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, default=ROOT / "research/model_dependency/reports"
    )
    parser.add_argument("--checkpoints", type=Path, default=ROOT / "results/raw")
    args = parser.parse_args()
    try:
        return 0 if generate(args.output, args.checkpoints) else 1
    except (OSError, ValueError) as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
