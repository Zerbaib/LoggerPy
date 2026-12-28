"""Console, file and live logs, one file per run."""

import io
import sys
import threading
from datetime import datetime
from pathlib import Path

from loggerpy.server import LiveServer

RESET = "\033[0m"
RED = "\033[31m"
GREEN = "\033[32m"
ORANGE = "\033[33m"
BLUE = "\033[34m"

# Padded so that the messages are aligned
ERROR = "[ERROR]"
WARN = "[WARN] "
INFO = "[INFO] "
LOG = "[LOG]  "
SQL = "[SQL]  "

# Categories shown for each level
LEVELS = {
    "all": {ERROR, WARN, INFO, LOG, SQL},
    "info": {ERROR, WARN, INFO},
    "warn": {ERROR, WARN},
    "error": {ERROR},
    "sql": {SQL},
    "none": set(),
}

# One file per run, named after the start of the program
FILE_NAME = datetime.now().strftime("%Hh%M_%d-%m-%Y.log")


class State:
    """Current settings, changed by setup."""

    level = "all"
    log_file = Path("logs") / FILE_NAME
    server: LiveServer | None = None


# Held while a line is written, to keep the same order everywhere
lock = threading.RLock()


def setup(
    *,
    level: str = "all",
    folder: str | Path = "logs",
    live: bool = False,
    host: str = "127.0.0.1",
    port: int = 9999,
) -> None:
    """Configure the logs. Without it, the default values are used.

    A new call replaces all the previous settings.

    Args:
        level: "all", "info", "warn", "error", "sql" or "none"
        folder: folder of the log files, created with the first line
        live: start the live log server. It has no authentication: anyone
            who can reach it can read the logs
        host: address of the live log server, "0.0.0.0" to accept other
            machines
        port: port of the live log server

    Raises:
        ValueError: if the level does not exist
    """
    if level not in LEVELS:
        msg = f"Unknown level {level!r}, expected one of {', '.join(LEVELS)}"
        raise ValueError(msg)
    with lock:
        State.level = level
        State.log_file = Path(folder) / FILE_NAME
        if State.server is not None:
            State.server.close()
            State.server = None
        if live:
            start_server(host, port)


def start_server(host: str, port: int) -> None:
    """Start the live log server, or warn if the address is not usable."""
    try:
        State.server = LiveServer(host, port, lock, history)
    except OSError as e:
        Log.warn(f"Live log server not started on {host}:{port}: {e}")
        return
    Log.info(f"Live log server on {host}:{State.server.port}")


def history() -> bytes:
    """Return the lines already written by this run."""
    return State.log_file.read_bytes() if State.log_file.exists() else b""


def utf8_console() -> None:
    """Write the console output in UTF-8.

    Without a real terminal, Python on Windows may use cp1252, which
    cannot encode emojis and makes print fail. Invalid characters are
    replaced for the same reason.
    """
    stream = sys.stdout
    if isinstance(stream, io.TextIOWrapper) and (
        stream.encoding != "utf-8" or stream.errors != "replace"
    ):
        stream.reconfigure(encoding="utf-8", errors="replace")


def colored() -> bool:
    """Tell if the console is a terminal, able to show ANSI colors."""
    return sys.stdout is not None and sys.stdout.isatty()


def write(category: str, message: object) -> None:
    """Add a line to the log file and send it to the live clients."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"{timestamp} - {category} - {message}\n"
    data = line.encode("utf-8", errors="replace")
    State.log_file.parent.mkdir(parents=True, exist_ok=True)
    with State.log_file.open("ab") as file:
        file.write(data)
    if State.server is not None:
        State.server.publish(data)


def emit(category: str, color: str, message: object) -> None:
    """Print and save a message if its category is enabled."""
    with lock:
        if category not in LEVELS[State.level]:
            return
        utf8_console()
        shown = f"{color}{category}{RESET}" if colored() else category
        print(f"{shown} {message}", flush=True)
        write(category, message)


class Log:
    """Print and save the logs by category."""

    @staticmethod
    def error(message: object) -> None:
        """Log an error, in red."""
        emit(ERROR, RED, message)

    @staticmethod
    def warn(message: object) -> None:
        """Log a warning, in orange."""
        emit(WARN, ORANGE, message)

    @staticmethod
    def info(message: object) -> None:
        """Log an information, in green."""
        emit(INFO, GREEN, message)

    @staticmethod
    def log(message: object) -> None:
        """Log a detail, without color."""
        emit(LOG, RESET, message)

    @staticmethod
    def sql(message: object) -> None:
        """Log a SQL query, in blue."""
        emit(SQL, BLUE, message)
