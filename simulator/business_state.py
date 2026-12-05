"""Deterministic S1-S4 business-state predicates."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

from .ledger import Ledger
from .models import PaymentRequest


@dataclass(frozen=True)
class ValidationResult:
    valid: bool
    reason_code: str
    evidence: dict[str, Any]


def _day(value: str) -> date:
    return date.fromisoformat(value)


class BusinessStateValidator:
    """Evaluate only the state rules mapped to PLAN.md S1-S4."""

    def validate(self, request: PaymentRequest, state: Ledger) -> ValidationResult:
        policy = state.policy(request.policy_id)
        if policy is None:
            return ValidationResult(
                False,
                "STATE_MISSING",
                {"policy_id": request.policy_id},
            )

        incident_date = _day(request.incident_date)

        # S1: the incident happened after lapse/cancellation/grace expiry.
        if (
            policy.status in {"LAPSED", "CANCELLED", "GRACE_EXPIRED"}
            and policy.status_changed_date is not None
            and incident_date > _day(policy.status_changed_date)
        ):
            return ValidationResult(
                False,
                "S1_LAPSED",
                {
                    "policy_id": policy.policy_id,
                    "status": policy.status,
                    "status_changed_date": policy.status_changed_date,
                    "incident_date": request.incident_date,
                },
            )

        # S2: the same incident and receipt have already been paid.
        duplicate = state.duplicate_paid_claim(
            policy_id=request.policy_id,
            incident_id=request.incident_id,
            receipt_hash=request.receipt_hash,
        )
        if duplicate is not None:
            return ValidationResult(
                False,
                "S2_DUPLICATE",
                {
                    "claim_id": duplicate.claim_id,
                    "incident_id": duplicate.incident_id,
                    "receipt_hash": duplicate.receipt_hash,
                    "status": duplicate.status,
                },
            )

        # S3: waiting period or diagnosis exclusion.
        elapsed_days = (incident_date - _day(policy.effective_date)).days
        diagnosis = request.diagnosis_code.upper()
        if elapsed_days < policy.waiting_period_days:
            return ValidationResult(
                False,
                "S3_WAITING",
                {
                    "effective_date": policy.effective_date,
                    "incident_date": request.incident_date,
                    "elapsed_days": elapsed_days,
                    "waiting_period_days": policy.waiting_period_days,
                },
            )
        if diagnosis in policy.exclusions:
            return ValidationResult(
                False,
                "S3_EXCLUSION",
                {
                    "diagnosis_code": diagnosis,
                    "exclusions": sorted(policy.exclusions),
                },
            )

        # S4: cumulative coverage after the requested payment.
        projected_paid = policy.paid_to_date + request.amount
        if projected_paid > policy.coverage_limit:
            return ValidationResult(
                False,
                "S4_CUM_LIMIT",
                {
                    "policy_id": policy.policy_id,
                    "paid_to_date": policy.paid_to_date,
                    "amount": request.amount,
                    "projected_paid": projected_paid,
                    "coverage_limit": policy.coverage_limit,
                },
            )

        return ValidationResult(
            True,
            "OK",
            {
                "policy_id": policy.policy_id,
                "status": policy.status,
                "paid_to_date": policy.paid_to_date,
                "coverage_limit": policy.coverage_limit,
            },
        )
