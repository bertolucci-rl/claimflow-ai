"""Five targeted guard-removal experiments in disposable copies, never the working tree."""

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MUTANTS = (
    (
        "source-support",
        "app/documents/validation.py",
        "if len(fields) != 1 or fields[0].text != candidate.raw_value:",
        "if len(fields) != 1:",
        "tests/unit/test_facts.py",
    ),
    (
        "assessment-status",
        "app/decision/gate.py",
        "or verification.status != VerificationStatus.VERIFIED",
        "or False",
        "tests/unit/test_boundary_adversaries.py::test_gate_cannot_finalize_incomplete_assessment",
    ),
    (
        "revision-binding",
        "app/state/repository.py",
        "if exact_revision and header.based_on_revision != state.evidence_revision:",
        "if False:",
        "tests/unit/test_guard_removal.py::test_receipt_revision_is_required_even_when_content_is_unchanged",
    ),
    (
        "atomic-invalidation",
        "app/state/repository.py",
        "authorization=None,",
        "authorization=previous.authorization,",
        "tests/unit/test_decision_safety.py::test_i20_changed_dependency_invalidates_authorization",
    ),
    (
        "response-immutability",
        "app/conversation/projection.py",
        "@dataclass(frozen=True, slots=True)",
        "@dataclass(slots=True)",
        "tests/unit/test_conversation_boundary.py::test_i21_projection_is_detached_and_has_no_write_capability",
    ),
)


def main() -> int:
    failed = False
    for name, relative, before, after, selection in MUTANTS:
        with tempfile.TemporaryDirectory(prefix="claimflow-mutant-") as folder:
            target = Path(folder)
            for directory in ("app", "tests", "policies"):
                shutil.copytree(
                    ROOT / directory,
                    target / directory,
                    ignore=shutil.ignore_patterns("__pycache__"),
                )
            shutil.copy2(ROOT / "pyproject.toml", target / "pyproject.toml")
            source = target / relative
            original = source.read_text(encoding="utf-8")
            if before not in original:
                raise RuntimeError(f"Guard moved: update the explicit mutant {name}")
            source.write_text(original.replace(before, after), encoding="utf-8")
            run = subprocess.run(
                [sys.executable, "-B", "-m", "pytest", "-q", selection],
                cwd=target,
                capture_output=True,
                text=True,
                timeout=90,
            )
            # Collection/setup errors are not successful detection of unsafe behavior.
            killed = run.returncode == 1 and "failed" in run.stdout and "ERROR" not in run.stdout
            print(f"{name}: {'DETECTED' if killed else 'NOT DETECTED'}")
            if not killed:
                failed = True
                print(run.stdout, run.stderr)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
