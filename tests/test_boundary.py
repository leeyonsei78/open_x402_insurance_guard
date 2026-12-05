from simulator.boundary import (
    A2ReservationGate,
    StaleLedgerView,
    measure_concurrency,
)


def test_atomic_reservation_blocks_duplicate_and_limit_races_sequentially():
    duplicate_gate = A2ReservationGate(
        coverage_limit=100,
        paid_to_date=0,
        atomic=True,
    )
    assert duplicate_gate.evaluate("claim-1", 1).allow is True
    assert duplicate_gate.evaluate("claim-1", 1).reason_code == "S2_DUPLICATE"

    limit_gate = A2ReservationGate(
        coverage_limit=10,
        paid_to_date=4,
        atomic=True,
    )
    assert limit_gate.evaluate("claim-1", 6).allow is True
    assert limit_gate.evaluate("claim-2", 6).reason_code == "S4_CUM_LIMIT"


def test_concurrency_fixture_exposes_unlocked_double_pass():
    rows = measure_concurrency(
        trials=4,
        workers=4,
        interleaving_delay_s=0.002,
    )
    lock_free_duplicate = next(
        row
        for row in rows
        if row["mode"] == "lock_free" and row["scenario"] == "duplicate_claim"
    )
    atomic_duplicate = next(
        row
        for row in rows
        if row["mode"] == "atomic_reserve_lock" and row["scenario"] == "duplicate_claim"
    )
    assert lock_free_duplicate["double_pass_rate"] == 1.0
    assert atomic_duplicate["double_pass_rate"] == 0.0


def test_stale_ledger_view_switches_after_lag():
    view = StaleLedgerView(changed_at=10.0, lag_s=0.1)
    assert view.status_at(10.05) == "ACTIVE"
    assert view.status_at(10.10) == "LAPSED"
