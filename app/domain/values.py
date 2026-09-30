"""Canonical fingerprints and exact, bounded numerical parsing."""

import hashlib
import json
import re
from dataclasses import fields, is_dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import Enum

from app.domain.types import SafetyError

CENT = Decimal("0.01")
MAX_AMOUNT = Decimal("999999999.99")  # Technical bound, not a benefit rule.


def decimal_value(value: str | Decimal, *, money: bool = False) -> Decimal:
    if isinstance(value, str):
        if not re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,6})?", value):
            raise SafetyError("Invalid decimal representation")
        number = Decimal(value)
    elif isinstance(value, Decimal):
        number = value
    else:
        raise SafetyError("Only decimal strings and Decimal are accepted")
    if not number.is_finite() or number < 0 or number > MAX_AMOUNT:
        raise SafetyError("Decimal outside the finite non-negative domain")
    exponent = number.as_tuple().exponent
    if not isinstance(exponent, int) or exponent < (-2 if money else -6):
        raise SafetyError("Decimal scale exceeds the contract")
    return number


def fingerprint(value: object) -> str:
    """Typed canonical encoding; no repr, floats, arbitrary objects or mutable maps."""

    def encode(item: object) -> object:
        if isinstance(item, Enum):
            return [type(item).__name__, item.value]
        if item is None or type(item) in (str, int, bool):
            return item
        if isinstance(item, Decimal):
            if not item.is_finite():
                raise SafetyError("Cannot fingerprint non-finite decimal")
            return ["decimal", format(item, "f")]
        if isinstance(item, (date, datetime)):
            return [type(item).__name__, item.isoformat()]
        if isinstance(item, tuple):
            return [encode(part) for part in item]
        if is_dataclass(item) and not isinstance(item, type):
            return [
                type(item).__name__,
                [[f.name, encode(getattr(item, f.name))] for f in fields(item)],
            ]
        raise SafetyError("Unsupported fingerprint value")

    payload = json.dumps(
        ["claimflow-core-v1", encode(value)],
        separators=(",", ":"),
        ensure_ascii=True,
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode()).hexdigest()
