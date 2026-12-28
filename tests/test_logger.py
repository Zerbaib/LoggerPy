"""Tests of the console and file logs."""

import io
import re
import sys
import threading
from collections.abc import Callable
from pathlib import Path

import pytest

from loggerpy import Log, setup

STAMP = r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d"
CATEGORIES = [
    (Log.error, "[ERROR]", "\033[31m"),
    (Log.warn, "[WARN] ", "\033[33m"),
    (Log.info, "[INFO] ", "\033[32m"),
    (Log.log, "[LOG]  ", "\033[0m"),
    (Log.sql, "[SQL]  ", "\033[34m"),
]
Logs = Callable[[], str]
Capture = pytest.CaptureFixture[str]


@pytest.mark.parametrize(("write", "category", "color"), CATEGORIES)
def test_line_format(
    write: Callable[[object], None],
    category: str,
    color: str,
    logs: Logs,
    capsys: Capture,
) -> None:
    write("hello 🔱")
    expected = f"{STAMP} - {re.escape(category)} - hello 🔱\n"
    assert re.fullmatch(expected, logs())
    assert capsys.readouterr().out == f"{category} hello 🔱\n"


@pytest.mark.parametrize(("write", "category", "color"), CATEGORIES)
def test_colors_only_in_a_terminal(
    write: Callable[[object], None],
    category: str,
    color: str,
    logs: Logs,
    capsys: Capture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    write("x")
    assert capsys.readouterr().out == f"{color}{category}\033[0m x\n"
    assert "\033" not in logs()


@pytest.mark.parametrize(
    ("level", "shown"),
    [
        ("all", "ewils"),
        ("info", "ewi"),
        ("warn", "ew"),
        ("error", "e"),
        ("sql", "s"),
        ("none", ""),
    ],
)
def test_levels(
    level: str, shown: str, log_folder: Path, capsys: Capture
) -> None:
    setup(level=level)
    for (write, _, _), text in zip(CATEGORIES, "ewils", strict=True):
        write(text)
    saved = "".join(f.read_text() for f in log_folder.glob("*"))
    for output in (capsys.readouterr().out, saved):
        assert "".join(x[-1] for x in output.splitlines()) == shown


def test_unknown_level_changes_nothing(tmp_path: Path, logs: Logs) -> None:
    with pytest.raises(ValueError, match="Unknown level 'debug'"):
        setup(level="debug", folder=tmp_path / "other")
    Log.sql("still logged")
    assert "still logged" in logs()
    assert not (tmp_path / "other").exists()


def test_one_file_per_run_in_the_chosen_folder(tmp_path: Path) -> None:
    folder = tmp_path / "deep" / "folder"
    setup(folder=folder)
    assert not folder.exists()
    Log.info("a")
    Log.info("b")
    (file,) = folder.iterdir()
    assert re.fullmatch(r"\d\dh\d\d_\d\d-\d\d-\d{4}\.log", file.name)
    assert len(file.read_text().splitlines()) == 2


def test_message_can_be_any_object(logs: Logs) -> None:
    Log.error(ValueError("boom"))
    assert logs().endswith("[ERROR] - boom\n")


def test_unencodable_message_is_replaced(
    logs: Logs, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw = io.BytesIO()
    console = io.TextIOWrapper(raw, encoding="cp1252")
    monkeypatch.setattr(sys, "stdout", console)
    Log.info("🔱")
    assert raw.getvalue().decode("utf-8").rstrip() == "[INFO]  🔱"
    Log.info("bad \ud800")
    assert logs().endswith("bad ?\n")


def test_utf8_console_replaces_invalid_text(
    logs: Logs, monkeypatch: pytest.MonkeyPatch
) -> None:
    console = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
    monkeypatch.setattr(sys, "stdout", console)
    Log.info("bad \ud800")
    assert logs().endswith("bad ?\n")


def test_program_without_console(
    logs: Logs, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sys, "stdout", None)
    Log.info("hidden")
    assert "hidden" in logs()


def test_threads_do_not_mix_lines(logs: Logs) -> None:
    def work() -> None:
        for _ in range(50):
            Log.info("x" * 100)

    threads = [threading.Thread(target=work) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    lines = logs().splitlines()
    assert len(lines) == 400
    assert all(line.endswith(" - " + "x" * 100) for line in lines)
