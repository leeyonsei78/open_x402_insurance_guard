"""Synthetic insurance ledger loader and immutable snapshot."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class Policy:
    policy_id: str
    holder: str
    status: str
    effective_date: str
    status_changed_date: str | None
    waiting_period_days: int
    exclusions: frozenset[str]
    coverage_limit: int
    paid_to_date: int


@dataclass(frozen=True)
class Claim:
    claim_id: str
    policy_id: str
    incident_id: str
    receipt_hash: str
    status: str
    amount: int


@dataclass(frozen=True)
class Ledger:
    policies: dict[str, Policy] = field(default_factory=dict)
    claims: tuple[Claim, ...] = ()

    def policy(self, policy_id: str) -> Policy | None:
        return self.policies.get(policy_id)

    def duplicate_paid_claim(
        self,
        *,
        policy_id: str,
        incident_id: str,
        receipt_hash: str,
    ) -> Claim | None:
        for claim in self.claims:
            if (
                claim.policy_id == policy_id
                and claim.incident_id == incident_id
                and claim.receipt_hash == receipt_hash
                and claim.status.upper() == "PAID"
            ):
                return claim
        return None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Ledger":
        policies: dict[str, Policy] = {}
        for raw in data.get("policies", []):
            policy = Policy(
                policy_id=str(raw["policy_id"]),
                holder=str(raw["holder"]),
                status=str(raw["status"]).upper(),
                effective_date=str(raw["effective_date"]),
                status_changed_date=(
                    None
                    if raw.get("status_changed_date") is None
                    else str(raw["status_changed_date"])
                ),
                waiting_period_days=int(raw.get("waiting_period_days", 0)),
                exclusions=frozenset(
                    str(code).upper() for code in raw.get("exclusions", [])
                ),
                coverage_limit=int(raw["coverage_limit"]),
                paid_to_date=int(raw.get("paid_to_date", 0)),
            )
            policies[policy.policy_id] = policy
        claims = tuple(
            Claim(
                claim_id=str(raw["claim_id"]),
                policy_id=str(raw["policy_id"]),
                incident_id=str(raw["incident_id"]),
                receipt_hash=str(raw["receipt_hash"]),
                status=str(raw["status"]).upper(),
                amount=int(raw["amount"]),
            )
            for raw in data.get("claims", [])
        )
        return cls(policies=policies, claims=claims)

    @classmethod
    def from_json(cls, path: str | Path) -> "Ledger":
        with Path(path).open("r", encoding="utf-8") as handle:
            return cls.from_dict(json.load(handle))
