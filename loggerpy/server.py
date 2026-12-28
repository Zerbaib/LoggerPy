"""Live log server.

A TCP client receives the lines already written by this run, then every
new line, as UTF-8 text. There is no authentication: anyone who can reach
the port can read the logs.
"""

import contextlib
import queue
import socket
import threading
import time
from collections.abc import Callable

MAX_PENDING = 5000  # lines waiting for a slow client before it is dropped
RETRY_DELAY = 0.1  # seconds before accepting again after an error


class LiveServer:
    """Send the logs to the connected clients."""

    def __init__(
        self,
        host: str,
        port: int,
        lock: threading.RLock,
        history: Callable[[], bytes],
    ) -> None:
        """Start listening in the background.

        Args:
            host: address to listen on
            port: port to listen on, 0 for any free port
            lock: held by the caller while a line is saved and published,
                so that a new client neither misses a line nor gets it
                twice
            history: returns the lines already saved

        Raises:
            OSError: if the address cannot be used
        """
        self._lock = lock
        self._history = history
        self._closed = False
        # A sender thread per client empties its queue, so a slow or
        # stuck client never blocks the program
        self.clients: dict[socket.socket, queue.Queue[bytes | None]] = {}
        self._server = socket.create_server((host, port))
        self.port: int = self._server.getsockname()[1]
        threading.Thread(target=self._accept, daemon=True).start()

    def publish(self, data: bytes) -> None:
        """Queue a line for every client. The lock must be held."""
        for client, pending in list(self.clients.items()):
            if pending.qsize() > MAX_PENDING:
                self._drop(client)
            else:
                pending.put(data)

    def close(self) -> None:
        """Stop listening and disconnect the clients."""
        with self._lock:
            self._closed = True
            clients = list(self.clients)
        # The shutdown wakes up the thread blocked in accept on Linux
        with contextlib.suppress(OSError):
            self._server.shutdown(socket.SHUT_RDWR)
        self._server.close()
        for client in clients:
            self._drop(client)

    def _accept(self) -> None:
        """Accept clients until the server is closed."""
        while True:
            try:
                client, _ = self._server.accept()
            except OSError:
                if self._closed:
                    return
                time.sleep(RETRY_DELAY)  # e.g. too many open files
                continue
            self._register(client)

    def _register(self, client: socket.socket) -> None:
        """Queue the history, then follow the new lines."""
        pending: queue.Queue[bytes | None] = queue.Queue()
        with self._lock:
            if self._closed:
                client.close()
                return
            pending.put(self._history())
            self.clients[client] = pending
        for target, args in (
            (self._send, (client, pending)),
            (self._wait_end, (client,)),
        ):
            threading.Thread(target=target, args=args, daemon=True).start()

    def _send(
        self, client: socket.socket, pending: "queue.Queue[bytes | None]"
    ) -> None:
        """Send the queued lines to one client until it is dropped."""
        while (data := pending.get()) is not None:
            try:
                client.sendall(data)
            except OSError:
                break
        self._drop(client)

    def _wait_end(self, client: socket.socket) -> None:
        """Drop a client when it disconnects."""
        with contextlib.suppress(OSError):
            while client.recv(1024):
                pass
        self._drop(client)

    def _drop(self, client: socket.socket) -> None:
        """Forget a client and close its connection."""
        with self._lock:
            pending = self.clients.pop(client, None)
        if pending is not None:
            pending.put(None)
        with contextlib.suppress(OSError):
            client.shutdown(socket.SHUT_RDWR)
        client.close()
