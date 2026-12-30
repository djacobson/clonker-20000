# The Clonker 20000
# clonker/system/diagnostic_catalog.py
# Clonker Designed by David Jacobson

"""Permanent event dictionary. Append definitions, never recycle numbers.

Owners supply safe positional fields in declaration order. Include units in
field names for measurements. Keep retired entries readable for old histories.
"""

from logging import DEBUG, ERROR, INFO
from typing import NamedTuple


class Definition(NamedTuple):
    number: int
    symbol: str
    owner: str
    level: int
    fields: tuple[str, ...]
    template: str


# Application lifecycle and normalized control feedback. Requested mode
# can be superseded before the application reaches it.
MODE_REQUESTED = Definition(20001, "MODE_REQUESTED", "main", INFO,
                            ("mode",), "Requested mode=%s")
MODE_ACTIVE = Definition(20002, "MODE_ACTIVE", "main", INFO,
                         ("mode", "admin"), "Actual mode=%s admin=%s")
SHUTDOWN_REQUESTED = Definition(20003, "SHUTDOWN_REQUESTED", "main", INFO,
                                (), "Shutdown requested")
CONTROL_PHASE = Definition(20004, "CONTROL_PHASE", "main", DEBUG,
                           ("phase",), "Control phase=%s")

# Existing native notes. Their operation objects still own the details.
TCP_OPERATION_FAILED = Definition(9001, "TCP_OPERATION_FAILED", "net.tcp", ERROR,
                                  (), "TCP setup, service or deadline failure")
TCP_CLOSE_FAILED = Definition(9002, "TCP_CLOSE_FAILED", "net.tcp", ERROR,
                              (), "TCP close attempt failed")
HTTP_EXCHANGE_FAILED = Definition(9101, "HTTP_EXCHANGE_FAILED", "net.http", ERROR,
                                  (), "HTTP exchange failed")
HTTP_CANCELLED = Definition(9102, "HTTP_CANCELLED", "net.http", INFO,
                            (), "HTTP exchange cancelled")

DEFINITIONS = (MODE_REQUESTED, MODE_ACTIVE, SHUTDOWN_REQUESTED, CONTROL_PHASE,
               TCP_OPERATION_FAILED, TCP_CLOSE_FAILED, HTTP_EXCHANGE_FAILED,
               HTTP_CANCELLED)
CATALOG = {event.number: event for event in DEFINITIONS}
