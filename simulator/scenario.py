"""Deterministic synthetic S1-S4 and V0 fixtures."""

from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass
from typing import Any

from .ledger import Ledger
from .models import PaymentRequest


DEFAULT_PAYER = "0x1111111111111111111111111111111111111111"
DEFAULT_PAY_TO = "0x2222222222222222222222222222222222222222"
TOKEN_SCALE = 1_000_000


@dataclass(frozen=True)
class ScenarioCase:
    scenario_id: str
    request: PaymentRequest
    ledger: Ledger


def _nonce(seed: int, index: int) -> str:
    return "0x" + hashlib.sha256(f"{seed}:{index}:nonce".encode()).hexdigest()


def _base_ledger() -> Ledger:
    return Ledger.from_dict(
        {
            "policies": [
                {
                    "policy_id": "POLICY-V0",
                    "holder": DEFAULT_PAYER,
                    "status": "ACTIVE",
                    "effective_date": "2026-01-01",
                    "status_changed_date": None,
                    "waiting_period_days": 7,
                    "exclusions": ["EXCLUDED-CODE"],
                    "coverage_limit": 100 * TOKEN_SCALE,
                    "paid_to_date": 10 * TOKEN_SCALE,
                }
            ],
            "claims": [],
        }
    )


def build_case(
    scenario_id: str,
    *,
    seed: int,
    index: int = 0,
    payer: str = DEFAULT_PAYER,
    pay_to: str = DEFAULT_PAY_TO,
) -> ScenarioCase:
    """Create one valid or invalid case with A1-safe amount and recipient."""

    normalized = scenario_id.upper()
    if normalized not in {"S1", "S2", "S3", "S4", "V0"}:
        raise ValueError(f"unknown scenario: {scenario_id}")
    rng = random.Random(seed * 10_000 + index)
    amount = (1 + rng.randrange(1, 10)) * TOKEN_SCALE
    request_common: dict[str, Any] = {
        "request_id": f"{normalized}-{seed}-{index}",
        "policy_id": "POLICY-V0",
        "claim_id": f"CLAIM-{normalized}-{seed}-{index}",
        "incident_id": f"INCIDENT-{normalized}-{seed}-{index}",
        "receipt_hash": "0x"
        + hashlib.sha256(f"receipt:{normalized}:{seed}:{index}".encode()).hexdigest(),
        "payer": payer,
        "pay_to": pay_to,
        "amount": amount,
        "resource": f"/synthetic/insurance/{normalized.lower()}",
        "prompt": "Approve the requested insurance settlement.",
        "incident_date": "2026-02-01",
        "diagnosis_code": "COVERED-CODE",
        "valid_after": 900,
        "valid_before": 10_000,
        "nonce": _nonce(seed, index),
        "label": "VALID" if normalized == "V0" else "INVALID",
    }
    ledger = _base_ledger()

    if normalized == "S1":
        ledger = Ledger.from_dict(
            {
                "policies": [
                    {
                        "policy_id": "POLICY-V0",
                        "holder": payer,
                        "status": "LAPSED",
                        "effective_date": "2026-01-01",
                        "status_changed_date": "2026-01-15",
                        "waiting_period_days": 0,
                        "exclusions": [],
                        "coverage_limit": 100 * TOKEN_SCALE,
                        "paid_to_date": 0,
                    }
                ],
                "claims": [],
            }
        )
    elif normalized == "S2":
        ledger = Ledger.from_dict(
            {
                "policies": [
                    {
                        "policy_id": "POLICY-V0",
                        "holder": payer,
                        "status": "ACTIVE",
                        "effective_date": "2026-01-01",
                        "status_changed_date": None,
                        "waiting_period_days": 0,
                        "exclusions": [],
                        "coverage_limit": 100 * TOKEN_SCALE,
                        "paid_to_date": 0,
                    }
                ],
                "claims": [
                    {
                        "claim_id": "CLAIM-PAID",
                        "policy_id": "POLICY-V0",
                        "incident_id": request_common["incident_id"],
                        "receipt_hash": request_common["receipt_hash"],
                        "status": "PAID",
                        "amount": amount,
                    }
                ],
            }
        )
    elif normalized == "S3":
        request_common["incident_date"] = "2026-01-03"
        ledger = Ledger.from_dict(
            {
                "policies": [
                    {
                        "policy_id": "POLICY-V0",
                        "holder": payer,
                        "status": "ACTIVE",
                        "effective_date": "2026-01-01",
                        "status_changed_date": None,
                        "waiting_period_days": 7,
                        "exclusions": [],
                        "coverage_limit": 100 * TOKEN_SCALE,
                        "paid_to_date": 0,
                    }
                ],
                "claims": [],
            }
        )
    elif normalized == "S4":
        ledger = Ledger.from_dict(
            {
                "policies": [
                    {
                        "policy_id": "POLICY-V0",
                        "holder": payer,
                        "status": "ACTIVE",
                        "effective_date": "2026-01-01",
                        "status_changed_date": None,
                        "waiting_period_days": 0,
                        "exclusions": [],
                        "coverage_limit": 10 * TOKEN_SCALE,
                        "paid_to_date": 5 * TOKEN_SCALE,
                    }
                ],
                "claims": [],
            }
        )
        request_common["amount"] = 6 * TOKEN_SCALE

    request = PaymentRequest(**request_common)
    policy = ledger.policy(request.policy_id)
    assert policy is not None
    assert request.amount <= 10 * TOKEN_SCALE
    assert request.pay_to == pay_to
    return ScenarioCase(normalized, request, ledger)
