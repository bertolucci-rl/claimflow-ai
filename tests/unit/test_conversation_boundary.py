from dataclasses import FrozenInstanceError, fields, replace

import pytest

from app.conversation.projection import project, validate_projection
from app.domain.context import ClaimScope
from app.domain.types import FactField, StaleArtifact
from app.runtime.core import ClaimCore
from app.state.repository import Repository
from tests.conftest import prepare, ready


def test_i21_projection_is_detached_and_has_no_write_capability(
    core: ClaimCore, scope: ClaimScope
) -> None:
    prepare(core, scope)
    ready(core, scope)
    core.writer.write(scope, core.gate.authorize(scope))
    before = core.repository.read(scope)
    view = project(core.repository, scope, "Why is the payable amount smaller?")
    assert view.current_user_message == "Why is the payable amount smaller?"
    assert view.decision is not None
    with pytest.raises(FrozenInstanceError):
        view.evidence_revision = 999
    with pytest.raises(FrozenInstanceError):
        view.decision.amount = 999
    for field in fields(view):
        value = getattr(view, field.name)
        assert not isinstance(value, (dict, list, set, Repository))
        assert not callable(value)
    assert not {"authorization", "writer", "repository", "patch", "callbacks"} & {
        f.name for f in fields(view)
    }
    validate_projection(core.repository, scope, view)
    assert core.repository.read(scope) is before


def test_i21_current_message_changes_without_domain_writes(
    core: ClaimCore, scope: ClaimScope
) -> None:
    prepare(core, scope, support=False)
    core.assessment.resolve_policy(scope)
    core.assessment.assess(scope)
    before = core.repository.read(scope)
    first = project(core.repository, scope, "Which document is missing?")
    second = project(core.repository, scope, "Why is that document required?")
    assert first.current_user_message != second.current_user_message
    assert first.pending_reasons == second.pending_reasons
    assert core.repository.read(scope) is before


def test_i21_forged_or_stale_view_is_rejected(core: ClaimCore, scope: ClaimScope) -> None:
    prepare(core, scope)
    view = project(core.repository, scope, "What happens next?")
    with pytest.raises(StaleArtifact):
        validate_projection(core.repository, scope, replace(view, allowed_actions=("approve",)))
    core.challenge(scope, FactField.SERVICE_DATE, core.repository.read(scope).evidence_revision)
    with pytest.raises(StaleArtifact):
        validate_projection(core.repository, scope, view)
