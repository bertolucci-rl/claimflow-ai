from dataclasses import replace

import pytest

from app.domain.context import ClaimScope
from app.domain.types import StaleArtifact
from app.runtime.core import ClaimCore
from tests.conftest import prepare, ready


def test_receipt_revision_is_required_even_when_content_is_unchanged(
    core: ClaimCore, scope: ClaimScope
) -> None:
    prepare(core, scope)
    ready(core, scope)
    state = core.repository.read(scope)
    assert state.verification is not None
    with pytest.raises(StaleArtifact):
        core.repository.check(
            state.verification, replace(state, evidence_revision=state.evidence_revision + 1)
        )
