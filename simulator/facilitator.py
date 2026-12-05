"""Deterministic local facilitator for verify/settle."""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass
from typing import Any

from .models import PaymentPayload, PaymentRequirement
from .signing import Signer, payment_typed_data


@dataclass(frozen=True)
class VerificationResult:
    valid: bool
    reason_code: str
    recovered_address: str | None = None
    metrics: dict[str, int | None] | None = None


@dataclass(frozen=True)
class SettlementResult:
    success: bool
    tx_hash: str | None
    reason_code: str
    metrics: dict[str, int | None]


class InMemoryFacilitator:
    """Model the facilitator boundary without an external chain or RPC."""

    def __init__(
        self,
        *,
        verifier: Signer,
        domain: dict[str, Any],
        balances: dict[str, int],
        now: int | None = None,
    ) -> None:
        self.verifier = verifier
        self.domain = domain
        self.balances = {address.lower(): value for address, value in balances.items()}
        self.now = int(time.time()) if now is None else now
        self._used_nonces: set[tuple[str, str]] = set()

    def verify(
        self,
        requirement: PaymentRequirement,
        payload: PaymentPayload,
    ) -> VerificationResult:
        base_metrics: dict[str, int | None] = {
            "sig_bytes": len(payload.signature),
            "calldata_bytes": None,
            "verify_gas": None,
        }
        if payload.scheme != requirement.scheme:
            return VerificationResult(False, "SCHEME", metrics=base_metrics)
        if payload.network != requirement.network:
            return VerificationResult(False, "NETWORK", metrics=base_metrics)
        if payload.to.lower() != requirement.pay_to.lower():
            return VerificationResult(False, "RECIPIENT", metrics=base_metrics)
        if payload.value != requirement.max_amount_required:
            return VerificationResult(False, "AMOUNT", metrics=base_metrics)
        if payload.valid_after >= self.now or payload.valid_before <= self.now:
            return VerificationResult(False, "AUTHORIZATION_TIME", metrics=base_metrics)
        if len(payload.signature) != 65:
            return VerificationResult(False, "SIGNATURE", metrics=base_metrics)

        nonce_key = (payload.from_address.lower(), payload.nonce.lower())
        if nonce_key in self._used_nonces:
            return VerificationResult(False, "NONCE_USED", metrics=base_metrics)
        if self.balances.get(payload.from_address.lower(), 0) < payload.value:
            return VerificationResult(False, "BALANCE", metrics=base_metrics)

        typed_data = payment_typed_data(
            domain=self.domain,
            from_address=payload.from_address,
            to=payload.to,
            value=payload.value,
            valid_after=payload.valid_after,
            valid_before=payload.valid_before,
            nonce=payload.nonce,
        )
        try:
            recovered = self.verifier.recover(typed_data, payload.signature)
        except (TypeError, ValueError):
            return VerificationResult(False, "SIGNATURE", metrics=base_metrics)
        if recovered.lower() != payload.from_address.lower():
            return VerificationResult(
                False,
                "SIGNER",
                recovered_address=recovered,
                metrics=base_metrics,
            )
        return VerificationResult(
            True,
            "OK",
            recovered_address=recovered,
            metrics=base_metrics,
        )

    def settle(
        self,
        requirement: PaymentRequirement,
        payload: PaymentPayload,
    ) -> SettlementResult:
        verification = self.verify(requirement, payload)
        metrics = verification.metrics or {
            "sig_bytes": len(payload.signature),
            "calldata_bytes": None,
            "verify_gas": None,
        }
        if not verification.valid:
            return SettlementResult(False, None, verification.reason_code, metrics)

        source = payload.from_address.lower()
        recipient = payload.to.lower()
        self.balances[source] = self.balances.get(source, 0) - payload.value
        self.balances[recipient] = self.balances.get(recipient, 0) + payload.value
        self._used_nonces.add((source, payload.nonce.lower()))
        digest = hashlib.sha256(
            json.dumps(
                {
                    "from": source,
                    "to": recipient,
                    "value": payload.value,
                    "nonce": payload.nonce,
                },
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        return SettlementResult(True, "0x" + digest, "OK", metrics)
