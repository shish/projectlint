import tomllib
import typing as t
from pathlib import Path

from ..common import FileRule, ProjectInfo, ProjectWarning, Versions


class PythonVersions(Versions):
    # FIXME: we skip 3.1 because it gives false-positives that 3.1X is deprecated
    DEPRECATED = [
        "2",
        "3.0",
        "3.2",
        "3.3",
        "3.4",
        "3.5",
        "3.6",
        "3.7",
        "3.8",
        "3.9",
        "3.10",
        "3.11",
        "3.12",
    ]
    STABLE = ["3.13", "3.14", "3.15"]
    UNSTABLE = []


class SetupPy(FileRule):
    RELEVANT_PATTERNS = ["setup.py"]

    def check_file(self, file: Path) -> t.Iterator[ProjectInfo]:
        yield ProjectWarning("setup.py is deprecated, use pyproject.toml", file=file)


class RequirementsTxt(FileRule):
    RELEVANT_PATTERNS = ["requirements.txt"]

    def check_file(self, file: Path) -> t.Iterator[ProjectInfo]:
        yield ProjectWarning("requirements.txt is deprecated, use pyproject.toml", file=file)


class PyProject(FileRule):
    RELEVANT_PATTERNS = ["pyproject.toml"]

    def check_file(self, file: Path) -> t.Iterator[ProjectInfo]:
        data = tomllib.load(file.open("rb"))
        reqpy = data.get("project", {}).get("requires-python")
        okreqs = [f">={v}" for v in PythonVersions.STABLE]
        if not any(reqpy.startswith(f">={v}") for v in PythonVersions.STABLE):
            yield ProjectWarning(
                f"requires-python: {reqpy} should be one of {okreqs}",
                file=file,
                position="project.requires-python",
            )

        if "test" in data.get("project", {}).get("optional-dependencies", {}):
            yield ProjectWarning(
                "project.optional-dependencies.dev is deprecated, use dependency-groups instead",
                file=file,
                position="project.optional-dependencies.dev",
            )

        # check that dependency-groups.dev contains the tools run by pytest
        dev_deps = data.get("dependency-groups", {}).get("dev", [])
        for dependency in ["pytest", "pytest-cov", "ruff", "ty", "pytest-ruff", "pytest-ty"]:
            if not any(
                d == dependency
                or d.startswith(f"{dependency}[")
                or any(d.startswith(f"{dependency}{separator}") for separator in "<>=!~")
                for d in dev_deps
            ):
                yield ProjectWarning(
                    f"dependency-groups.dev should contain {dependency}",
                    file=file,
                    position="dependency-groups.dev",
                )

        pytest_config = data.get("tool", {}).get("pytest", {})
        if "ini_options" in pytest_config:
            yield ProjectWarning(
                "tool.pytest.ini_options is deprecated, use tool.pytest",
                file=file,
                position="tool.pytest.ini_options",
            )

        addopts_value = pytest_config.get("addopts", pytest_config.get("ini_options", {}).get("addopts", ""))
        if isinstance(addopts_value, str):
            addopts = addopts_value.split()
        elif isinstance(addopts_value, list) and all(isinstance(option, str) for option in addopts_value):
            addopts = addopts_value
        else:
            addopts = []
        for option in ["--cov", "--ty", "--ruff", "--ruff-format"]:
            if option not in addopts:
                yield ProjectWarning(
                    f"tool.pytest.ini_options.addopts should contain {option}",
                    file=file,
                    position="tool.pytest.ini_options.addopts",
                )


class PythonVersion(FileRule):
    RELEVANT_PATTERNS = [".python-version"]

    def check_file(self, file: Path) -> t.Iterator[ProjectInfo]:
        first_line = file.open().readline().strip()
        if first_line not in PythonVersions.STABLE + PythonVersions.UNSTABLE:
            yield ProjectWarning(
                f".python-version: {first_line} should be one of {PythonVersions.STABLE + PythonVersions.UNSTABLE}",
                file=file,
            )
