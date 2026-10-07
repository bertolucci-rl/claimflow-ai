"""Strict Markdown + JSON front matter parsing. No semantic rule extraction."""

import json
import re
from dataclasses import dataclass
from pathlib import Path

from app.domain.types import SafetyError
from app.policy.models import SourceType
from app.rag.codec import text_hash
from ingest.schema import DocumentMetadata


@dataclass(frozen=True)
class Section:
    section_id: str
    text: str
    fingerprint: str


@dataclass(frozen=True)
class ParsedDocument:
    metadata: DocumentMetadata
    source_path: str
    fingerprint: str
    sections: tuple[Section, ...]


def _unique_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise SafetyError("Duplicate JSON metadata key")
    return result


def parse_document(path: Path) -> ParsedDocument:
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    if len(text) > 200_000 or not text.startswith("---json\n"):
        raise SafetyError("Invalid document envelope or size")
    front, separator, body = text[8:].partition("\n---\n")
    if not separator:
        raise SafetyError("Missing front matter delimiter")
    json.loads(front, object_pairs_hook=_unique_keys)
    meta = DocumentMetadata.model_validate_json(front)
    if meta.issued_at > meta.effective_from or (
        meta.effective_to is not None and meta.effective_to <= meta.effective_from
    ):
        raise SafetyError("Impossible document period")
    if (meta.source_type == SourceType.INFORMATIONAL) != (meta.authority_level == 0):
        raise SafetyError("Source authority mismatch")
    if (meta.source_type == SourceType.INFORMATIONAL) == bool(meta.events):
        raise SafetyError("Informational documents cannot define normative events")
    parts = re.split(r"^## ([a-z][a-z0-9_]*)\s*$", body, flags=re.MULTILINE)
    if len(parts) < 3 or re.search(r"^## ", parts[0], re.MULTILINE):
        raise SafetyError("Stable section identifiers required")
    sections = tuple(
        Section(parts[i], parts[i + 1].strip(), text_hash(parts[i + 1].strip()))
        for i in range(1, len(parts), 2)
    )
    ids = {s.section_id for s in sections}
    if len(ids) != len(sections) or any(not s.text or "\n## " in s.text for s in sections):
        raise SafetyError("Duplicate, empty or malformed section")
    if any(e.section_id not in ids for e in meta.events):
        raise SafetyError("Event section does not exist")
    if meta.source_type == SourceType.NORMATIVE and ids != {e.section_id for e in meta.events}:
        raise SafetyError("Every normative section must have structured semantics")
    return ParsedDocument(meta, path.name, text_hash(text), sections)


def parse_directory(path: Path) -> tuple[ParsedDocument, ...]:
    documents = tuple(parse_document(p) for p in sorted(path.glob("*.md")))
    if (
        not documents
        or len({d.metadata.policy_id for d in documents}) != len(documents)
        or len({d.metadata.document_id for d in documents}) != len(documents)
    ):
        raise SafetyError("Empty corpus or duplicate document/policy IDs")
    return tuple(sorted(documents, key=lambda d: d.metadata.policy_id))
