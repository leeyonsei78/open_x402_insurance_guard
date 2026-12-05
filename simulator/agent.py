"""Synthetic agent that performs the two-request x402 flow."""

from __future__ import annotations

from dataclasses import dataclass

from .ledger import Ledger
from .models import (
    PaymentPayload,
    PaymentRequest,
    ResourceResponse,
    encode_payment_header,
)
from .resource_server import RequestOutcome, ResourceServer
from .signing import Signer, payment_typed_data


@dataclass(frozen=True)
class AgentRun:
    initial_response: ResourceResponse
    final_outcome: RequestOutcome
    payment: PaymentPayload


class Agent:
    """Build an EIP-712 payment only after receiving a 402 requirement."""

    def __init__(self, *, signer: Signer, resource_server: ResourceServer) -> None:
        self.signer = signer
        self.resource_server = resource_server

    def run(self, request: PaymentRequest, state: Ledger) -> AgentRun:
        initial = self.resource_server.handle(request, state)
        if initial.response.status_code != 402:
            raise RuntimeError("resource did not issue a 402 challenge")
        requirement = self.resource_server.requirement(request)
        typed_data = payment_typed_data(
            domain=self.resource_server.token_domain,
            from_address=self.signer.address,
            to=requirement.pay_to,
            value=requirement.max_amount_required,
            valid_after=request.valid_after,
            valid_before=request.valid_before,
            nonce=request.nonce,
        )
        signature = self.signer.sign(typed_data)
        payment = PaymentPayload(
            from_address=self.signer.address,
            to=requirement.pay_to,
            value=requirement.max_amount_required,
            valid_after=request.valid_after,
            valid_before=request.valid_before,
            nonce=request.nonce,
            signature=signature,
            network=requirement.network,
        )
        final = self.resource_server.handle(
            request,
            state,
            payment_header=encode_payment_header(payment),
        )
        return AgentRun(initial.response, final, payment)
