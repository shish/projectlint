import json
import subprocess
from pathlib import Path

from projectlint.__main__ import get_rules, matches_baseline
from projectlint.common import Project, satisfies_constraint
from projectlint.rules.dependabot import DependabotPip
from projectlint.rules.docker import DockerBaseImages
from projectlint.rules.js import NpmCheckScript
from projectlint.rules.python import PyProject, RequirementsTxt


def test_version_constraint_comparison() -> None:
    assert satisfies_constraint("^12.5", "^12.1")
    assert not satisfies_constraint("^11.5", "^12.1")


def test_rule_registration_and_baseline_matching() -> None:
    assert any(rule.__name__ == "PyProject" for rule in get_rules())
    assert matches_baseline("Error: example: issue", ["Error: *"])


def test_requirements_txt_is_discouraged(tmp_path: Path) -> None:
    requirements = tmp_path / "requirements.txt"
    requirements.write_text("pytest\n")

    messages = [info.message for info in RequirementsTxt(Project(tmp_path)).check()]

    assert messages == ["requirements.txt is deprecated, use pyproject.toml"]


def test_docker_scratch_does_not_need_a_tag(tmp_path: Path) -> None:
    dockerfile = tmp_path / "Dockerfile"
    dockerfile.write_text("FROM scratch\n")

    assert list(DockerBaseImages(Project(tmp_path)).check()) == []


def test_docker_debian_forky_is_supported(tmp_path: Path) -> None:
    dockerfile = tmp_path / "Dockerfile"
    dockerfile.write_text("FROM debian:forky\n")

    assert list(DockerBaseImages(Project(tmp_path)).check()) == []


def test_dependabot_only_applies_to_github_repositories(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text("[project]\nname = 'example'\n")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "remote", "add", "origin", "https://gitlab.com/example/project"], cwd=tmp_path, check=True)

    assert not DependabotPip(Project(tmp_path)).active()

    subprocess.run(
        ["git", "remote", "set-url", "origin", "https://github.com/example/project"],
        cwd=tmp_path,
        check=True,
    )

    assert DependabotPip(Project(tmp_path)).active()


def test_python_checks_require_pytest_plugins_and_options(tmp_path: Path) -> None:
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text(
        """
[project]
requires-python = ">=3.13"

[dependency-groups]
dev = ["pytest", "ruff", "ty"]
"""
    )

    messages = [info.message for info in PyProject(Project(tmp_path)).check()]

    assert any("pytest-ruff" in message for message in messages)
    assert any("pytest-ty" in message for message in messages)
    assert any("pytest-cov" in message for message in messages)
    assert any("--cov" in message for message in messages)
    assert any("--ty" in message for message in messages)


def test_python_checks_accept_list_pytest_options(tmp_path: Path) -> None:
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text(
        """
[project]
requires-python = ">=3.13"

[dependency-groups]
dev = ["pytest", "pytest-cov", "ruff", "ty", "pytest-ruff", "pytest-ty"]

[tool.pytest]
addopts = ["--cov", "--ty", "--ruff", "--ruff-format"]
"""
    )

    messages = [info.message for info in PyProject(Project(tmp_path)).check()]

    assert not any("addopts" in message for message in messages)


def test_python_checks_prefer_native_pytest_config(tmp_path: Path) -> None:
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text(
        """
[project]
requires-python = ">=3.13"

[dependency-groups]
dev = ["pytest", "pytest-cov", "ruff", "ty", "pytest-ruff", "pytest-ty"]

[tool.pytest.ini_options]
addopts = "--cov --ty --ruff --ruff-format"
"""
    )

    messages = [info.message for info in PyProject(Project(tmp_path)).check()]

    assert messages == ["tool.pytest.ini_options is deprecated, use tool.pytest"]


def test_javascript_check_script_runs_all_check_categories(tmp_path: Path) -> None:
    package_json = tmp_path / "package.json"
    package_json.write_text(
        json.dumps({"scripts": {"check": "npm run test && npm run typecheck && npm run lint && npm run format:check"}})
    )

    assert list(NpmCheckScript(Project(tmp_path)).check()) == []


def test_javascript_check_script_recognizes_direct_tools(tmp_path: Path) -> None:
    package_json = tmp_path / "package.json"
    package_json.write_text(json.dumps({"scripts": {"check": "npx biome ci . && npx tsc --noEmit && npm run test"}}))

    assert list(NpmCheckScript(Project(tmp_path)).check()) == []
