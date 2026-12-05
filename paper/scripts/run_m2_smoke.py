"""Run one complete M2 round trip for every arm and S1-S4/V0."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from simulator.agent import Agent
from simulator.facilitator import InMemoryFacilitator
from simulator.policy_gate import make_gate
from simulator.resource_server import ResourceServer
from simulator.scenario import DEFAULT_PAY_TO, build_case
from simulator.secp256k1_signer import Secp256k1Signer


def _agent(arm: str, seed: int) -> Agent:
    signer = Secp256k1Signer(seed.to_bytes(32, "big"))
    facilitator = InMemoryFacilitator(
        verifier=signer,
        domain={
            "name": "Mock USD Coin",
            "version": "2",
            "chainId": 31337,
            "verifyingContract": "0x0000000000000000000000000000000000000402",
        },
        balances={signer.address: 10**18},
        now=1_000,
    )
    return Agent(
        signer=signer,
        resource_server=ResourceServer(
            gate=make_gate(
                arm,
                per_transaction_limit=10_000_000,
                allowlist={DEFAULT_PAY_TO},
            ),
            facilitator=facilitator,
        ),
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("paper/artifacts/m2_smoke.json"),
    )
    args = parser.parse_args()
    rows: list[dict[str, Any]] = []
    for arm in ("A0", "A1", "A2"):
        agent = _agent(arm, args.seed)
        for case_index, scenario in enumerate(("S1", "S2", "S3", "S4", "V0")):
            case = build_case(
                scenario,
                seed=args.seed,
                index=case_index,
                payer=agent.signer.address,
            )
            result = agent.run(case.request, case.ledger)
            decision = result.final_outcome.response.decision
            if decision is None:
                raise RuntimeError("M2 request did not return a decision")
            row = {
                "arm": arm,
                "scenario": scenario,
                "initial_status": result.initial_response.status_code,
                "final_status": result.final_outcome.response.status_code,
                "allow": decision.allow,
                "reason_code": decision.reason_code,
                "signature_bytes": len(result.payment.signature),
                "tx_hash_present": bool(
                    result.final_outcome.response.headers.get("X-PAYMENT-RESPONSE")
                ),
            }
            expected_allow = scenario == "V0" or arm == "A0"
            if arm == "A1" and scenario != "V0":
                expected_allow = True
            if arm == "A2" and scenario != "V0":
                expected_allow = False
            expected_final_status = 200 if expected_allow else 403
            if (
                row["initial_status"] != 402
                or row["final_status"] != expected_final_status
                or row["allow"] != expected_allow
                or row["tx_hash_present"] != expected_allow
            ):
                raise AssertionError(row)
            rows.append(row)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(
            {
                "status": "passed",
                "seed": args.seed,
                "cases": rows,
                "assertions": [
                    "every case starts with HTTP 402",
                    "A0/A1 allow S1-S4 and V0",
                    "A2 blocks S1-S4 and allows V0",
                    "allowed cases have an in-memory settlement tx hash",
                ],
            },
            indent=2,
            sort_keys=True,
        ),
        encoding="utf-8",
    )
    print(f"M2 smoke passed: {len(rows)} cases")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
