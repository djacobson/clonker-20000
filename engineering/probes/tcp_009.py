"""Experimental single-owner TCP session for numeric IPv4 loopback peers."""

import errno
import selectors
import socket
from time import monotonic


def remaining(end):
    seconds = end - monotonic()
    if seconds <= 0:
        raise TimeoutError("operation budget exhausted")
    return seconds


class Session:
    sock = None
    pending = False
    connected = False
    accepted = 0

    def retire(self):
        sock, self.sock = self.sock, None
        self.connected = False
        self.pending = False
        if sock is not None:
            sock.close()

    def begin(self, address, end):
        remaining(end)
        if self.sock and self.address == address:
            return
        self.retire()
        self.address = address
        self.accepted = 0
        self.sock = socket.socket()
        self.sock.setblocking(False)
        error = self.sock.connect_ex(address)
        if error not in (0, errno.EINPROGRESS):
            raise OSError(error, "connect_ex")
        self.pending = bool(error)
        self.connected = not self.pending

    def finish(self, end):
        """Only after write readiness. SO_ERROR is consumed here once."""
        remaining(end)
        error = self.sock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
        if error:
            raise OSError(error, "connect")
        self.pending = False
        self.connected = True

    def take(self):
        if not self.connected:
            raise RuntimeError("no connected socket")
        sock, self.sock = self.sock, None
        self.connected = False
        return sock

    def send_step(self, data, end):
        remaining(end)
        try:
            count = self.sock.send(data)
        except BlockingIOError:
            return 0
        if not count:
            raise ConnectionError("zero send")
        self.accepted += count
        remaining(end)
        return count

    def read_step(self, end):
        remaining(end)
        try:
            data = self.sock.recv(4096)
        except BlockingIOError:
            return None
        if not data:
            raise EOFError("peer FIN")
        return data

    def wait(self, events, end):
        with selectors.DefaultSelector() as selector:
            selector.register(self.sock, events)
            while True:
                ready = selector.select(remaining(end))
                remaining(end)
                if ready:
                    return ready[0][1]

    def connect(self, address, end):
        self.begin(address, end)
        if self.pending:
            self.wait(selectors.EVENT_WRITE, end)
            self.finish(end)

    def send(self, data, end):
        self.accepted = 0
        view = memoryview(data)
        while view:
            count = self.send_step(view, end)
            if not count:
                self.wait(selectors.EVENT_WRITE, end)
            view = view[count:]

    def read(self, end):
        while True:
            self.wait(selectors.EVENT_READ, end)
            data = self.read_step(end)
            if data is not None:
                return data

    def __enter__(self):
        return self

    def __exit__(self, kind, primary, traceback):
        if primary is not None:
            primary.add_note(f"9001 TCP_OPERATION_FAILED {self.accepted=} {self.pending=}")
        try:
            self.retire()
        except OSError as cleanup:
            if primary is None:
                raise
            primary.add_note(f"9002 TCP_CLOSE_FAILED {cleanup!r}")
