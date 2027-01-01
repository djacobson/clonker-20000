# The Clonker 20000
# clonker/system/diagnostic_catalog.py
# Clonker Designed by David Jacobson

"""Permanent event dictionary. Append definitions, never recycle numbers.

Owners supply safe positional fields in declaration order. Include units in
field names for measurements. Keep retired entries readable for old histories.
"""

from logging import DEBUG, ERROR, INFO, WARNING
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
TCP_OPERATION_FAILED = Definition(
    9001, "TCP_OPERATION_FAILED", "net.tcp", ERROR,
    ("invocation", "step", "generation", "phase", "exception", "errno", "deadline_s", "delivery"),
    "TCP setup, service or deadline failure invocation=%s step=%s generation=%s phase=%s exception=%s errno=%s deadline_s=%s delivery=%s")
TCP_CLOSE_FAILED = Definition(
    9002, "TCP_CLOSE_FAILED", "net.tcp", ERROR,
    ("generation", "exception", "errno"),
    "TCP close attempt failed generation=%s exception=%s errno=%s")
HTTP_EXCHANGE_FAILED = Definition(
    9101, "HTTP_EXCHANGE_FAILED", "net.http", ERROR,
    ("invocation", "step", "owner", "operation", "phase", "exception", "errno", "delivery"),
    "HTTP exchange failed invocation=%s step=%s owner=%s operation=%s phase=%s exception=%s errno=%s delivery=%s")
HTTP_CANCELLED = Definition(
    9102, "HTTP_CANCELLED", "net.http", INFO,
    ("invocation", "step", "owner", "operation", "phase", "exception", "errno", "delivery"),
    "HTTP exchange cancelled invocation=%s step=%s owner=%s operation=%s phase=%s exception=%s errno=%s delivery=%s")

# Invocation and execution. Steps and interrupted positions are zero based.
ACTION_REQUEST = Definition(
    20101, "ACTION_REQUEST", "actions", DEBUG,
    ("invocation", "source", "graph", "revision", "room", "action", "kind", "parent"),
    "Request i=%s source=%s graph=%s revision=%s room=%s action=%s kind=%s parent=%s")
ADMISSION = Definition(
    20102, "ADMISSION", "actions", DEBUG,
    ("invocation", "decision", "depth", "total"),
    "Admission i=%s decision=%s depth=%s steps=%s")
DISPATCH = Definition(
    20103, "DISPATCH", "actions", DEBUG,
    ("invocation", "step", "admitted_s", "due_s", "depth", "device", "adapter", "direction"),
    "Dispatch i=%s step=%s admitted_s=%s due_s=%s depth=%s device=%s adapter=%s direction=%s")
OPERATION = Definition(
    20104, "OPERATION", "actions", DEBUG,
    ("invocation", "step", "room", "device", "outcome", "cause", "wait_ms"),
    "Result i=%s step=%s room=%s device=%s outcome=%s cause=%s scheduled_ms=%s")
INTERRUPTED = Definition(
    20105, "INTERRUPTED", "actions", WARNING,
    ("invocation", "step", "room", "device", "outcome", "cause", "phase"),
    "Interrupted i=%s step=%s room=%s device=%s outcome=%s cause=%s phase=%s")
CLEANUP_FAILED = Definition(
    20106, "CLEANUP_FAILED", "actions", ERROR,
    ("invocation", "step", "cause"),
    "Cleanup failed i=%s step=%s cause=%s")
CONTINUE = Definition(
    20107, "CONTINUE", "actions", DEBUG,
    ("invocation", "step", "due_s"),
    "Requeued i=%s step=%s due_s=%s")
TERMINAL = Definition(
    20108, "TERMINAL", "actions", DEBUG,
    ("invocation", "reason", "accepted", "interrupted", "outcome", "unattempted", "cleanup_failed", "depth"),
    "End i=%s reason=%s accepted=%s interrupted=%s outcome=%s unattempted=%s cleanup_failed=%s depth=%s")
STOP = Definition(
    20109, "STOP", "actions", DEBUG,
    ("invocation", "reason", "phase"),
    "Stop i=%s reason=%s phase=%s")
ACQUISITION = Definition(
    20123, "ACQUISITION", "controls", INFO,
    ("scope", "phase", "evidence"),
    "GPIO scope=%s phase=%s evidence=%s")
LOCAL_CORRECTION = Definition(
    20124, "LOCAL_CORRECTION", "actions", INFO,
    ("room", "action", "outcome", "previous", "direction"),
    "Local prediction room=%s action=%s outcome=%s previous=%s next=%s")
