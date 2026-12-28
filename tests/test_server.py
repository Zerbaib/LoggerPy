"""Tests of the live log server."""

import socket
import time
from collections.abc import Callable
from unittest.mock import MagicMock

import pytest

from loggerpy import Log, server, setup
from loggerpy.logger import State
from loggerpy.server import LiveServer


def wait_until(condition: Callable[[], bool]) -> None:
    """Wait for a background thread."""
    end = time.monotonic() + 5
    while not condition():
        assert time.monotonic() < end, "timeout"
        time.sleep(0.01)


def start() -> LiveServer:
    """Start the live logs on a free port."""
    setup(live=True, port=0)
    assert State.server is not None
    return State.server


def connect(live: LiveServer) -> socket.socket:
    """Connect a client and wait until it is registered."""
    count = len(live.clients)
    client = socket.create_connection(("127.0.0.1", live.port), timeout=5)
    wait_until(lambda: len(live.clients) == count + 1)
    return client


def read_until(client: socket.socket, end: bytes) -> bytes:
    """Read the stream until some text is received."""
    data = b""
    while end not in data:
        chunk = client.recv(4096)
        assert chunk, "disconnected"
        data += chunk
    return data


def test_no_server_by_default() -> None:
    Log.info("x")
    assert State.server is None


def test_clients_get_the_history_then_the_new_lines(
    logs: Callable[[], str],
) -> None:
    live = start()
    Log.info("before 🔱")
    with connect(live) as first, connect(live) as second:
        Log.sql("after")
        for client in (first, second):
            data = read_until(client, b"after\n")
            assert data.decode("utf-8") == logs()
    wait_until(lambda: not live.clients)


def test_client_without_history() -> None:
    setup(level="none", live=True, port=0)
    live = State.server
    assert live is not None
    with connect(live) as client:
        State.level = "all"
        Log.info("first")
        assert read_until(client, b"\n").endswith(b"first\n")


def test_used_port_is_only_a_warning(logs: Callable[[], str]) -> None:
    with socket.create_server(("127.0.0.1", 0)) as other:
        port = other.getsockname()[1]
        setup(live=True, port=port)
    assert State.server is None
    assert f"Live log server not started on 127.0.0.1:{port}" in logs()


def test_new_setup_stops_the_server() -> None:
    live = start()
    with connect(live) as client:
        setup()
        while client.recv(4096):
            pass
    assert not live.clients
    with pytest.raises(OSError):
        socket.create_connection(("127.0.0.1", live.port), timeout=1)


def test_server_can_restart_on_the_same_port() -> None:
    live = start()
    with connect(live):
        setup(live=True, port=live.port)
        assert State.server is not None
        assert State.server.port == live.port


def test_stuck_client_is_dropped(monkeypatch: pytest.MonkeyPatch) -> None:
    live = start()
    client = MagicMock(spec=socket.socket)
    pending = server.queue.Queue()
    pending.put(b"waiting")
    live.clients[client] = pending
    monkeypatch.setattr(server, "MAX_PENDING", 0)
    Log.info("one more line")
    assert client not in live.clients
    assert client.close.called


def test_broken_client_is_dropped() -> None:
    live = start()
    client = MagicMock(spec=socket.socket)
    client.recv.side_effect = OSError
    client.sendall.side_effect = OSError
    live._register(client)
    wait_until(lambda: client not in live.clients)
    assert client.close.called


def test_client_arriving_during_the_close_is_refused() -> None:
    live = start()
    live.close()
    client = MagicMock(spec=socket.socket)
    live._register(client)
    assert client.close.called
    assert not live.clients


def test_failed_accept_does_not_stop_the_server(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # No background thread: accept is only called by the test
    monkeypatch.setattr(server.threading, "Thread", MagicMock())
    live = start()
    live._server.close()
    accepted = []

    def register(client: object) -> None:
        accepted.append(client)
        live._closed = True

    listener = MagicMock(spec=socket.socket)
    listener.accept.side_effect = [OSError, ("client", None), OSError]
    monkeypatch.setattr(live, "_server", listener)
    monkeypatch.setattr(live, "_register", register)
    live._accept()
    assert accepted == ["client"]
