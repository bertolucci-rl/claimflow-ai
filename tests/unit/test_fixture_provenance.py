import hashlib
import json
import shutil
from pathlib import Path

from scripts.normalize_policy_design import build
from tests.conftest import ROOT


def test_normalized_policy_fixture_is_reproducible_and_source_bound(tmp_path: Path) -> None:
    shutil.copytree(ROOT / "policies", tmp_path / "policies")
    build(tmp_path)
    assert (tmp_path / "policies/normalized.json").read_bytes() == (
        ROOT / "policies/normalized.json"
    ).read_bytes()
    plan = json.loads((ROOT / "policies/registry.plan.json").read_text(encoding="utf-8"))
    docs = {d["policy_id"]: d for d in plan["documents"]}
    normalized = json.loads((ROOT / "policies/normalized.json").read_text(encoding="utf-8"))
    for event in normalized["events"]:
        source = ROOT / "policies" / docs[event["policy_id"]]["path"]
        assert (
            event["source_sha256"]
            == hashlib.sha256(source.read_text(encoding="utf-8").encode()).hexdigest()
        )
