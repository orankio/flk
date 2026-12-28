"""Receipts: a signature over what a tool did, made with a key the model never sees. Needs `flk[sign]`."""
from __future__ import annotations

import hashlib
import json
import secrets
import time
from dataclasses import dataclass

PREFIX = b"flk-receipt-v1\x00"
STATUSES = ("ok", "error", "unknown")
LEVELS = ("none", "local", "isolated")


def _keys():
    try:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import ed25519
    except ImportError as error:  # pragma: no cover
        raise ImportError("signed receipts need: pip install flk[sign]") from error
    return ed25519, serialization


def canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def digest(value) -> str:
    data = value if isinstance(value, bytes) else str(value).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class Receipt:
    payload: bytes
    signature: bytes

    def fields(self) -> dict:
        return json.loads(self.payload)

    def to_dict(self) -> dict:
        return {"payload": self.payload.decode("utf-8"), "signature": self.signature.hex()}

    @classmethod
    def from_dict(cls, data: dict) -> "Receipt":
        return cls(data["payload"].encode("utf-8"), bytes.fromhex(data["signature"]))


class Signer:
    def __init__(self, secret: bytes | None = None):
        ed25519, serialization = _keys()
        key = ed25519.Ed25519PrivateKey
        self._key = key.from_private_bytes(secret) if secret else key.generate()
        self.public = self._key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        self.key_id = digest(self.public)[:16]

    def save(self, path: str) -> None:
        _, serialization = _keys()
        secret = self._key.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw,
                                         serialization.NoEncryption())
        with open(path, "x", encoding="utf-8") as handle:
            json.dump({"secret": secret.hex(), "public": self.public.hex()}, handle)

    @classmethod
    def load(cls, path: str) -> "Signer":
        with open(path, encoding="utf-8") as handle:
            return cls(bytes.fromhex(json.load(handle)["secret"]))

    def sign(self, *, tool: str, agent: str, event: str, text: str, args="", result="", status: str = "ok",
             call_id: str = "", issued_at_ms: int | None = None) -> Receipt:
        if status not in STATUSES:
            raise ValueError("invalid status")
        payload = canonical({
            "v": 1, "key_id": self.key_id, "tool": tool, "agent": agent, "event": event, "call_id": call_id,
            "args_sha256": digest(args), "result_sha256": digest(result), "text_sha256": digest(text),
            "status": status, "nonce": secrets.token_hex(16),
            "issued_at_ms": int(time.time() * 1000) if issued_at_ms is None else int(issued_at_ms)})
        return Receipt(payload, self._key.sign(PREFIX + payload))


class Trust:
    """The keys the operator accepts. They come from outside the ledger file."""

    def __init__(self):
        self._keys: dict[str, tuple[bytes, int, int | None]] = {}

    def add(self, public: bytes, *, valid_from_ms: int = 0, valid_to_ms: int | None = None) -> "Trust":
        self._keys[digest(public)[:16]] = (public, valid_from_ms, valid_to_ms)
        return self

    def verify(self, receipt: Receipt, *, agent: str, event: str, text: str) -> dict | None:
        """The receipt's fields if it covers exactly this record, else None."""
        try:
            fields = receipt.fields()
            public, start, end = self._keys[fields["key_id"]]
            ed25519, _ = _keys()
            ed25519.Ed25519PublicKey.from_public_bytes(public).verify(receipt.signature, PREFIX + receipt.payload)
            good = (fields["v"] == 1 and canonical(fields) == receipt.payload and fields["agent"] == agent
                    and fields["event"] == event and fields["text_sha256"] == digest(text)
                    and start <= fields["issued_at_ms"] and (end is None or fields["issued_at_ms"] <= end))
        except ImportError:
            raise
        except Exception:  # bad signature, unknown key or malformed payload
            return None
        return fields if good else None
