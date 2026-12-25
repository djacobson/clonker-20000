"""Loopback experiment only. Run under an external process timeout.

Native calls can block the sole owner even after readiness. Never share a
descriptor or reenter during service. Retire on error, never retry a send.
"""

import math
from contextlib import contextmanager
from time import monotonic

from clonker.net.tcp import Session


def _validate(mode):
    if mode in ("nonblocking", "blocking"):
        return
    if type(mode) is not float or not math.isfinite(mode) or mode <= 0:
        raise ValueError("expected nonblocking, blocking or positive float seconds")


class ExperimentalSession(Session):
    """Session default for setup, receive and write. Override per admitted write."""

    def __init__(self, mode="nonblocking"):
        _validate(mode)
        super().__init__()
        self._default = mode
        self._write_mode = mode

    def start_write(self, data, deadline, *, mode=None):
        selected = self._default if mode is None else mode
        _validate(selected)
        op = super().start_write(data, deadline)
        self._write_mode = selected
        return op

    @contextmanager
    def _native(self, mode):
        # All reusable exits must restore the baseline descriptor mode.
        if mode == "nonblocking":
            yield
            return
        if mode == "blocking":
            self._sock.setblocking(True)
        else:
            op = self.pending
            if op:
                mode = min(mode, op.deadline - monotonic())
                if mode <= 0:
                    raise TimeoutError("no remaining native budget")
            self._sock.settimeout(mode)
        try:
            yield
        except BlockingIOError:
            # Session can consume EAGAIN and keep the stream.
            self._restore()
            raise
        self._restore()

    def _restore(self):
        try:
            self._sock.setblocking(False)
        except BlockingIOError as error:
            # A mode error must never look like a transient empty receive.
            raise RuntimeError("cannot restore nonblocking mode") from error

    def _connect_ex(self):
        if self._default == "nonblocking":
            return super()._connect_ex()
        with self._native(self._default):
            # connect_ex can encode a CPython timeout as EAGAIN.
            self._sock.connect(self.endpoint)
        return 0

    def _recv(self):
        with self._native(self._default):
            return super()._recv()

    def _send(self):
        with self._native(self._write_mode):
            super()._send()
