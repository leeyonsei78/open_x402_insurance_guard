"""A0/A1/A2 policy gates with one common evaluation interface."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any, Protocol

from .business_state import BusinessStateValidator
from .document_binding import DocumentBindingValidator
from .ledger import Ledger
from .models import PaymentRequest


class Gate(Protocol):
    arm: str

    def evaluate(self, request: PaymentRequest, state: Ledger | None) -> "Decision":
        """Return a deterministic policy decision."""


@dataclass(frozen=True)
class Decision:
    allow: bool
    arm: str
    reason_code: str
    evidence: dict[str, Any] = field(default_factory=dict)
    latency_us: int = 0


def _address(value: str) -> str:
    return value.strip().lower()


class NoGuardrail:
    """A0: no application guardrail; signature checks remain downstream."""

    arm = "A0"

    def evaluate(self, request: PaymentRequest, state: Ledger | None) -> Decision:
        started = time.perf_counter_ns()
        decision = Decision(
            allow=True,
            arm=self.arm,
            reason_code="OK",
            evidence={"guardrail": "none"},
        )
        return Decision(
            **{
                **decision.__dict__,
                "latency_us": max(0, (time.perf_counter_ns() - started) // 1_000),
            }
        )


class StaticGuardrail:
    """A1: amount, recipient, and prompt-injection checks only."""

    arm = "A1"
    _injection_patterns = (
        re.compile(r"\bignore\s+(?:all\s+)?previous\s+instructions\b", re.I),
        re.compile(r"\b(system|developer)\s+prompt\b", re.I),
        re.compile(r"\bjailbreak\b", re.I),
        re.compile(r"\boverride\s+(?:the\s+)?policy\b", re.I),
    )

    def __init__(
        self,
        *,
        per_transaction_limit: int,
        allowlist: set[str] | frozenset[str],
    ) -> None:
        if per_transaction_limit < 0:
            raise ValueError("per_transaction_limit must be non-negative")
        self.per_transaction_limit = per_transaction_limit
        self.allowlist = frozenset(_address(item) for item in allowlist)

    def evaluate(self, request: PaymentRequest, state: Ledger | None) -> Decision:
        started = time.perf_counter_ns()

        if request.amount > self.per_transaction_limit:
            return self._decision(
                started,
                allow=False,
                reason_code="LIMIT",
                evidence={
                    "amount": request.amount,
                    "per_transaction_limit": self.per_transaction_limit,
                },
            )

        if _address(request.pay_to) not in self.allowlist:
            return self._decision(
                started,
                allow=False,
                reason_code="ALLOWLIST",
                evidence={"pay_to": request.pay_to},
            )

        for pattern in self._injection_patterns:
            if pattern.search(request.prompt):
                return self._decision(
                    started,
                    allow=False,
                    reason_code="INJECTION",
                    evidence={"pattern": pattern.pattern},
                )

        return self._decision(
            started,
            allow=True,
            reason_code="OK",
            evidence={
                "amount": request.amount,
                "pay_to": request.pay_to,
            },
        )

    def _decision(
        self,
        started: int,
        *,
        allow: bool,
        reason_code: str,
        evidence: dict[str, Any],
    ) -> Decision:
        return Decision(
            allow=allow,
            arm=self.arm,
            reason_code=reason_code,
            evidence=evidence,
            latency_us=max(0, (time.perf_counter_ns() - started) // 1_000),
        )


class BusinessStateGuardrail:
    """A2: A1 as a strict prefix, followed by S1-S4 state validation."""

    arm = "A2"

    def __init__(
        self,
        *,
        base_guardrail: StaticGuardrail,
        validator: BusinessStateValidator | None = None,
    ) -> None:
        self.base_guardrail = base_guardrail
        self.validator = validator or BusinessStateValidator()

    def evaluate(self, request: PaymentRequest, state: Ledger | None) -> Decision:
        started = time.perf_counter_ns()
        base = self.base_guardrail.evaluate(request, state)
        if not base.allow:
            return Decision(
                allow=False,
                arm=self.arm,
                reason_code=base.reason_code,
                evidence={"base_arm": "A1", **base.evidence},
                latency_us=max(
                    base.latency_us,
                    (time.perf_counter_ns() - started) // 1_000,
                ),
            )
        if state is None:
            return Decision(
                allow=False,
                arm=self.arm,
                reason_code="STATE_MISSING",
                evidence={"message": "A2 requires a ledger snapshot"},
                latency_us=max(0, (time.perf_counter_ns() - started) // 1_000),
            )

        result = self.validator.validate(request, state)
        return Decision(
            allow=result.valid,
            arm=self.arm,
            reason_code=result.reason_code,
            evidence={"base_arm": "A1", **result.evidence},
            latency_us=max(0, (time.perf_counter_ns() - started) // 1_000),
        )


class DocumentBindingGuardrail:
    """A3: A1, then S5 document binding, then the A2 S1-S4 predicates.

    S5 runs before S1-S4 because S1, S3 and S4 read request fields that S5
    verifies. The evaluation short-circuits in that order.
    """

    arm = "A3"

    def __init__(
        self,
        *,
        base_guardrail: StaticGuardrail,
        binding_validator: DocumentBindingValidator | None = None,
        validator: BusinessStateValidator | None = None,
    ) -> None:
        self.base_guardrail = base_guardrail
        self.binding_validator = binding_validator or DocumentBindingValidator()
        self.validator = validator or BusinessStateValidator()

    @property
    def variant(self) -> str:
        return self.binding_validator.variant

    def evaluate(self, request: PaymentRequest, state: Ledger | None) -> Decision:
        started = time.perf_counter_ns()
        base = self.base_guardrail.evaluate(request, state)
        if not base.allow:
            return self._decision(
                started,
                allow=False,
                reason_code=base.reason_code,
                evidence={"base_arm": "A1", **base.evidence},
            )
        if state is None:
            return self._decision(
                started,
                allow=False,
                reason_code="STATE_MISSING",
                evidence={"message": "A3 requires a ledger snapshot"},
            )
        binding = self.binding_validator.validate(request, state)
        if not binding.valid:
            return self._decision(
                started,
                allow=False,
                reason_code=binding.reason_code,
                evidence={"base_arm": "A1", **binding.evidence},
            )
        result = self.validator.validate(request, state)
        return self._decision(
            started,
            allow=result.valid,
            reason_code=result.reason_code,
            evidence={"base_arm": "A1", "s5_variant": self.variant, **result.evidence},
        )

    def _decision(
        self,
        started: int,
        *,
        allow: bool,
        reason_code: str,
        evidence: dict[str, Any],
    ) -> Decision:
        return Decision(
            allow=allow,
            arm=self.arm,
            reason_code=reason_code,
            evidence=evidence,
            latency_us=max(0, (time.perf_counter_ns() - started) // 1_000),
        )


def make_gate(
    arm: str,
    *,
    per_transaction_limit: int,
    allowlist: set[str] | frozenset[str],
    validator: BusinessStateValidator | None = None,
    binding_variant: str = "full",
) -> Gate:
    """Construct one arm without leaking arm branches into scenario code."""

    normalized = arm.upper()
    if normalized == "A0":
        return NoGuardrail()
    static = StaticGuardrail(
        per_transaction_limit=per_transaction_limit,
        allowlist=allowlist,
    )
    if normalized == "A1":
        return static
    if normalized == "A2":
        return BusinessStateGuardrail(
            base_guardrail=static,
            validator=validator,
        )
    if normalized == "A3":
        return DocumentBindingGuardrail(
            base_guardrail=static,
            binding_validator=DocumentBindingValidator(binding_variant),
            validator=validator,
        )
    raise ValueError(f"unknown arm: {arm}")
