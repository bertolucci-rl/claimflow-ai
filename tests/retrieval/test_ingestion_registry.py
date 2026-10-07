import json
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.domain.types import PolicyResolutionStatus, SafetyError
from app.policy.models import PolicyContext
from app.policy.registry import PolicyRegistry
from ingest.chunking import chunk_documents
from ingest.normalize import normalize
from ingest.parser import parse_directory, parse_document


def write_variant(tmp_path, filename, change):
    original = Path("policies/corpus") / filename
    raw = original.read_text(encoding="utf-8")
    front, body = raw[8:].split("\n---\n", 1)
    data = json.loads(front)
    change(data)
    path = tmp_path / filename
    path.write_text("---json\n" + json.dumps(data) + "\n---\n" + body, encoding="utf-8")
    return path


def test_determinism_and_source_provenance(registry):
    docs = parse_directory(Path("policies/corpus"))
    assert docs == registry.documents
    assert normalize(tuple(reversed(docs))) == registry.corpus
    assert chunk_documents(tuple(reversed(docs))) == registry.chunks
    assert len(docs) == 8 and len(registry.chunks) == 21
    for event in registry.corpus.events:
        source = next(d for d in docs if d.metadata.policy_id == event.provenance.policy_id)
        assert event.provenance.source_sha256 == source.fingerprint
    assert {e.action.value for e in registry.corpus.events} == {
        "BASE",
        "AMEND",
        "PARTIAL_AMEND",
        "REPLACE",
        "REVOKE",
        "RESTORE",
    }


def test_edit_changes_fingerprint_not_section_identity(registry, tmp_path):
    source = Path("policies/corpus/catalog.md").read_text(encoding="utf-8")
    path = tmp_path / "catalog.md"
    path.write_text(
        source.replace("practical learning", "practical group learning"), encoding="utf-8"
    )
    new = parse_document(path)
    old = next(d for d in registry.documents if d.metadata.policy_id == "CF-P-CATALOG")
    assert new.fingerprint != old.fingerprint
    assert [s.section_id for s in new.sections] == [s.section_id for s in old.sections]
    assert chunk_documents((new,))[0].chunk_id == chunk_documents((old,))[0].chunk_id
    assert chunk_documents((new,))[0].fingerprint != chunk_documents((old,))[0].fingerprint


def test_crlf_normalized(tmp_path):
    original = Path("policies/corpus/catalog.md")
    path = tmp_path / original.name
    path.write_bytes(original.read_bytes().replace(b"\n", b"\r\n"))
    assert parse_document(path) == parse_document(original)


def test_duplicate_json_keys_rejected(tmp_path):
    text = Path("policies/corpus/catalog.md").read_text(encoding="utf-8")
    text = text.replace('"version": "3.0"', '"version": "3.0", "version": "4.0"')
    path = tmp_path / "duplicate.md"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(SafetyError, match="Duplicate JSON"):
        parse_document(path)


@pytest.mark.parametrize(
    "change",
    [
        lambda d: d.update(authority_level=999),
        lambda d: d.update(synthetic=False),
        lambda d: d.update(secret="unexpected"),
        lambda d: d.update(issued_at="2034-01-01"),
        lambda d: d.update(effective_to="2031-01-01"),
        lambda d: d.update(source_type="INFORMATIONAL", authority_level=0),
        lambda d: d.update(authority_level=0),
        lambda d: d["events"][0].update(section_id="missing"),
        lambda d: d.update(events=[]),
    ],
)
def test_invalid_metadata(tmp_path, change):
    with pytest.raises((SafetyError, ValidationError)):
        parse_document(write_variant(tmp_path, "catalog.md", change))


@pytest.mark.parametrize(
    "body", ["ordinary text", "---json\n{}", "x" * 200001], ids=["plain", "delimiter", "oversized"]
)
def test_invalid_envelope(tmp_path, body):
    path = tmp_path / "bad.md"
    path.write_text(body)
    with pytest.raises(SafetyError):
        parse_document(path)


@pytest.mark.parametrize(
    "suffix", ["\n## learn\nduplicate", "\n## invalid heading\ntext", "\n## empty\n"]
)
def test_invalid_sections(tmp_path, suffix):
    path = tmp_path / "catalog.md"
    path.write_text(
        Path("policies/corpus/catalog.md").read_text(encoding="utf-8") + suffix, encoding="utf-8"
    )
    with pytest.raises(SafetyError):
        parse_document(path)


def test_empty_or_duplicate_corpus(tmp_path):
    with pytest.raises(SafetyError):
        parse_directory(tmp_path)
    content = Path("policies/corpus/catalog.md").read_bytes()
    (tmp_path / "a.md").write_bytes(content)
    (tmp_path / "b.md").write_bytes(content)
    with pytest.raises(SafetyError):
        parse_directory(tmp_path)


