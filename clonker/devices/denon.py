# The Clonker 20000
# clonker/devices/denon.py
# Clonker Designed by David Jacobson

"""Single-owner Denon AVR adapter with one operation and no backlog.

Select a receiver, start one command and service through completion and idle.
Session owns all socket progress. A complete command means local acceptance
only. CR reports are unsolicited observations, never acknowledgements.
By default writes are unpaced. Optional adaptive pacing gates the next
write after each success, including discrete commands.
All targets use monotonic seconds. Input observations use monotonic_ns.
"""

from dataclasses import dataclass
from ipaddress import IPv4Address
from math import isfinite
from time import monotonic

from clonker.net.tcp import Operation, Session
from clonker.net.tcp_native import NativeSession


_VOLUME = ("MVUP", "MVDOWN")
_COMMANDS = (*_VOLUME, "MUON", "MUOFF", "MSQUICK1", "MSQUICK2", "MSQUICK3", "MSMOVIE")
_PATHS = {"/goform/formiPhoneAppDirect.xml?" + name: name for name in _COMMANDS}
_PAYLOADS = {name: (name + "\r").encode("ascii") for name in (*_COMMANDS, "MV?")}


def route(kind, method, path):
    """For validated Denon HTTP actions return a TCP command or None for HTTP."""
    if kind in ("fundamental", "custom") and method == "GET":
        return _PATHS.get(path)
    return None


@dataclass
class Command:
    """Caller-retained progress record. Treat fields as read-only."""

    name: str
    observed_ns: int | None
    eligible: float
    deadline: float
    write: Operation | None = None
    outcome: str = "pending"


def spacing_ns(previous, current):
    """Compute the interval AFTER current from two successful inputs."""
    baseline = 50_000_000
    if (previous is None or current.name not in _VOLUME
            or previous.name != current.name or current.observed_ns is None
            or previous.observed_ns is None):
        return baseline
    gap = current.observed_ns - previous.observed_ns
    # The 200 ms reset also falls outside the 80 ms attack zone.
    if not 0 < gap < 80_000_000:
        return baseline
    delta = min(60, (80_000_000 - gap) // 1_000_000)
    return baseline - 25_000_000 * delta * delta // 3600


class Denon:
    """Own one persistent session. Optional write overrides require NativeSession."""

    def __init__(self, session=None, *, adaptive_pacing=False,
                 volume_mode=None, discrete_mode=None):
        if volume_mode is not None or discrete_mode is not None:
            if not isinstance(session, NativeSession):
                raise ValueError("write overrides require NativeSession")
        self.session = Session() if session is None else session
        if self.session.endpoint is not None:
            raise ValueError("expected a detached session")
        self._adaptive_pacing = adaptive_pacing
        self._volume_mode = volume_mode
        self._discrete_mode = discrete_mode
        self.endpoint = None
        self.reports = 0
        self.pending = None
        self.eligible = 0.0
        self._previous = None
        self._fragment = bytearray()

    def select(self, endpoint, *, tcp_port=23):
        """Ignore the configured HTTP port. Cancel before changing TCP destination."""
        target = (str(IPv4Address(endpoint.partition(":")[0])), tcp_port)
        if type(tcp_port) is not int or not 1 <= tcp_port <= 65535:
            raise ValueError("invalid TCP port")
        if target != self.endpoint:
            self.close()
            self.endpoint = target

    def start(self, name, deadline, *, observed_ns=None):
        """Admit one explicit request. MV? is a diagnostic only."""
        if self.endpoint is None or self.pending is not None:
            raise RuntimeError("select a receiver and finish pending work first")
        if name not in _PAYLOADS or not isfinite(deadline):
            raise ValueError("invalid command or deadline")
        if observed_ns is not None and type(observed_ns) is not int:
            raise TypeError("expected integer nanoseconds")
        if deadline <= monotonic():
            raise TimeoutError("expired Denon request")
        self.pending = Command(name, observed_ns, self.eligible, deadline)
        return self.pending

    def service(self, until=0):
        """Advance one turn, returning complete status lines without CR.

        Poll at most once, clipping the caller's absolute wait to pacing and
        expiry. Retire on failure and propagate the original exception.
        """
        op = self.pending
        stream = self.session
        try:
            if op:
                now = monotonic()
                if stream.pending is None and now >= op.deadline:
                    raise TimeoutError("Denon command expired")
                if stream.endpoint is None:
                    stream.begin(self.endpoint, op.deadline)
                if stream.connected and op.write is None:
                    if now < op.eligible:
                        until = min(until, op.eligible, op.deadline)
                    else:
                        mode = self._volume_mode if op.name in _VOLUME else self._discrete_mode
                        options = {} if mode is None else {"mode": mode}
                        op.write = stream.start_write(_PAYLOADS[op.name], op.deadline, **options)
            if stream.endpoint is None:
                return []
            chunk = stream.service(until)
            if op and op.write and op.write.outcome == "complete":
                if self._adaptive_pacing:
                    interval = spacing_ns(self._previous, op)
                    self.eligible = op.write.ended + interval / 1e9
                    self._previous = op
                op.outcome = "complete"
                self.pending = None
            elif op and stream.pending is None and monotonic() >= op.deadline:
                raise TimeoutError("Denon command expired")
            return self._reports(chunk or b"")
        except BaseException as error:
            self._retire("failed", error)
            raise

    def _reports(self, chunk):
        """Discard oversized lines through the next CR, including across turns."""
        reports = []
        for byte in chunk:
            if byte == 13:
                if self._fragment:
                    reports.append(bytes(self._fragment))
                self._fragment = bytearray()
            elif self._fragment is not None:
                if len(self._fragment) == 256:
                    self._fragment = None
                else:
                    self._fragment.append(byte)
        self.reports += len(reports)
        return reports

    def _retire(self, outcome, error=None):
        if self.pending:
            self.pending.outcome = outcome
            self.pending = None
        self._previous = None
        self.eligible = 0.0
        self._fragment = bytearray()
        self.session.retire(error)

    def cancel(self):
        """Abandon pending work and its stream. Keep the selected destination."""
        if self.pending:
            self._retire("cancelled")

    def close(self):
        """Cancel, forget the receiver and release even an idle stream."""
        self.endpoint = None
        self._retire("cancelled")
