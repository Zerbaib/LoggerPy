"""Shared fixtures."""

from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

import loggerpy
from loggerpy.logger import State


@pytest.fixture(autouse=True)
def log_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Path]:
    """Run each test in an empty folder, with the default settings."""
    monkeypatch.chdir(tmp_path)
    loggerpy.setup()
    yield tmp_path / "logs"
    loggerpy.setup()


@pytest.fixture
def logs() -> Callable[[], str]:
    """Return a function reading the current log file."""
    return lambda: State.log_file.read_bytes().decode("utf-8")
