# LoggerPy

Simple console, file and live network logs for Python projects. It has no
dependency and needs Python 3.10 or later.

## Install

```sh
uv add git+https://github.com/Zerbaib/LoggerPy
# or
pip install git+https://github.com/Zerbaib/LoggerPy
```

Add `@dev` at the end of the URL for the development version.

## Usage

```python
from loggerpy import Log

Log.error("Something failed")
Log.warn("Be careful")
Log.info("Started")
Log.log("A detail")
Log.sql("SELECT 1")
```

The console shows the category, in color in a terminal, and the message:

```
[INFO]  Started
```

Each run writes to its own file, such as `logs/02h34_26-12-2026.log`. Runs
started in the same minute share the same file.

```
2026-12-26 02:34:23 - [ERROR] - Something failed
2026-12-26 02:34:23 - [WARN]  - Be careful
2026-12-26 02:34:23 - [INFO]  - Started
2026-12-26 02:34:23 - [LOG]   - A detail
2026-12-26 02:34:23 - [SQL]   - SELECT 1
```

## Settings

Call `setup` once at the start of the program to change the default values:

```python
from loggerpy import setup

setup(level="info", folder="logs")
```

| Setting  | Default       | Description                             |
| -------- | ------------- | --------------------------------------- |
| `level`  | `"all"`       | Categories to log, see below            |
| `folder` | `"logs"`      | Folder of the log files                 |
| `live`   | `False`       | Start the live log server               |
| `host`   | `"127.0.0.1"` | Address of the live log server          |
| `port`   | `9999`        | Port of the live log server             |

| Level   | Categories                  |
| ------- | --------------------------- |
| `all`   | ERROR, WARN, INFO, LOG, SQL |
| `info`  | ERROR, WARN, INFO           |
| `warn`  | ERROR, WARN                 |
| `error` | ERROR                       |
| `sql`   | SQL                         |
| `none`  | None                        |

## Live logs

With `setup(live=True)`, a TCP client receives the lines already in the log
file, then every new line:

```sh
nc 127.0.0.1 9999
```

Use `host="0.0.0.0"` to accept other machines. **There is no authentication
or encryption**: anyone who can reach the port can read the logs.

## Development

```sh
uv sync
uv run pytest --cov
uv run ruff check
uv run ruff format
```
