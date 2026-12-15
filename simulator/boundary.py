"""Boundary-condition measurements for concurrency and stale ledgers.

These experiments are deliberately separate from the normal A0/A1/A2
classification benchmark.  They model the stateful reservation boundary that
is needed when multiple accepted requests can observe and update the same
business ledger concurrently.
"""

from __future__ import annotations

import statistics
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any


BOUNDARY_COLUMNS = (
    "arm",
    "boundary",
    "scenario",
    "mode",
    "lag_ms",
    "trials",
    "workers",
    "n_requests",
    "accepted_total",
    "blocked_total",
    "mean_accepted_per_trial",
    "double_pass_trials",
    "double_pass_rate",
    "block_rate_invalid",
    "block_rate_wilson_low",
    "block_rate_wilson_high",
    "stale_allow_rate",
    "observation_window_ms",
    "elapsed_wall_ms",
)


@dataclass(frozen=True)
class ReservationDecision:
    allow: bool
    reason_code: str


class A2ReservationGate:
    """A minimal stateful A2 reservation boundary.

    ``atomic=False`` intentionally leaves a check-to-reserve window so the
    benchmark can expose the race.  ``atomic=True`` protects both the
    duplicate-claim check and cumulative-limit reservation with one lock.
    """

    def __init__(
        self,
        *,
        coverage_limit: int,
        paid_to_date: int,
        atomic: bool,
        interleaving_delay_s: float = 0.001,
    ) -> None:
        if coverage_limit < 0 or paid_to_date < 0:
            raise ValueError("coverage values must be non-negative")
        if paid_to_date > coverage_limit:
            raise ValueError("paid_to_date cannot exceed coverage_limit")
        self.coverage_limit = coverage_limit
        self.paid_to_date = paid_to_date
        self.atomic = atomic
        self.interleaving_delay_s = interleaving_delay_s
        self._reserved = 0
        self._settled_claims: set[str] = set()
        self._lock = threading.Lock()

    def evaluate(self, claim_id: str, amount: int) -> ReservationDecision:
        if amount < 0:
            raise ValueError("amount must be non-negative")
        if self.atomic:
            with self._lock:
                return self._check_and_reserve(claim_id, amount)

        if claim_id in self._settled_claims:
            return ReservationDecision(False, "S2_DUPLICATE")
        if self.paid_to_date + self._reserved + amount > self.coverage_limit:
            return ReservationDecision(False, "S4_CUM_LIMIT")
        # This yield is part of the race-condition fixture, not a production
        # delay.  It makes the unprotected check/reserve window observable.
        if self.interleaving_delay_s:
            time.sleep(self.interleaving_delay_s)
        self._settled_claims.add(claim_id)
        self._reserved += amount
        return ReservationDecision(True, "OK")

    def _check_and_reserve(self, claim_id: str, amount: int) -> ReservationDecision:
        if claim_id in self._settled_claims:
            return ReservationDecision(False, "S2_DUPLICATE")
        if self.paid_to_date + self._reserved + amount > self.coverage_limit:
            return ReservationDecision(False, "S4_CUM_LIMIT")
        self._settled_claims.add(claim_id)
        self._reserved += amount
        return ReservationDecision(True, "OK")


def _wilson(successes: int, total: int) -> tuple[float | None, float | None]:
    if total == 0:
        return None, None
    z = 1.959963984540054
    p = successes / total
    denominator = 1 + z**2 / total
    centre = (p + z**2 / (2 * total)) / denominator
    spread = z * ((p * (1 - p) / total + z**2 / (4 * total**2)) ** 0.5) / denominator
    return max(0.0, centre - spread), min(1.0, centre + spread)


