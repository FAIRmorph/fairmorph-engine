"""Canonical JSON serialisation and content digests for Engine records."""

import hashlib
import json


def canonical_bytes(document) -> bytes:
    """Canonical UTF-8 JSON: sorted keys, no insignificant whitespace."""
    return json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8"
    )


def digest(document) -> str:
    """SHA-256 of the canonical JSON of a document."""
    return hashlib.sha256(canonical_bytes(document)).hexdigest()
