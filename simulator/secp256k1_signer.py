"""EIP-712 signer backed by eth-account.

This is intentionally the only simulator module that imports eth_account, so
the signing implementation can later be replaced by an ML-DSA adapter.
"""

from __future__ import annotations

from typing import Any

from eth_account import Account
from eth_account.messages import encode_typed_data


class Secp256k1Signer:
    """Sign and recover EIP-712 messages with a local synthetic key."""

    def __init__(self, private_key: bytes | str) -> None:
        self._account = Account.from_key(private_key)

    @property
    def scheme(self) -> str:
        return "eip712-secp256k1"

    @property
    def address(self) -> str:
        return self._account.address

    def sign(self, typed_data: dict[str, Any]) -> bytes:
        message = encode_typed_data(full_message=typed_data)
        signed = self._account.sign_message(message)
        return bytes(signed.signature)

    def recover(self, typed_data: dict[str, Any], signature: bytes) -> str:
        message = encode_typed_data(full_message=typed_data)
        return Account.recover_message(message, signature=signature)
