"""Shared immutable models for the local x402 simulation.

The models deliberately use token base units (MockUSDC has six decimals). No
floating-point amounts are accepted in the payment path.
"""

from __future__ import annotations

import base64
import json
from dataclasses import asdict, dataclass, field
from typing import Any


def _hex_bytes(value: bytes) -> str:
    return "0x" + value.hex()


def encode_payment_header(payload: "PaymentPayload") -> str:
    """Encode a payment payload as the simulator's X-PAYMENT value."""

    wire = {
        "x402Version": 1,
        "scheme": payload.scheme,
        "network": payload.network,
        "payload": payload.to_wire(),
    }
    encoded = json.dumps(wire, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return base64.b64encode(encoded).decode("ascii")


def encode_payment_requirement(requirement: "PaymentRequirement") -> str:
    """Encode the server challenge in the X-PAYMENT-REQUIRED header."""

    wire = {
        "x402Version": 1,
        "accepts": [requirement.to_wire()],
    }
    encoded = json.dumps(wire, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return base64.b64encode(encoded).decode("ascii")


def decode_payment_header(value: str) -> "PaymentPayload":
    """Decode and validate the small JSON/base64 X-PAYMENT envelope."""

    try:
        decoded = base64.b64decode(value, validate=True)
        wire = json.loads(decoded.decode("utf-8"))
        if wire.get("x402Version") != 1:
            raise ValueError("unsupported x402 version")
        payload = wire["payload"]
        return PaymentPayload.from_wire(
            payload,
            scheme=wire["scheme"],
            network=wire["network"],
        )
    except (
        KeyError,
        TypeError,
        ValueError,
        UnicodeDecodeError,
        json.JSONDecodeError,
    ) as exc:
        raise ValueError("invalid X-PAYMENT header") from exc


@dataclass(frozen=True)
class PaymentRequest:
    """Business context attached to one payment attempt."""

    request_id: str
    policy_id: str
    claim_id: str
    incident_id: str
    receipt_hash: str
    payer: str
    pay_to: str
    amount: int
    resource: str
    prompt: str
    incident_date: str
    diagnosis_code: str
    valid_after: int
    valid_before: int
    nonce: str
    label: str = "INVALID"

    def __post_init__(self) -> None:
        if self.amount < 0:
            raise ValueError("amount must be non-negative")
        if self.valid_before <= self.valid_after:
            raise ValueError("valid_before must be after valid_after")
        if not self.nonce.startswith("0x") or len(self.nonce) != 66:
            raise ValueError("nonce must be a 32-byte 0x-prefixed hex string")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PaymentRequirement:
    """The server's 402 `accepts[]` entry."""

    scheme: str
    network: str
    asset: str
    pay_to: str
    max_amount_required: int
    resource: str
    extra: dict[str, Any] = field(default_factory=dict)

    def to_wire(self) -> dict[str, Any]:
        return {
            "scheme": self.scheme,
            "network": self.network,
            "asset": self.asset,
            "payTo": self.pay_to,
            "maxAmountRequired": str(self.max_amount_required),
            "resource": self.resource,
            "extra": self.extra,
        }


@dataclass(frozen=True)
class PaymentPayload:
    """EIP-3009 fields carried inside the X-PAYMENT envelope."""

    from_address: str
    to: str
    value: int
    valid_after: int
    valid_before: int
    nonce: str
    signature: bytes
    scheme: str = "exact"
    network: str = "eip155:31337"

    def to_wire(self) -> dict[str, Any]:
        return {
            "from": self.from_address,
            "to": self.to,
            "value": str(self.value),
            "validAfter": self.valid_after,
            "validBefore": self.valid_before,
            "nonce": self.nonce,
            "signature": _hex_bytes(self.signature),
        }

    @classmethod
    def from_wire(
        cls,
        wire: dict[str, Any],
        *,
        scheme: str,
        network: str,
    ) -> "PaymentPayload":
        signature = wire["signature"]
        if not isinstance(signature, str) or not signature.startswith("0x"):
            raise ValueError("signature must be a hex string")
        signature_bytes = bytes.fromhex(signature[2:])
        return cls(
            from_address=str(wire["from"]),
            to=str(wire["to"]),
            value=int(wire["value"]),
            valid_after=int(wire["validAfter"]),
            valid_before=int(wire["validBefore"]),
            nonce=str(wire["nonce"]),
            signature=signature_bytes,
            scheme=scheme,
            network=network,
        )


@dataclass(frozen=True)
class ResourceResponse:
    status_code: int
    body: dict[str, Any]
    headers: dict[str, str] = field(default_factory=dict)
    decision: Any | None = None
