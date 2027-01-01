from projectlint.__main__ import get_rules, matches_baseline
from projectlint.common import satisfies_constraint


def test_version_constraint_comparison() -> None:
    assert satisfies_constraint("^12.5", "^12.1")
    assert not satisfies_constraint("^11.5", "^12.1")


def test_rule_registration_and_baseline_matching() -> None:
    assert any(rule.__name__ == "PyProject" for rule in get_rules())
    assert matches_baseline("Error: example: issue", ["Error: *"])
