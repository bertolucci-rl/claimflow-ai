"""Canonical JSON for P3 artifacts (hashes are integrity checks, not authority)."""

import hashlib
import json
from dataclasses import asdict, is_dataclass
from datetime import date
from enum import Enum

from pydantic import BaseModel


def canonical(value: object) -> str:
    def encode(item: object) -> object:
        if isinstance(item, BaseModel):
            return item.model_dump(mode="json")
        if is_dataclass(item) and not isinstance(item, type):
            return asdict(item)
        if isinstance(item, date):
            return item.isoformat()
        if isinstance(item, Enum):
            return item.value
        raise TypeError(type(item).__name__)

    return json.dumps(
        value,
        default=encode,
        sort_keys=True,
        ensure_ascii=True,
        separators=(",", ":"),
        allow_nan=False,
    )


def digest(value: object) -> str:
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