CONTROL_INPUT = Definition(
    20110, "CONTROL_INPUT", "controls", DEBUG,
    ("phase", "room", "action", "invocation"),
    "Control phase=%s room=%s action=%s i=%s")
ROUTE = Definition(
    20111, "ROUTE", "device_router", DEBUG,
    ("invocation", "step"),
    "Router entry i=%s step=%s")
LG_RECEIPT = Definition(
    20112, "LG_RECEIPT", "device_router", DEBUG,
    ("invocation", "step", "owner", "stage", "generation", "request", "delivery", "cause"),
    "LG i=%s step=%s owner=%s stage=%s generation=%s request=%s delivery=%s cause=%s")
LG_FAULT = Definition(
    20113, "LG_FAULT", "device_router", WARNING,
    ("invocation", "step", "owner", "stage", "generation", "request", "delivery", "cause"),
    "LG i=%s step=%s owner=%s stage=%s generation=%s request=%s delivery=%s cause=%s")
LG_CLEANUP = Definition(
    20114, "LG_CLEANUP", "device_router", DEBUG,
    ("invocation", "owner", "role", "state"),
    "LG cleanup snapshot i=%s owner=%s role=%s state=%s")
LG_RETIRE_FAILED = Definition(
    20115, "LG_RETIRE_FAILED", "device_router", ERROR,
    ("owner", "unresolved"),
    "LG retirement failed owner=%s unresolved=%s")
PAIR_UNRESOLVED = Definition(
    20116, "PAIR_UNRESOLVED", "admin_web", ERROR,
    ("unresolved",),
    "LG pairing cleanup unresolved roles=%s")
FILE_REJECTED = Definition(
    20117, "FILE_REJECTED", "storage", WARNING,
    ("slot", "cause"),
    "Rejected %s (%s)")
TEMP_CLEANUP = Definition(
    20118, "TEMP_CLEANUP", "storage", WARNING,
    ("cause",),
    "Temporary cleanup failed (%s)")
REMOTE_REJECTED = Definition(
    20119, "REMOTE_REJECTED", "admin_web", DEBUG,
    ("invocation", "graph", "revision", "reason"),
    "Test Remote i=%s graph=%s revision=%s rejected=%s")
CONTROL_CLOSED = Definition(
    20120, "CONTROL_CLOSED", "main", DEBUG,
    ("invocation", "graph"),
    "Control i=%s graph=%s admission closed")
RECOVERED_WRITE = Definition(
    20121, "RECOVERED_WRITE", "device_router", WARNING,
    ("invocation", "step", "cause"),
    "Complete write despite service interruption i=%s step=%s cause=%s")

TERMINAL_OBSERVER_FAILED = Definition(
    20122, "TERMINAL_OBSERVER_FAILED", "actions", ERROR,
    ("invocation", "cause"),
    "Terminal feedback failed i=%s cause=%s")

# Application lifecycle, persistence and shutdown.
BOOT_UNAVAILABLE = Definition(
    20005, "BOOT_UNAVAILABLE", "main", WARNING,
    ("cause",),
    "Linux boot_id unavailable (%s)")
EDITOR_LIMIT = Definition(
    20006, "EDITOR_LIMIT", "main", ERROR,
    (),
    "Cannot represent configuration within editor limits")
IDENTITY = Definition(
    20007, "IDENTITY", "main", INFO,
    ("phase", "boot", "run", "revision", "graph"),
    "Application %s boot_id=%s run_id=%s active_revision=%s activation_sequence=%s")
PREPARE_FAILED = Definition(
    20008, "PREPARE_FAILED", "main", ERROR,
    ("cause",),
    "Replacement preparation failed (%s)")
SAVE_FAILED = Definition(
    20009, "SAVE_FAILED", "main", ERROR,
    ("phase", "cause"),
    "Save %s failed (%s)")
SAVE_STATUS = Definition(
    20010, "SAVE_STATUS", "main", WARNING,
    ("outcome", "phase", "revision"),
    "Save %s phase=%s persisted=%s")
INSPECT = Definition(
    20011, "INSPECT", "main", ERROR,
    (),
    "Inspect storage and equipment before restart")
ADMIN_OVERDUE = Definition(
    20012, "ADMIN_OVERDUE", "main", ERROR,
    (),
    "Administrative cleanup overdue, closure uncertain")
