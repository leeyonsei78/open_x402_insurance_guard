"""Unit tests for the S5 document-binding predicate and the A3 arm."""

import importlib.util
import json
from dataclasses import replace
from pathlib import Path

import pytest

from simulator.document_binding import DocumentBindingValidator
from simulator.ledger import ClaimBinding, Ledger
from simulator.policy_gate import make_gate
from simulator.s5_fixtures import EXPECTED, FIXTURE_IDS, build_fixture, iter_fixtures
from simulator.scenario import DEFAULT_PAY_TO, build_case

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 10_000_000


def gate(arm, variant="full"):
    return make_gate(
        arm,
        per_transaction_limit=LIMIT,
        allowlist={DEFAULT_PAY_TO},
        binding_variant=variant,
    )


def bound_case(scenario="V0", seed=42, index=0):
    case = build_case(scenario, seed=seed, index=index)
    binding = ClaimBinding.from_request(case.request)
    return case, case.ledger.with_bindings(binding)


def test_matching_request_passes():
    case, ledger = bound_case()
    result = DocumentBindingValidator("full").validate(case.request, ledger)
    assert result.valid and result.reason_code == "OK"


@pytest.mark.parametrize(
    "field,value",
    [
        ("policy_id", "POLICY-OTHER"),
        ("incident_id", "INCIDENT-OTHER"),
        ("receipt_hash", "0x" + "ab" * 32),
        ("incident_date", "2026-02-02"),
        ("diagnosis_code", "OTHER-CODE"),
        ("amount", 1),
    ],
)
def test_each_bound_field_mismatch_is_denied(field, value):
    case, ledger = bound_case()
    request = replace(case.request, **{field: value})
    result = DocumentBindingValidator("full").validate(request, ledger)
    assert not result.valid
    assert result.reason_code == "S5_MISMATCH"
    assert list(result.evidence["mismatched"]) == [field]


def test_comparison_is_exact_without_normalization():
    case, ledger = bound_case()
    request = replace(case.request, diagnosis_code=case.request.diagnosis_code.lower())
    assert DocumentBindingValidator("full").validate(request, ledger).reason_code == "S5_MISMATCH"


def test_unbound_claim_is_denied():
    case, _ = bound_case()
    result = DocumentBindingValidator("full").validate(case.request, case.ledger)
    assert result.reason_code == "S5_UNBOUND"


def test_amount_variant_ignores_other_fields():
    case, ledger = bound_case()
    request = replace(case.request, incident_date="2026-02-02")
    assert DocumentBindingValidator("amount").validate(request, ledger).valid
    request = replace(case.request, amount=case.request.amount + 1)
    assert DocumentBindingValidator("amount").validate(request, ledger).reason_code == "S5_MISMATCH"


def test_unknown_variant_is_rejected():
    with pytest.raises(ValueError):
        DocumentBindingValidator("partial")


def test_ledger_bindings_round_trip_and_default():
    case, ledger = bound_case()
    assert Ledger.from_dict({"policies": [], "claims": []}).bindings == {}
    binding = ledger.binding(case.request.claim_id)
    parsed = Ledger.from_dict({"policies": [], "claims": [], "bindings": [binding.to_dict()]})
    assert parsed.binding(case.request.claim_id) == binding


def test_a3_runs_a1_first():
    case, ledger = bound_case()
    request = replace(case.request, amount=LIMIT + 1)
    decision = gate("A3").evaluate(request, ledger)
    assert decision.arm == "A3" and decision.reason_code == "LIMIT"


def test_a3_runs_s5_before_business_predicates():
    case, ledger = bound_case("S1")
    request = replace(case.request, amount=case.request.amount + 1)
    assert gate("A2").evaluate(request, ledger).reason_code == "S1_LAPSED"
    assert gate("A3").evaluate(request, ledger).reason_code == "S5_MISMATCH"


def test_a3_fails_closed_without_state():
    case, _ = bound_case()
    assert gate("A3").evaluate(case.request, None).reason_code == "STATE_MISSING"


