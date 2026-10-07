from pathlib import Path

import pytest

from app.policy.registry import PolicyRegistry
from ingest.parser import parse_directory


@pytest.fixture
def registry() -> PolicyRegistry:
    return PolicyRegistry(parse_directory(Path("policies/corpus")))