ADMIN_START_FAILED = Definition(
    20013, "ADMIN_START_FAILED", "main", ERROR,
    ("cause",),
    "Administrative startup failed (%s)")
RETIRE_OVERDUE = Definition(
    20014, "RETIRE_OVERDUE", "main", ERROR,
    (),
    "Retirement overdue, continuing protected cleanup")
IDLE_FAILED = Definition(
    20015, "IDLE_FAILED", "main", ERROR,
    ("cause",),
    "Idle cleanup failed (%s)")
APPLICATION_FAILED = Definition(
    20016, "APPLICATION_FAILED", "main", ERROR,
    ("phase", "cause"),
    "%s (%s)")
ADMIN_CLEANUP_FAILED = Definition(
    20017, "ADMIN_CLEANUP_FAILED", "main", ERROR,
    ("cause",),
    "Administrative cleanup failed (%s)")
SETTLEMENT_FAILED = Definition(
    20018, "SETTLEMENT_FAILED", "main", ERROR,
    ("cause",),
    "Save settlement failed (%s)")
SAVE_OVERDUE = Definition(
    20019, "SAVE_OVERDUE", "main", ERROR,
    (),
    "Save still owns graph cleanup. Inspect equipment before restart")
RETIRE_FAILED = Definition(
    20020, "RETIRE_FAILED", "main", ERROR,
    ("cause",),
    "Retirement failed (%s). Inspect equipment before restart")
ADMIN_UNVERIFIED = Definition(
    20021, "ADMIN_UNVERIFIED", "main", ERROR,
    ("cause",),
    "Administrative closure unverified (%s)")
LATE_WRITE = Definition(
    20022, "LATE_WRITE", "main", ERROR,
    ("outcome", "phase", "revision"),
    "Late writer outcome=%s phase=%s proposed=%s")
WRITER_UNRESOLVED = Definition(
    20023, "WRITER_UNRESOLVED", "main", ERROR,
    ("cause",),
    "Writer unresolved (%s)")
LOOP_FAILED = Definition(
    20024, "LOOP_FAILED", "main", ERROR,
    ("cause",),
    "Unhandled loop failure (%s)")
CONSOLE_UNAVAILABLE = Definition(
    20025, "CONSOLE_UNAVAILABLE", "main", WARNING,
    ("cause",),
    "Diagnostic console unavailable (%s)")

TCP_CONNECTED = Definition(
    9003, "TCP_CONNECTED", "net.tcp", DEBUG,
    ("invocation", "step", "owner", "generation", "elapsed_s"),
    "TCP connected invocation=%s step=%s owner=%s generation=%s elapsed_s=%s")
TCP_WRITE = Definition(
    9004, "TCP_WRITE", "net.tcp", DEBUG,
    ("invocation", "step", "generation", "reused", "accepted", "requested", "outcome", "elapsed_s"),
    "TCP write invocation=%s step=%s generation=%s reused=%s accepted=%s requested=%s outcome=%s elapsed_s=%s")
TCP_RETIRED = Definition(
    9005, "TCP_RETIRED", "net.tcp", DEBUG,
    ("generation", "received"),
    "TCP retired generation=%s received=%s")
HTTP_RESULT = Definition(
    9103, "HTTP_RESULT", "net.http", DEBUG,
    ("invocation", "step", "owner", "operation", "generation", "outcome", "status", "elapsed_s"),
    "HTTP result invocation=%s step=%s owner=%s operation=%s generation=%s outcome=%s status=%s elapsed_s=%s")
HTTP_RETIREMENT = Definition(
    9104, "HTTP_RETIREMENT", "net.http", DEBUG,
    ("owner", "operation", "generation", "reason", "cleanup", "error", "overdue", "elapsed_s"),
    "HTTP retirement owner=%s operation=%s generation=%s reason=%s cleanup=%s error=%s overdue=%s elapsed_s=%s")
HTTP_START = Definition(
    9105, "HTTP_START", "net.http", DEBUG,
    ("invocation", "step", "owner", "operation", "generation", "reused", "deadline_s"),
    "HTTP exchange invocation=%s step=%s owner=%s operation=%s generation=%s reused=%s deadline_s=%s")
WS_FAILED = Definition(
    9201, "WS_FAILED", "net.websocket", DEBUG,
    ("invocation", "step", "channel", "stage", "kind", "exception", "code", "deadline_s"),
    "WebSocket failure invocation=%s step=%s channel=%s stage=%s kind=%s exception=%s code=%s deadline_s=%s")
