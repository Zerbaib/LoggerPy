"""Try LoggerPy by hand.

uv run main.py                 every category once
uv run main.py --level warn    only some categories
uv run main.py --live          live logs, a new line every second
"""

import argparse
import time
import traceback

from loggerpy import Log, setup
from loggerpy.logger import LEVELS


def show_categories() -> None:
    """Log one message of each category, then a traceback."""
    Log.info("🔱 Started")
    Log.log("A detail")
    Log.sql("SELECT * FROM users WHERE id = 1")
    Log.warn("Be careful")
    try:
        int("not a number")
    except ValueError:
        Log.error(traceback.format_exc().rstrip())


def follow() -> None:
    """Log a line every second until Ctrl+C."""
    count = 0
    try:
        while True:
            count += 1
            Log.info(f"Live line {count}")
            time.sleep(1)
    except KeyboardInterrupt:
        Log.warn("Stopped")


def main() -> None:
    """Read the options and write the logs."""
    parser = argparse.ArgumentParser(description="Try LoggerPy")
    parser.add_argument("--level", choices=LEVELS, default="all")
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9999)
    args = parser.parse_args()

    setup(level=args.level, live=args.live, host=args.host, port=args.port)
    show_categories()
    if args.live:
        follow()


if __name__ == "__main__":
    main()
