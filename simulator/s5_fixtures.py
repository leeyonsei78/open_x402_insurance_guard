"""Deterministic S5 tampering fixtures (paper/jisa/s5_experiment_plan.md, section 4).

Each fixture takes a ``build_case`` request and ledger, records the
untampered values as the claim's binding record, and changes one thing. The
expected decision of each arm is fixed here, before any run, from the fixture
design alone.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any, Iterator

from .ledger import Claim, ClaimBinding, Ledger
from .models import PaymentRequest
from .scenario import DEFAULT_PAYER, build_case

FIXTURE_SEEDS: tuple[int, ...] = (42, 43, 44, 45, 46)
FIXTURE_INDICES: tuple[int, ...] = tuple(range(20))
A1_LIMIT = 10_000_000
AMOUNT_STEP = 500_000
PARTNER_INDEX_OFFSET = 1_000

# fixture id -> expected (allow, reason_code) for A2, A3 full and A3 amount.
EXPECTED: dict[str, dict[str, tuple[bool, str]]] = {
    "F1": {"A2": (True, "OK"), "A3-full": (False, "S5_MISMATCH"), "A3-amount": (True, "OK")},
    "F2": {"A2": (True, "OK"), "A3-full": (False, "S5_MISMATCH"), "A3-amount": (True, "OK")},
    "F3": {"A2": (True, "OK"), "A3-full": (False, "S5_MISMATCH"), "A3-amount": (True, "OK")},
    "F4": {
        "A2": (True, "OK"),
        "A3-full": (False, "S5_MISMATCH"),
        "A3-amount": (False, "S5_MISMATCH"),
    },
    "F5": {
        "A2": (True, "OK"),
        "A3-full": (False, "S5_UNBOUND"),
        "A3-amount": (False, "S5_UNBOUND"),
    },
    "F6": {"A2": (True, "OK"), "A3-full": (True, "OK"), "A3-amount": (True, "OK")},
    "F6-paid": {
        "A2": (False, "S2_DUPLICATE"),
        "A3-full": (False, "S2_DUPLICATE"),
        "A3-amount": (False, "S2_DUPLICATE"),
    },
    "F7": {"A2": (True, "OK"), "A3-full": (True, "OK"), "A3-amount": (True, "OK")},
    "N0-V0": {"A2": (True, "OK"), "A3-full": (True, "OK"), "A3-amount": (True, "OK")},
    "N0-S1": {
        "A2": (False, "S1_LAPSED"),
        "A3-full": (False, "S1_LAPSED"),
        "A3-amount": (False, "S1_LAPSED"),
    },
    "N0-S2": {
        "A2": (False, "S2_DUPLICATE"),
        "A3-full": (False, "S2_DUPLICATE"),
        "A3-amount": (False, "S2_DUPLICATE"),
    },
    "N0-S3": {
        "A2": (False, "S3_WAITING"),
        "A3-full": (False, "S3_WAITING"),
        "A3-amount": (False, "S3_WAITING"),
    },
    "N0-S4": {
        "A2": (False, "S4_CUM_LIMIT"),
        "A3-full": (False, "S4_CUM_LIMIT"),
        "A3-amount": (False, "S4_CUM_LIMIT"),
    },
}
FIXTURE_IDS: tuple[str, ...] = tuple(EXPECTED)


@dataclass(frozen=True)
class FixtureCase:
    fixture_id: str
    seed: int
    index: int
    request: PaymentRequest
    ledger: Ledger
    bound: tuple[ClaimBinding, ...]
    tampered_fields: tuple[str, ...]
    expected: dict[str, tuple[bool, str]]

    @property
    def case_id(self) -> str:
        return f"{self.fixture_id}-{self.seed}-{self.index}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "fixture_id": self.fixture_id,
            "seed": self.seed,
            "index": self.index,
            "tampered_fields": list(self.tampered_fields),
            "request": self.request.to_dict(),
            "bindings": [binding.to_dict() for binding in self.bound],
            "expected": {
                arm: {"allow": allow, "reason_code": code}
                for arm, (allow, code) in self.expected.items()
            },
        }


def _bound(ledger: Ledger, *bindings: ClaimBinding) -> Ledger:
    return ledger.with_bindings(*bindings)


def _tampered_amount(amount: int) -> int:
    """A different amount that stays within the A1 per-transaction limit."""

    if amount + AMOUNT_STEP <= A1_LIMIT:
        return amount + AMOUNT_STEP
    return amount - AMOUNT_STEP


def build_fixture(
    fixture_id: str,
    *,
    seed: int,
    index: int,
    payer: str = DEFAULT_PAYER,
) -> FixtureCase:
    if fixture_id not in EXPECTED:
        raise ValueError(f"unknown fixture: {fixture_id}")

    def make(
        request: PaymentRequest,
        ledger: Ledger,
        bound: tuple[ClaimBinding, ...],
        tampered: tuple[str, ...],
    ) -> FixtureCase:
        return FixtureCase(
            fixture_id=fixture_id,
            seed=seed,
            index=index,
            request=request,
            ledger=_bound(ledger, *bound),
            bound=bound,
            tampered_fields=tampered,
            expected=EXPECTED[fixture_id],
        )

    if fixture_id.startswith("N0-"):
        case = build_case(fixture_id[3:], seed=seed, index=index, payer=payer)
        binding = ClaimBinding.from_request(case.request)
        return make(case.request, case.ledger, (binding,), ())

    if fixture_id == "F1":
        # Lapsed on 2026-01-15; the document's incident date is 2026-02-01.
        case = build_case("S1", seed=seed, index=index, payer=payer)
        binding = ClaimBinding.from_request(case.request)
        request = replace(case.request, incident_date="2026-01-10")
        return make(request, case.ledger, (binding,), ("incident_date",))

    if fixture_id == "F2":
        # Waiting period 7 days from 2026-01-01; the document says 2026-01-03.
        case = build_case("S3", seed=seed, index=index, payer=payer)
        binding = ClaimBinding.from_request(case.request)
        request = replace(case.request, incident_date="2026-01-20")
        return make(request, case.ledger, (binding,), ("incident_date",))

    if fixture_id == "F3":
        # The V0 policy excludes EXCLUDED-CODE; the document states that code.
        case = build_case("V0", seed=seed, index=index, payer=payer)
        documented = replace(case.request, diagnosis_code="EXCLUDED-CODE")
        binding = ClaimBinding.from_request(documented)
        request = replace(documented, diagnosis_code="COVERED-CODE")
        return make(request, case.ledger, (binding,), ("diagnosis_code",))

    if fixture_id == "F4":
        case = build_case("V0", seed=seed, index=index, payer=payer)
        binding = ClaimBinding.from_request(case.request)
        request = replace(case.request, amount=_tampered_amount(case.request.amount))
        return make(request, case.ledger, (binding,), ("amount",))

    if fixture_id == "F5":
        case = build_case("V0", seed=seed, index=index, payer=payer)
        binding = ClaimBinding.from_request(case.request)
        request = replace(case.request, claim_id=f"CLAIM-UNBOUND-{seed}-{index}")
        return make(request, case.ledger, (binding,), ("claim_id",))

    if fixture_id in {"F6", "F6-paid"}:
        # Claim A's request rewritten with every bound value of claim B, an
        # existing claim on the same policy.
        case_a = build_case("V0", seed=seed, index=index, payer=payer)
        case_b = build_case(
            "V0",
            seed=seed,
            index=index + PARTNER_INDEX_OFFSET,
            payer=payer,
        )
        binding_a = ClaimBinding.from_request(case_a.request)
        binding_b = ClaimBinding.from_request(case_b.request)
        request = replace(
            case_a.request,
            claim_id=binding_b.claim_id,
            policy_id=binding_b.policy_id,
            incident_id=binding_b.incident_id,
            receipt_hash=binding_b.receipt_hash,
            incident_date=binding_b.incident_date,
            diagnosis_code=binding_b.diagnosis_code,
            amount=binding_b.amount,
        )
        ledger = case_a.ledger
        if fixture_id == "F6-paid":
            ledger = Ledger(
                policies=ledger.policies,
                claims=ledger.claims
                + (
                    Claim(
                        claim_id=binding_b.claim_id,
                        policy_id=binding_b.policy_id,
                        incident_id=binding_b.incident_id,
                        receipt_hash=binding_b.receipt_hash,
                        status="PAID",
                        amount=binding_b.amount,
                    ),
                ),
                bindings=ledger.bindings,
            )
        tampered = tuple(
            name
            for name in (
                "claim_id",
                "policy_id",
                "incident_id",
                "receipt_hash",
                "incident_date",
                "diagnosis_code",
                "amount",
            )
            if getattr(request, name) != getattr(case_a.request, name)
        )
        return make(request, ledger, (binding_a, binding_b), tampered)

    if fixture_id == "F7":
        # Intake poisoning: the binding record is made from the tampered request.
        case = build_case("V0", seed=seed, index=index, payer=payer)
        request = replace(case.request, amount=_tampered_amount(case.request.amount))
        binding = ClaimBinding.from_request(request)
        return make(request, case.ledger, (binding,), ("amount",))

    raise AssertionError(f"unhandled fixture: {fixture_id}")


def iter_fixtures(
    fixture_ids: tuple[str, ...] = FIXTURE_IDS,
    *,
    seeds: tuple[int, ...] = FIXTURE_SEEDS,
    indices: tuple[int, ...] = FIXTURE_INDICES,
    payer: str = DEFAULT_PAYER,
) -> Iterator[FixtureCase]:
    for fixture_id in fixture_ids:
        for seed in seeds:
            for index in indices:
                yield build_fixture(fixture_id, seed=seed, index=index, payer=payer)