WS_OPEN = Definition(
    9202, "WS_OPEN", "net.websocket", DEBUG,
    ("invocation", "step", "channel", "elapsed_s"),
    "WebSocket open invocation=%s step=%s channel=%s elapsed_s=%s")
WS_CLOSE = Definition(
    9203, "WS_CLOSE", "net.websocket", DEBUG,
    ("channel", "state", "code"),
    "WebSocket close channel=%s state=%s code=%s")
WS_WARNING = Definition(
    9204, "WS_WARNING", "net.websocket", WARNING,
    ("state", "channel"),
    "WebSocket close %s channel=%s")
LG_CHANNEL = Definition(
    9301, "LG_CHANNEL", "devices.lg_webos", DEBUG,
    ("role", "generation", "channel"),
    "LG channel role=%s generation=%s channel=%s")
LG_COMMAND = Definition(
    9302, "LG_COMMAND", "devices.lg_webos", DEBUG,
    ("invocation", "step", "generation", "reused", "pointer_reused", "delivery", "elapsed_s"),
    "LG command invocation=%s step=%s generation=%s reused=%s pointer_reused=%s delivery=%s elapsed_s=%s")
LG_PRIMARY = Definition(
    9303, "LG_PRIMARY", "devices.lg_webos", DEBUG,
    ("invocation", "step", "generation", "stage", "delivery", "exception", "code", "deadline_s"),
    "LG failure invocation=%s step=%s generation=%s stage=%s delivery=%s exception=%s code=%s deadline_s=%s")
ROKU_RELEASE = Definition(
    9304, "ROKU_RELEASE", "devices.roku", DEBUG,
    ("owner", "attempt", "late_s", "outcome"),
    "Roku release owner=%s attempt=%s late_s=%s outcome=%s")
DENON_FAILED = Definition(
    9305, "DENON_FAILED", "devices.denon_async", DEBUG,
    ("invocation", "step", "generation", "exception", "delivery", "deadline_s"),
    "Denon interrupted invocation=%s step=%s generation=%s exception=%s delivery=%s deadline_s=%s")

OLED_FAILED = Definition(
    20026, "OLED_FAILED", "display", WARNING,
    ("exception",), "OLED disabled (%s)")

DEFINITIONS = (
    TCP_CONNECTED,
    TCP_WRITE,
    TCP_RETIRED,
    HTTP_RESULT,
    HTTP_RETIREMENT,
    HTTP_START,
    WS_FAILED,
    WS_OPEN,
    WS_CLOSE,
    WS_WARNING,
    LG_CHANNEL,
    LG_COMMAND,
    LG_PRIMARY,
    ROKU_RELEASE,
    DENON_FAILED,
    MODE_REQUESTED,
    MODE_ACTIVE,
    SHUTDOWN_REQUESTED,
    CONTROL_PHASE,
    TCP_OPERATION_FAILED,
    TCP_CLOSE_FAILED,
    HTTP_EXCHANGE_FAILED,
    HTTP_CANCELLED,
    ACTION_REQUEST,
    ADMISSION,
    DISPATCH,
    OPERATION,
    INTERRUPTED,
    CLEANUP_FAILED,
    CONTINUE,
    TERMINAL,
    STOP,
    CONTROL_INPUT,
    ACQUISITION,
    LOCAL_CORRECTION,
    ROUTE,
    LG_RECEIPT,
    LG_FAULT,
    LG_CLEANUP,
    LG_RETIRE_FAILED,
    PAIR_UNRESOLVED,
    FILE_REJECTED,
    TEMP_CLEANUP,
    REMOTE_REJECTED,
    CONTROL_CLOSED,
    RECOVERED_WRITE,
    TERMINAL_OBSERVER_FAILED,
    BOOT_UNAVAILABLE,
    EDITOR_LIMIT,
    IDENTITY,
    PREPARE_FAILED,
    SAVE_FAILED,
    SAVE_STATUS,
    INSPECT,
    ADMIN_OVERDUE,
    ADMIN_START_FAILED,
    RETIRE_OVERDUE,
    IDLE_FAILED,
    APPLICATION_FAILED,
    ADMIN_CLEANUP_FAILED,
    SETTLEMENT_FAILED,
    SAVE_OVERDUE,
    RETIRE_FAILED,
    ADMIN_UNVERIFIED,
    LATE_WRITE,
    WRITER_UNRESOLVED,
    LOOP_FAILED,
    CONSOLE_UNAVAILABLE,
    OLED_FAILED,
)
CATALOG = {event.number: event for event in DEFINITIONS}