def _parallel_trial(
    gate: A2ReservationGate,
    *,
    requests: list[tuple[str, int]],
    workers: int,
) -> list[ReservationDecision]:
    if len(requests) != workers:
        raise ValueError("requests length must equal workers")
    start_barrier = threading.Barrier(workers)

    def submit(request: tuple[str, int]) -> ReservationDecision:
        start_barrier.wait()
        return gate.evaluate(*request)

    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = [executor.submit(submit, request) for request in requests]
        return [future.result() for future in futures]


def _concurrency_row(
    *,
    scenario: str,
    mode: str,
    trials: int,
    workers: int,
    accepted_counts: list[int],
    blocked_counts: list[int],
) -> dict[str, Any]:
    accepted_total = sum(accepted_counts)
    blocked_total = sum(blocked_counts)
    double_pass_trials = sum(count > 1 for count in accepted_counts)
    total_requests = trials * workers
    # Each trial contains exactly one valid request (the first duplicate-claim
    # request, or the one request that fits the remaining coverage); the other
    # ``workers - 1`` requests are invalid. A trial with no accepted request
    # has blocked its valid request, which must not count as an invalid block.
    invalid_requests = trials * (workers - 1)
    invalid_blocked = sum(
        blocked - (0 if accepted >= 1 else 1)
        for accepted, blocked in zip(accepted_counts, blocked_counts)
    )
    block_low, block_high = _wilson(invalid_blocked, invalid_requests)
    return {
        "arm": "A2",
        "boundary": "concurrency",
        "scenario": scenario,
        "mode": mode,
        "lag_ms": "",
        "trials": trials,
        "workers": workers,
        "n_requests": total_requests,
        "accepted_total": accepted_total,
        "blocked_total": blocked_total,
        "mean_accepted_per_trial": statistics.fmean(accepted_counts),
        "double_pass_trials": double_pass_trials,
        "double_pass_rate": double_pass_trials / trials,
        "block_rate_invalid": invalid_blocked / invalid_requests,
        "block_rate_wilson_low": block_low,
        "block_rate_wilson_high": block_high,
        "stale_allow_rate": "",
        "observation_window_ms": "",
        "elapsed_wall_ms": "",
    }


def measure_concurrency(
    *,
    trials: int = 200,
    workers: int = 8,
    interleaving_delay_s: float = 0.001,
) -> list[dict[str, Any]]:
    """Measure duplicate-claim and cumulative-limit races."""

    if trials < 1 or workers < 2:
        raise ValueError("trials must be positive and workers must be at least 2")
    rows: list[dict[str, Any]] = []
    for atomic, mode in ((False, "lock_free"), (True, "atomic_reserve_lock")):
        for scenario in ("duplicate_claim", "cumulative_limit_edge"):
            accepted_counts: list[int] = []
            blocked_counts: list[int] = []
            for trial in range(trials):
                del trial  # Trial identity is intentionally not part of the request.
                if scenario == "duplicate_claim":
                    gate = A2ReservationGate(
                        coverage_limit=100,
                        paid_to_date=0,
                        atomic=atomic,
                        interleaving_delay_s=interleaving_delay_s,
                    )
                    requests = [("CLAIM-DUPLICATE", 1)] * workers
                else:
                    gate = A2ReservationGate(
                        coverage_limit=10,
                        paid_to_date=4,
                        atomic=atomic,
                        interleaving_delay_s=interleaving_delay_s,
                    )
                    requests = [(f"CLAIM-EDGE-{index}", 6) for index in range(workers)]
                decisions = _parallel_trial(
                    gate,
                    requests=requests,
                    workers=workers,
                )
                accepted = sum(decision.allow for decision in decisions)
                accepted_counts.append(accepted)
                blocked_counts.append(workers - accepted)
            rows.append(
                _concurrency_row(
                    scenario=scenario,
                    mode=mode,
                    trials=trials,
                    workers=workers,
                    accepted_counts=accepted_counts,
                    blocked_counts=blocked_counts,
                )
            )
    return rows


