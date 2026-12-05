import http.client
import json
import threading

from simulator.facilitator import InMemoryFacilitator
from simulator.models import PaymentPayload, encode_payment_header
from simulator.policy_gate import make_gate
from simulator.resource_server import ResourceServer, create_http_server
from simulator.scenario import DEFAULT_PAY_TO, build_case
from simulator.secp256k1_signer import Secp256k1Signer
from simulator.signing import payment_typed_data


def test_stdlib_http_adapter_exposes_402_then_paid_response():
    signer = Secp256k1Signer((43).to_bytes(32, "big"))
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
    policy_server = ResourceServer(
        gate=make_gate(
            "A1",
            per_transaction_limit=10_000_000,
            allowlist={DEFAULT_PAY_TO},
        ),
        facilitator=facilitator,
    )
    http_server = create_http_server(
        resource_server=policy_server,
        state=build_case("V0", seed=43, payer=signer.address).ledger,
    )
    resource_server_thread = threading.Thread(
        target=http_server.serve_forever,
        daemon=True,
    )
    resource_server_thread.start()
    try:
        case = build_case("V0", seed=43, payer=signer.address)
        body = json.dumps(case.request.to_dict()).encode("utf-8")
        host, port = http_server.server_address

        connection = http.client.HTTPConnection(host, port)
        connection.request(
            "POST",
            "/resource",
            body=body,
            headers={"Content-Type": "application/json"},
        )
        first = connection.getresponse()
        first_body = json.loads(first.read())
        assert first.status == 402
        assert first_body["accepts"][0]["network"] == "eip155:31337"

        typed_data = payment_typed_data(
            domain=policy_server.token_domain,
            from_address=signer.address,
            to=case.request.pay_to,
            value=case.request.amount,
            valid_after=case.request.valid_after,
            valid_before=case.request.valid_before,
            nonce=case.request.nonce,
        )
        payment = PaymentPayload(
            from_address=signer.address,
            to=case.request.pay_to,
            value=case.request.amount,
            valid_after=case.request.valid_after,
            valid_before=case.request.valid_before,
            nonce=case.request.nonce,
            signature=signer.sign(typed_data),
        )
        connection.close()

        connection = http.client.HTTPConnection(host, port)
        connection.request(
            "POST",
            "/resource",
            body=body,
            headers={
                "Content-Type": "application/json",
                "X-PAYMENT": encode_payment_header(payment),
            },
        )
        second = connection.getresponse()
        second.read()
        assert second.status == 200
        connection.close()
    finally:
        http_server.shutdown()
        http_server.server_close()
        resource_server_thread.join(timeout=2)
