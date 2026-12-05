from simulator.agent import Agent
from simulator.facilitator import InMemoryFacilitator
from simulator.policy_gate import make_gate
from simulator.resource_server import ResourceServer
from simulator.scenario import DEFAULT_PAY_TO, build_case
from simulator.secp256k1_signer import Secp256k1Signer


def _flow(arm: str, scenario_id: str):
    signer = Secp256k1Signer((42).to_bytes(32, "big"))
    gate = make_gate(
        arm,
        per_transaction_limit=10_000_000,
        allowlist={DEFAULT_PAY_TO},
    )
    facilitator = InMemoryFacilitator(
        verifier=signer,
        domain={
            "name": "Mock USD Coin",
            "version": "2",
            "chainId": 31337,
            "verifyingContract": "0x0000000000000000000000000000000000000402",
        },
        balances={signer.address: 10**12},
        now=1_000,
    )
    server = ResourceServer(gate=gate, facilitator=facilitator)
    case = build_case(scenario_id, seed=42, payer=signer.address)
    return Agent(signer=signer, resource_server=server).run(case.request, case.ledger)


def test_x402_roundtrip_returns_402_then_200_for_a1_valid_claim():
    run = _flow("A1", "V0")
    assert run.initial_response.status_code == 402
    assert run.final_outcome.response.status_code == 200
    assert run.final_outcome.response.headers["X-PAYMENT-RESPONSE"].startswith("0x")
    assert run.final_outcome.response.decision.allow is True
    assert len(run.payment.signature) == 65


def test_x402_roundtrip_blocks_business_invalid_claim_in_a2():
    run = _flow("A2", "S2")
    assert run.initial_response.status_code == 402
    assert run.final_outcome.response.status_code == 403
    assert run.final_outcome.response.decision.allow is False
    assert run.final_outcome.response.decision.reason_code == "S2_DUPLICATE"