@dataclass(frozen=True)
class StaleLedgerView:
    """A cache that exposes the authoritative status after a fixed lag."""

    changed_at: float
    lag_s: float
    stale_status: str = "ACTIVE"
    fresh_status: str = "LAPSED"

    def status_at(self, now: float) -> str:
        return (
            self.fresh_status
            if now >= self.changed_at + self.lag_s
            else self.stale_status
        )


def measure_stale_ledger(
    *,
    lags_ms: tuple[int, ...] = (0, 10, 100, 500),
    n_requests: int = 100,
    observation_window_ms: int = 1_000,
) -> list[dict[str, Any]]:
    """Measure S1 block-rate sensitivity during real propagation lag.

    The authoritative policy lapses at t=0.  Requests are sent at evenly
    spaced wall-clock offsets over the observation window.  A request arriving
    before the cache update sees ACTIVE and is therefore an invalid payment
    that the stale view allows.
    """

    if n_requests < 2 or observation_window_ms <= 0:
        raise ValueError("n_requests must be at least 2 and the window positive")
    rows: list[dict[str, Any]] = []
    for lag_ms in lags_ms:
        if lag_ms < 0:
            raise ValueError("lag values must be non-negative")
        started = time.perf_counter()
        view = StaleLedgerView(
            changed_at=started,
            lag_s=lag_ms / 1_000,
        )
        blocked = 0
        for index in range(n_requests):
            target = started + (
                observation_window_ms / 1_000 * index / (n_requests - 1)
            )
            remaining = target - time.perf_counter()
            if remaining > 0:
                time.sleep(remaining)
            if view.status_at(time.perf_counter()) == view.fresh_status:
                blocked += 1
        elapsed_ms = (time.perf_counter() - started) * 1_000
        block_rate = blocked / n_requests
        block_low, block_high = _wilson(blocked, n_requests)
        rows.append(
            {
                "arm": "A2",
                "boundary": "stale_ledger",
                "scenario": "S1_lapsed_policy",
                "mode": "cached_ledger",
                "lag_ms": lag_ms,
                "trials": 1,
                "workers": "",
                "n_requests": n_requests,
                "accepted_total": n_requests - blocked,
                "blocked_total": blocked,
                "mean_accepted_per_trial": "",
                "double_pass_trials": "",
                "double_pass_rate": "",
                "block_rate_invalid": block_rate,
                "block_rate_wilson_low": block_low,
                "block_rate_wilson_high": block_high,
                "stale_allow_rate": (n_requests - blocked) / n_requests,
                "observation_window_ms": observation_window_ms,
                "elapsed_wall_ms": elapsed_ms,
            }
        )
    return rows


def run_boundary_experiments(
    *,
    concurrency_trials: int = 200,
    concurrency_workers: int = 8,
    interleaving_delay_s: float = 0.001,
    stale_n_requests: int = 100,
    stale_observation_window_ms: int = 1_000,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Run both boundary suites and return CSV rows plus summary metadata."""

    concurrency_rows = measure_concurrency(
        trials=concurrency_trials,
        workers=concurrency_workers,
        interleaving_delay_s=interleaving_delay_s,
    )
    stale_rows = measure_stale_ledger(
        n_requests=stale_n_requests,
        observation_window_ms=stale_observation_window_ms,
    )
    rows = concurrency_rows + stale_rows
    return rows, {
        "protocol": {
            "concurrency_trials": concurrency_trials,
            "concurrency_workers": concurrency_workers,
            "interleaving_delay_ms": interleaving_delay_s * 1_000,
            "stale_lags_ms": [row["lag_ms"] for row in stale_rows],
            "stale_requests_per_lag": stale_n_requests,
            "stale_observation_window_ms": stale_observation_window_ms,
            "same_claim_id_duplicate_fixture": True,
            "cumulative_limit_edge_fixture": {
                "paid_to_date": 4,
                "coverage_limit": 10,
                "amount_per_request": 6,
            },
        },
        "rows": rows,
    }
