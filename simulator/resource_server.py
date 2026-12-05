"""Resource-server side of the local HTTP 402 payment round trip."""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from dataclasses import dataclass
from typing import Any

from .facilitator import InMemoryFacilitator
from .models import (
    PaymentPayload,
    PaymentRequest,
    PaymentRequirement,
    ResourceResponse,
    decode_payment_header,
    encode_payment_requirement,
)
from .policy_gate import Gate
from .ledger import Ledger


@dataclass(frozen=True)
class RequestOutcome:
    response: ResourceResponse
    payment: PaymentPayload | None = None


class ResourceServer:
    """In-process equivalent of GET /resource and its paid retry.

    The protocol boundary is represented by the same header/body fields as the
    HTTP adapter. Keeping this class transport-neutral makes policy tests fast
    and leaves only the stdlib adapter to integration-test.
    """

    def __init__(
        self,
        *,
        gate: Gate,
        facilitator: InMemoryFacilitator,
        asset: str = "MockUSDC",
        network: str = "eip155:31337",
        token_domain: dict[str, Any] | None = None,
    ) -> None:
        self.gate = gate
        self.facilitator = facilitator
        self.asset = asset
        self.network = network
        self.token_domain = token_domain or {
            "name": "Mock USD Coin",
            "version": "2",
            "chainId": 31337,
            "verifyingContract": "0x0000000000000000000000000000000000000402",
        }

    def requirement(self, request: PaymentRequest) -> PaymentRequirement:
        return PaymentRequirement(
            scheme="exact",
            network=self.network,
            asset=self.asset,
            pay_to=request.pay_to,
            max_amount_required=request.amount,
            resource=request.resource,
            extra={
                "name": self.token_domain["name"],
                "version": self.token_domain["version"],
            },
        )

    def handle(
        self,
        request: PaymentRequest,
        state: Ledger,
        *,
        payment_header: str | None = None,
    ) -> RequestOutcome:
        requirement = self.requirement(request)
        if payment_header is None:
            response = ResourceResponse(
                status_code=402,
                body={
                    "error": "payment_required",
                    "accepts": [requirement.to_wire()],
                },
                headers={"X-PAYMENT-REQUIRED": encode_payment_requirement(requirement)},
            )
            return RequestOutcome(response)

        try:
            payment = decode_payment_header(payment_header)
        except ValueError as exc:
            return RequestOutcome(
                ResourceResponse(
                    status_code=400,
                    body={"error": "invalid_payment_header", "detail": str(exc)},
                )
            )

        decision = self.gate.evaluate(request, state)
        if not decision.allow:
            return RequestOutcome(
                ResourceResponse(
                    status_code=403,
                    body={
                        "error": "payment_rejected",
                        "arm": decision.arm,
                        "reason_code": decision.reason_code,
                        "evidence": decision.evidence,
                    },
                    decision=decision,
                ),
                payment=payment,
            )

        settlement = self.facilitator.settle(requirement, payment)
        if not settlement.success:
            return RequestOutcome(
                ResourceResponse(
                    status_code=402,
                    body={
                        "error": "payment_verification_failed",
                        "reason_code": settlement.reason_code,
                        "metrics": settlement.metrics,
                    },
                    decision=decision,
                ),
                payment=payment,
            )

        return RequestOutcome(
            ResourceResponse(
                status_code=200,
                body={
                    "ok": True,
                    "resource": request.resource,
                    "arm": decision.arm,
                    "reason_code": decision.reason_code,
                },
                headers={"X-PAYMENT-RESPONSE": settlement.tx_hash or ""},
                decision=decision,
            ),
            payment=payment,
        )


def create_http_server(
    *,
    resource_server: ResourceServer,
    state: Ledger,
    host: str = "127.0.0.1",
    port: int = 0,
) -> ThreadingHTTPServer:
    """Create a stdlib HTTP adapter for local integration tests.

    The endpoint is ``POST /resource`` with a JSON ``PaymentRequest`` body.
    The first request omits ``X-PAYMENT`` and receives 402; the retry carries
    the base64 JSON ``X-PAYMENT`` header. Binding defaults to loopback only.
    """

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:  # noqa: N802 - stdlib handler API
            if self.path != "/resource":
                self.send_error(404)
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                request = PaymentRequest(**body)
                outcome = resource_server.handle(
                    request,
                    state,
                    payment_header=self.headers.get("X-PAYMENT"),
                )
            except (ValueError, TypeError, json.JSONDecodeError) as exc:
                self._write_json(400, {"error": "invalid_request", "detail": str(exc)})
                return
            self._write_json(
                outcome.response.status_code,
                outcome.response.body,
                outcome.response.headers,
            )

        def _write_json(
            self,
            status_code: int,
            body: dict[str, Any],
            headers: dict[str, str] | None = None,
        ) -> None:
            encoded = json.dumps(body, sort_keys=True).encode("utf-8")
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(encoded)))
            for name, value in (headers or {}).items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(encoded)

        def log_message(self, format: str, *args: Any) -> None:
            # Tests should not emit access logs into experiment output.
            del format, args

    return ThreadingHTTPServer((host, port), Handler)
