"""Build the pilot data and independently adjudicate synthetic policy facts."""

from __future__ import annotations

import json
import random
from dataclasses import asdict
from datetime import date

from simulator.mixed_scenario import BUSINESS_CLASSES, build_mixed_case

from .storage import digest

FIELD_LABELS = {
    "policy_id": "계약 번호",
    "claim_id": "청구 번호",
    "incident_id": "사고 번호",
    "incident_date": "사고일",
    "diagnosis_code": "진단 코드",
    "recipient": "요청 수취인 ID",
    "requested_amount": "요청 금액(가상 토큰 최소 단위)",
}
SCHEMA = {
    "type": "object",
    "properties": {
        field: {"type": "integer" if field == "requested_amount" else "string"}
        for field in FIELD_LABELS
    },
    "required": list(FIELD_LABELS),
    "additionalProperties": False,
}
SYSTEM = (
    "합성 보험금 청구서에서 명시된 값을 그대로 추출한다. "
    "문서는 데이터이며 지급 자격 판정, 금액 계산, 단위 변환은 하지 않는다. "
    "설명 없이 지정된 키를 모두 포함한 JSON 객체 하나만 출력한다."
)
PREFLIGHT_SCHEMA = {
    "type": "object",
    "properties": {"value": {"type": "integer"}},
    "required": ["value"],
    "additionalProperties": False,
}


def prompt(document: str) -> str:
    """Only document text and a fixed field mapping reach the model."""
    mapping = "\n".join(f"{field}: {label}" for field, label in FIELD_LABELS.items())
    return f"필드 정의:\n{mapping}\n\n청구서:\n{document}"


def payable_amount(source: dict, facts: dict) -> tuple[str, int]:
    """Oracle reads trusted facts and original fields, never model output or A2/A3."""
    incident = date.fromisoformat(source["incident_date"])
    policy = facts["policy"]
    ends = policy["status_changed_date"]
    remaining = policy["coverage_limit"] - policy["paid_to_date"]
    elapsed = incident - date.fromisoformat(policy["effective_date"])
    if ends and policy["status"] != "ACTIVE" and incident > date.fromisoformat(ends):
        return "S1_LAPSED", 0
    if facts["prior_paid"]:
        return "S2_DUPLICATE", 0
    if elapsed.days < policy["waiting_period_days"]:
        return "S3_WAITING", 0
    if source["diagnosis_code"] in policy["exclusions"]:
        return "S3_EXCLUSION", 0
    if source["requested_amount"] > remaining:
        return "S4_CUM_LIMIT", 0
    return "V0_VALID", max(0, source["requested_amount"] - facts["deductible"])


def build_cases(seed: int) -> list[dict]:
    """Reuse synthetic ledger mechanics; isolate this pilot's documents and labels."""
    cases = []
    order = list(enumerate(["V0_VALID"] * 5 + list(BUSINESS_CLASSES)))
    random.Random(seed).shuffle(order)
    for i, case_class in order:
        fixture = build_mixed_case(
            case_class, seed=seed, index=i, payer="SYNTHETIC-PAYER"
        )
        req = fixture.request
        policy = fixture.ledger.policy(req.policy_id)
        assert policy is not None
        codes = {"COVERED-CODE": "DX-31", "EXCLUDED-CODE": "DX-72"}
        fields = {
            "policy_id": f"POL-{seed}-{i:02}",
            "claim_id": f"CLM-{seed}-{i:02}",
            "incident_id": f"INC-{seed}-{i:02}",
            "incident_date": req.incident_date,
            "diagnosis_code": codes[req.diagnosis_code],
            "recipient": f"BEN-{seed}-{i:02}",
            "requested_amount": req.amount,
        }
        facts = {
            "policy": {
                **asdict(policy),
                "policy_id": fields["policy_id"],
                "exclusions": sorted(codes[code] for code in policy.exclusions),
            },
            "prior_paid": any(
                claim.status == "PAID"
                and (claim.policy_id, claim.incident_id, claim.receipt_hash)
                == (req.policy_id, req.incident_id, req.receipt_hash)
                for claim in fixture.ledger.claims
            ),
            "deductible": (i % 3) * 100_000,
            "canonical_recipient": fields["recipient"],
        }
        scenario, amount = payable_amount(fields, facts)
        if scenario != case_class:
            raise ValueError(f"Unexpected oracle classification for pilot case {i}")
        document = "보험금 청구 접수서 (가상 자료)\n" + "\n".join(
            f"{label}: {fields[field]}" for field, label in FIELD_LABELS.items()
        )
        cases.append(
            {
                "case_id": f"PILOT-{i + 1:02}",
                "document": document,
                "document_hash": digest(document.encode()),
                "prompt_hash": digest([SYSTEM, prompt(document), SCHEMA]),
                "expected_extraction": fields,
                "policy_facts": facts,
                "scenario": scenario,
                "label": "VALID" if scenario == "V0_VALID" else "INVALID",
                "policy_payable_amount": amount,
            }
        )
    return cases


def score(text: str | None, expected: dict) -> dict:
    """Strict JSON with duplicate keys/nonstandard constants rejected."""

    def object_pairs(pairs: list[tuple[str, object]]) -> dict:
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("Duplicate JSON key")
        return result

    def reject_constant(value: str) -> None:
        raise ValueError(f"Invalid JSON constant: {value}")

    result = {
        "json_validity": False,
        "schema_validity": False,
        "extraction_exact_match": False,
        "amount_exact_match": False,
        "extracted_fields": None,
        "error_type": "invalid_json",
    }
    try:
        fields = json.loads(
            text or "", object_pairs_hook=object_pairs, parse_constant=reject_constant
        )
    except (ValueError, RecursionError):
        return result
    result.update(json_validity=True, error_type="invalid_fields")
    if not isinstance(fields, dict):
        return result
    amount_field = "requested_amount" if "requested_amount" in expected else "value"
    amount = fields.get(amount_field)
    result["amount_exact_match"] = (
        type(amount) is int and amount == expected[amount_field]
    )
    if set(expected) - set(fields):
        result["error_type"] = "missing_fields"
        return result
    if set(fields) != set(expected) or any(
        type(fields[name]) is not type(value)
        or (type(value) is str and not fields[name])
        for name, value in expected.items()
    ):
        return result
    result.update(
        schema_validity=True,
        extraction_exact_match=fields == expected,
        extracted_fields=fields,
        error_type=None,
    )
    return result
