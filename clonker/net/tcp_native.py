# The Clonker 20000
# clonker/net/tcp_native.py
# Clonker Designed by David Jacobson

"""Optional native call policies for single-owner TCP sessions.

Session owns readiness, progress and retirement. Restore nonblocking mode
before reuse or transfer. Blocking calls can outlast any deadline and prevent
cancellation. Local acceptance never proves execution. No automatic replay.
"""

from contextlib import contextmanager
from time import monotonic

from clonker.net.tcp import Session

# CPython on Linux converts socket waits to signed poll milliseconds.
_MAX_TIMEOUT = 2_147_483_647 / 1000


def _validate(mode):
    if type(mode) is str and mode in ("nonblocking", "blocking"):
        return
    if type(mode) is not float or not 0 < mode <= _MAX_TIMEOUT:
        raise ValueError(f"expected nonblocking, blocking or float seconds in (0, {_MAX_TIMEOUT}]")


class NativeSession(Session):
    """Select "nonblocking", "blocking" or a positive float timeout in seconds.

    The default applies to connect, receive and ordinary sends. CPython timeout
    calls use at most the remaining pending budget, independent of poll wake.
    """

    def __init__(self, mode="nonblocking"):
        _validate(mode)
        super().__init__()
        self._default = mode
        self._write_mode = mode

    def start_write(self, data, deadline, *, mode=None):
        """Override sends through the last partial write. None uses the default."""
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
        if mode != "blocking":
            op = self.pending
            if op:
                mode = min(mode, op.deadline - monotonic())
                if mode <= 0:
                    raise TimeoutError("no remaining native budget")
        try:
            if mode == "blocking":
                self._sock.setblocking(True)
            else:
                self._sock.settimeout(mode)
        except BlockingIOError as error:
            # Session treats would-block from recv as a reusable exit.
            raise RuntimeError("cannot enter native mode") from error
        try:
            yield
        except BlockingIOError:
            # A stale read is recoverable only if restoration succeeds.
            self._restore()
            raise
        # Other exceptions retire the socket directly, preserving the cause.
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
