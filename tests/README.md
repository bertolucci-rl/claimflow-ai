# Tests

P2 executable tests live in `unit/`. Some compose the in-memory core or use real
threads to exercise member-year contention; they require no external services.
Tests elsewhere remain future-layer specifications, not skipped passing tests.

Run `python -m pytest --cov --cov-report=term-missing -q` from the repository root.
Coverage includes branches and excludes docstring-only package initializers.
The threshold is 85%; this is a regression signal, not a safety proof.
Run `python scripts/check_safety_mutants.py` for five disposable guard-removal
experiments. Every mutant must produce an assertion failure, not a collection error.
See [evaluation plan](../docs/evaluation_plan.md) and [P2 results](../docs/p2_report.md).
