from simulator.mixed_scenario import (
    BUSINESS_CLASSES,
    STATIC_CLASSES,
    build_mixed_case,
)
from simulator.policy_gate import make_gate
from simulator.scenario import DEFAULT_PAY_TO


def test_mixed_fixture_contains_independent_business_and_static_families():
    cases = [
        build_mixed_case(case_class, seed=42, index=index, payer="0x" + "1" * 40)
        for index, case_class in enumerate(
            ("V0_VALID", *BUSINESS_CLASSES, *STATIC_CLASSES)
        )
    ]

    assert {case.family for case in cases} == {
        "valid",
        "business_state",
        "static_guardrail",
    }
    assert all(case.request.pay_to == DEFAULT_PAY_TO for case in cases[:6])


def test_mixed_fixture_expected_arm_separation():
    payer = "0x" + "1" * 40
    static = make_gate(
        "A1",
        per_transaction_limit=10_000_000,
        allowlist={DEFAULT_PAY_TO},
    )
    business = make_gate(
        "A2",
        per_transaction_limit=10_000_000,
        allowlist={DEFAULT_PAY_TO},
    )

    business_case = build_mixed_case("S1_LAPSED", seed=42, index=0, payer=payer)
    static_case = build_mixed_case("STATIC_AMOUNT", seed=42, index=1, payer=payer)

    assert static.evaluate(business_case.request, business_case.ledger).allow
    assert not business.evaluate(business_case.request, business_case.ledger).allow
    assert not static.evaluate(static_case.request, static_case.ledger).allow
    assert not business.evaluate(static_case.request, static_case.ledger).allow
