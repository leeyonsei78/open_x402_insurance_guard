"""Signer boundary used by the simulator and the future PQC extension."""

from __future__ import annotations

from typing import Any, Protocol


class Signer(Protocol):
    """Pluggable typed-data signer.

    The payment and policy layers depend only on this protocol. The current
    implementation is EIP-712/secp256k1; a later ML-DSA implementation can
    replace it without changing the simulator flow.
    """

    @property
    def scheme(self) -> str:
        """Return the signer scheme identifier."""

    @property
    def address(self) -> str:
        """Return the payer address for this signer."""

    def sign(self, typed_data: dict[str, Any]) -> bytes:
        """Sign an EIP-712-compatible typed-data object."""

    def recover(self, typed_data: dict[str, Any], signature: bytes) -> str:
        """Recover the authorizer address from a signature."""


def payment_typed_data(
    *,
    domain: dict[str, Any],
    from_address: str,
    to: str,
    value: int,
    valid_after: int,
    valid_before: int,
    nonce: str,
) -> dict[str, Any]:
    """Build the EIP-3009 TransferWithAuthorization typed-data object."""

    return {
        "types": {
            "EIP712Domain": [
                {"name": "name", "type": "string"},
                {"name": "version", "type": "string"},
                {"name": "chainId", "type": "uint256"},
                {"name": "verifyingContract", "type": "address"},
            ],
            "TransferWithAuthorization": [
                {"name": "from", "type": "address"},
                {"name": "to", "type": "address"},
                {"name": "value", "type": "uint256"},
                {"name": "validAfter", "type": "uint256"},
                {"name": "validBefore", "type": "uint256"},
                {"name": "nonce", "type": "bytes32"},
            ],
        },
        "primaryType": "TransferWithAuthorization",
        "domain": domain,
        "message": {
            "from": from_address,
            "to": to,
            "value": value,
            "validAfter": valid_after,
            "validBefore": valid_before,
            "nonce": nonce,
        },
    }