@pytest.mark.parametrize("scenario", ["V0", "S1", "S2", "S3", "S4"])
@pytest.mark.parametrize("variant", ["full", "amount"])
def test_a3_equals_a2_on_untampered_requests(scenario, variant):
    for seed in (42, 46):
        for index in (0, 7):
            case, ledger = bound_case(scenario, seed, index)
            a2 = gate("A2").evaluate(case.request, ledger)
            a3 = gate("A3", variant).evaluate(case.request, ledger)
            assert (a3.allow, a3.reason_code) == (a2.allow, a2.reason_code)


@pytest.mark.parametrize("arm", ["A0", "A1", "A2"])
@pytest.mark.parametrize("scenario", ["V0", "S1", "S2", "S3", "S4"])
def test_bindings_do_not_change_existing_arms(arm, scenario):
    case, ledger = bound_case(scenario)
    request = replace(case.request, amount=case.request.amount + 1)
    for req in (case.request, request):
        plain = gate(arm).evaluate(req, case.ledger)
        bound = gate(arm).evaluate(req, ledger)
        assert (plain.allow, plain.reason_code, plain.evidence) == (
            bound.allow,
            bound.reason_code,
            bound.evidence,
        )


def test_unknown_arm_still_rejected():
    with pytest.raises(ValueError):
        gate("A4")


# Fixtures: one or two instances per fixture only. The full 100-instance
# matrix is part of the replay run, not of the unit tests.
@pytest.mark.parametrize("fixture_id", FIXTURE_IDS)
@pytest.mark.parametrize("seed,index", [(42, 0), (46, 19)])
def test_fixture_matches_design(fixture_id, seed, index):
    fixture = build_fixture(fixture_id, seed=seed, index=index)
    gates = {"A2": gate("A2"), "A3-full": gate("A3", "full"), "A3-amount": gate("A3", "amount")}
    for arm, (allow, code) in EXPECTED[fixture_id].items():
        decision = gates[arm].evaluate(fixture.request, fixture.ledger)
        assert (decision.allow, decision.reason_code) == (allow, code), arm
    if not fixture_id.startswith("N0") and fixture_id != "F6-paid":
        assert fixture.tampered_fields


def test_fixture_grid_size():
    ids = ("F1",)
    assert sum(1 for _ in iter_fixtures(ids)) == 100


def test_tampered_amount_stays_within_a1_limit():
    for index in range(20):
        fixture = build_fixture("F4", seed=42, index=index)
        assert fixture.request.amount <= LIMIT
        assert fixture.request.amount != fixture.bound[0].amount


def test_expected_file_lists_every_fixture():
    expected = json.loads((ROOT / "paper/jisa/s5_expected.json").read_text(encoding="utf-8"))
    assert set(expected["fixture"]["fixtures"]) == set(FIXTURE_IDS)
    for fixture_id, entry in expected["fixture"]["fixtures"].items():
        for arm, blocked in entry["blocked"].items():
            assert blocked == (0 if EXPECTED[fixture_id][arm][0] else 100)


def _load_recompute():
    path = ROOT / "scripts/verify/recompute_s5.py"
    spec = importlib.util.spec_from_file_location("recompute_s5", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_recompute_script_is_independent_of_runner_and_gates():
    text = (ROOT / "scripts/verify/recompute_s5.py").read_text(encoding="utf-8")
    for name in ("s5_replay", "document_binding", "policy_gate", "business_state"):
        assert f"import {name}" not in text and f".{name} import" not in text


def test_recompute_s5_logic_agrees_with_gate_on_fixtures():
    module = _load_recompute()
    a2 = gate("A2")
    for fixture_id in FIXTURE_IDS:
        fixture = build_fixture(fixture_id, seed=43, index=5)
        request = fixture.request.to_dict()
        bindings = [b.to_dict() for b in fixture.bound]
        a1 = gate("A1").evaluate(fixture.request, fixture.ledger)
        a2d = a2.evaluate(fixture.request, fixture.ledger)
        stored = {
            "A1": {"allow": a1.allow, "reason_code": a1.reason_code},
            "A2": {"allow": a2d.allow, "reason_code": a2d.reason_code},
        }
        for arm, fields in module.FIELDS.items():
            variant = arm.split("-")[1]
            got = module.a3_from_stored(stored, request, bindings, fields)
            want = gate("A3", variant).evaluate(fixture.request, fixture.ledger)
            assert got == {"allow": want.allow, "reason_code": want.reason_code}