@pytest.mark.parametrize(
    "field,value", [("policy_id", "MISSING"), ("section_id", "absent"), ("event_id", "MISSING")]
)
def test_broken_relation(registry, tmp_path, field, value):
    path = write_variant(
        tmp_path, "learning_update.md", lambda d: d["events"][0]["target"].update({field: value})
    )
    docs = tuple(
        parse_document(path) if d.metadata.policy_id == "CF-P-LEARNING-UPDATE" else d
        for d in registry.documents
    )
    with pytest.raises(SafetyError, match="Broken"):
        PolicyRegistry(docs)


@pytest.mark.parametrize(
    "change",
    [
        lambda d: d["events"][0].update(effective_from="2031-01-01"),
        lambda d: d["events"][0].update(effective_to="2031-01-01"),
        lambda d: d["events"][0].update(affected_components=["copay"]),
        lambda d: d["events"][0].update(event_id="CF-E-LEARN"),
        lambda d: d["events"][0].update(
            action="RESTORE", components=[], affected_components=["item_cap", "covered_plans"]
        ),
        lambda d: d["events"][0].update(
            target={
                "policy_id": "CF-P-LEARNING-UPDATE",
                "section_id": "learning_cap",
                "event_id": "CF-E-LEARN-UP",
            }
        ),
    ],
)
def test_integrity_failures(registry, tmp_path, change):
    path = write_variant(tmp_path, "learning_update.md", change)
    docs = tuple(
        parse_document(path) if d.metadata.policy_id == "CF-P-LEARNING-UPDATE" else d
        for d in registry.documents
    )
    with pytest.raises(SafetyError):
        PolicyRegistry(docs)


def test_ambiguous_overlap_is_explicit(registry, tmp_path):
    def add_conflict(d):
        extra = dict(d["events"][0])
        extra["event_id"] = "CF-E-COLLISION"
        extra["components"] = [
            {"key": "item_cap", "value": "199.29"},
            {"key": "covered_plans", "value": ["Sprout", "Canopy"]},
        ]
        d["events"].append(extra)

    path = write_variant(tmp_path, "catalog.md", add_conflict)
    docs = tuple(
        parse_document(path) if d.metadata.policy_id == "CF-P-CATALOG" else d
        for d in registry.documents
    )
    with pytest.raises(SafetyError, match="CONFLICT"):
        PolicyRegistry(docs)


@pytest.mark.parametrize(
    "when,expected",
    [
        ("2032-09-10", "tool_use_statement"),
        ("2032-09-11", "tool_completion_certificate"),
        ("2032-10-18", "tool_completion_certificate"),
        ("2032-10-19", None),
        ("2032-11-26", None),
        ("2032-11-27", "tool_use_statement"),
        ("2033-01-01", "tool_use_statement"),
    ],
)
def test_temporal_registry(registry, when, expected):
    evidence = registry.reconcile(())
    resolution = registry.resolve(
        evidence, PolicyContext(date.fromisoformat(when), "Canopy", "CF-TOOL")
    )
    if expected is None:
        assert resolution.status == PolicyResolutionStatus.INCOMPLETE
        assert resolution.missing == ("required_support",)
    else:
        assert resolution.status == PolicyResolutionStatus.COMPLETE
        assert resolution.text("required_support") == expected
    assert resolution.text("copay") == "0.047"
    assert resolution.text("annual_cap") == "2967.45"


@pytest.mark.parametrize("when,cap", [("2032-05-08", "137.25"), ("2032-05-09", "163.85")])
def test_full_amendment(registry, when, cap):
    r = registry.resolve(
        registry.reconcile(()), PolicyContext(date.fromisoformat(when), "Sprout", "CF-LEARN")
    )
    assert r.text("item_cap") == cap
    assert r.items("covered_plans") == ("Sprout", "Canopy")
    assert r.text("required_support") == "attendance_record"


def test_closure_has_base_even_when_only_amendment_seed(registry):
    seed = "CF-P-EVIDENCE-CYCLE/replace_tool_support"
    closure = registry.closure((seed,))
    assert len(closure.included_sections) == 4
    assert len(closure.traversed_relationships) == 3
    assert "CF-P-EVIDENCE/tool_support" in closure.included_sections
    assert closure == registry.closure((seed, seed))
    with pytest.raises(SafetyError):
        registry.closure(("CF-P-GUIDE/questions",))


def test_forged_authoritative_evidence_rejected(registry):
    evidence = registry.reconcile(())
    with pytest.raises(SafetyError, match="not reconciled"):
        registry.resolve(replace(evidence), PolicyContext(date(2032, 4, 1), "Sprout", "CF-LEARN"))


def test_chunk_windows_do_not_merge_sections(registry):
    original = registry.documents[0]
    first = original.sections[0]
    expanded = replace(original, sections=(replace(first, text="word " * 250),))
    chunks = chunk_documents((expanded,))
    assert len(chunks) == 3
    assert len({c.section_id for c in chunks}) == 1
