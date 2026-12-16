"""S5 document-binding predicate (paper/jisa/s5_experiment_plan.md, section 2).

The gate looks up the claim's binding record by ``claim_id`` and compares the
request fields that the S1-S4 predicates take as given with the values fixed
from the claim documents at intake. Comparison is exact: integers as integers,
strings as stored, with no normalization.
"""

from __future__ import annotations

from typing import Any

from .business_state import ValidationResult
from .ledger import BINDING_FIELDS, Ledger
from .models import PaymentRequest

FULL_FIELDS: tuple[str, ...] = BINDING_FIELDS
AMOUNT_FIELDS: tuple[str, ...] = ("amount",)
VARIANTS: dict[str, tuple[str, ...]] = {
    "full": FULL_FIELDS,
    "amount": AMOUNT_FIELDS,
}


class DocumentBindingValidator:
    """Deny a request whose bound fields differ from the binding record."""

    def __init__(self, variant: str = "full") -> None:
        if variant not in VARIANTS:
            raise ValueError(f"unknown S5 variant: {variant}")
        self.variant = variant
        self.fields = VARIANTS[variant]

    def validate(self, request: PaymentRequest, state: Ledger) -> ValidationResult:
        binding = state.binding(request.claim_id)
        if binding is None:
            return ValidationResult(
                False,
                "S5_UNBOUND",
                {"claim_id": request.claim_id, "variant": self.variant},
            )
        mismatched: dict[str, dict[str, Any]] = {}
        for name in self.fields:
            requested = getattr(request, name)
            bound = getattr(binding, name)
            if requested != bound:
                mismatched[name] = {"request": requested, "bound": bound}
        if mismatched:
            return ValidationResult(
                False,
                "S5_MISMATCH",
                {
                    "claim_id": request.claim_id,
                    "variant": self.variant,
                    "mismatched": mismatched,
                },
            )
        return ValidationResult(
            True,
            "OK",
            {
                "claim_id": request.claim_id,
                "variant": self.variant,
                "fields": list(self.fields),
            },
        )
