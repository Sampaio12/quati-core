"""HMAC-SHA256 audit chain.

Every audited event is chained to the previous one: each record stores
the HMAC of its canonical payload plus the previous record's HMAC.
Any tampering breaks the chain and is detected on verification.

The key is NEVER stored in this repo. It comes from the environment
variable ``QUATI_HMAC_KEY`` (a 64-hex-character string, 32 bytes).
If no key is configured, the audit log still works but records are
marked unsigned — and execution stays fail-closed: unsigned audit
entries never authorise a sensitive operation.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
from dataclasses import dataclass, field

ENV_KEY = "QUATI_HMAC_KEY"


def _canonical(payload: dict) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def load_key() -> bytes | None:
    """Load the HMAC key from the environment, or None if not set/invalid."""
    raw = os.environ.get(ENV_KEY, "").strip()
    if not raw:
        return None
    try:
        key = bytes.fromhex(raw)
    except ValueError:
        return None
    if len(key) != 32:
        return None
    return key


@dataclass
class AuditRecord:
    seq: int
    timestamp: float
    event: str
    payload: dict
    prev_hmac: str
    hmac_hex: str = ""
    signed: bool = False

    def to_dict(self) -> dict:
        return {
            "seq": self.seq,
            "timestamp": self.timestamp,
            "event": self.event,
            "payload": self.payload,
            "prev_hmac": self.prev_hmac,
            "hmac": self.hmac_hex,
            "signed": self.signed,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "AuditRecord":
        return cls(
            seq=int(data["seq"]),
            timestamp=float(data["timestamp"]),
            event=str(data["event"]),
            payload=dict(data["payload"]),
            prev_hmac=str(data["prev_hmac"]),
            hmac_hex=str(data.get("hmac", "")),
            signed=bool(data.get("signed", False)),
        )


class AuditChain:
    """Append-only, hash-chained audit log kept in memory / JSONL."""

    def __init__(self, key: bytes | None = None):
        self.key = key if key is not None else load_key()
        self.records: list[AuditRecord] = []

    def _sign(self, record: AuditRecord) -> str:
        if self.key is None:
            return ""
        payload = {
            "seq": record.seq,
            "timestamp": record.timestamp,
            "event": record.event,
            "payload": record.payload,
            "prev_hmac": record.prev_hmac,
        }
        return hmac.new(self.key, _canonical(payload), hashlib.sha256).hexdigest()

    def append(self, event: str, payload: dict | None = None) -> AuditRecord:
        prev = self.records[-1].hmac_hex if self.records else "GENESIS"
        record = AuditRecord(
            seq=len(self.records) + 1,
            timestamp=time.time(),
            event=event,
            payload=payload or {},
            prev_hmac=prev,
        )
        record.hmac_hex = self._sign(record)
        record.signed = bool(record.hmac_hex)
        self.records.append(record)
        return record

    def verify(self) -> tuple[bool, list[str]]:
        """Verify the whole chain. Returns (ok, list of problems)."""
        problems: list[str] = []
        prev = "GENESIS"
        for record in self.records:
            if record.prev_hmac != prev:
                problems.append(f"record {record.seq}: prev_hmac mismatch")
            if record.signed:
                expected = self._sign(record)
                if not hmac.compare_digest(expected, record.hmac_hex):
                    problems.append(f"record {record.seq}: HMAC mismatch")
            elif self.key is not None:
                problems.append(f"record {record.seq}: unsigned but key configured")
            prev = record.hmac_hex
        return (not problems, problems)

    def to_jsonl(self) -> str:
        return "\n".join(json.dumps(r.to_dict(), sort_keys=True) for r in self.records)

    @classmethod
    def from_jsonl(cls, text: str, key: bytes | None = None) -> "AuditChain":
        chain = cls(key=key)
        for line in text.splitlines():
            line = line.strip()
            if line:
                chain.records.append(AuditRecord.from_dict(json.loads(line)))
        return chain
