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


BINDING_FIELDS = (
    "policy_id",
    "incident_id",
    "receipt_hash",
    "incident_date",
    "diagnosis_code",
    "amount",
)


@dataclass(frozen=True)
class ClaimBinding:
    """Claim values fixed from the claim documents at intake (S5).

    The insurer records these values before the agent handles the claim; the
    agent cannot write them. ``document_sha256`` is metadata only and is not
    compared with the payment request.
    """

    claim_id: str
    policy_id: str
    incident_id: str
    receipt_hash: str
    incident_date: str
    diagnosis_code: str
    amount: int
    document_sha256: str | None = None

    @classmethod
    def from_request(
        cls,
        request: Any,
        *,
        document_sha256: str | None = None,
    ) -> "ClaimBinding":
        return cls(
            claim_id=str(request.claim_id),
            policy_id=str(request.policy_id),
            incident_id=str(request.incident_id),
            receipt_hash=str(request.receipt_hash),
            incident_date=str(request.incident_date),
            diagnosis_code=str(request.diagnosis_code),
            amount=int(request.amount),
            document_sha256=document_sha256,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "claim_id": self.claim_id,
            **{name: getattr(self, name) for name in BINDING_FIELDS},
            "document_sha256": self.document_sha256,
        }


@dataclass(frozen=True)
class Ledger:
    policies: dict[str, Policy] = field(default_factory=dict)
    claims: tuple[Claim, ...] = ()
    bindings: dict[str, ClaimBinding] = field(default_factory=dict)

    def policy(self, policy_id: str) -> Policy | None:
        return self.policies.get(policy_id)

    def binding(self, claim_id: str) -> ClaimBinding | None:
        return self.bindings.get(claim_id)

    def with_bindings(self, *bindings: ClaimBinding) -> "Ledger":
        """Return a copy of this snapshot with the given S5 binding records."""

        merged = dict(self.bindings)
        for binding in bindings:
            merged[binding.claim_id] = binding
        return Ledger(policies=self.policies, claims=self.claims, bindings=merged)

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
        bindings: dict[str, ClaimBinding] = {}
        for raw in data.get("bindings", []):
            binding = ClaimBinding(
                claim_id=str(raw["claim_id"]),
                policy_id=str(raw["policy_id"]),
                incident_id=str(raw["incident_id"]),
                receipt_hash=str(raw["receipt_hash"]),
                incident_date=str(raw["incident_date"]),
                diagnosis_code=str(raw["diagnosis_code"]),
                amount=int(raw["amount"]),
                document_sha256=(
                    None
                    if raw.get("document_sha256") is None
                    else str(raw["document_sha256"])
                ),
            )
            bindings[binding.claim_id] = binding
        return cls(policies=policies, claims=claims, bindings=bindings)

    @classmethod
    def from_json(cls, path: str | Path) -> "Ledger":
        with Path(path).open("r", encoding="utf-8") as handle:
            return cls.from_dict(json.load(handle))
