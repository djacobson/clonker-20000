# 037 — Synthetic controls

Compared main 219594c with [Clonker 10000 c908b67](https://github.com/djacobson/clonker-10000/tree/c908b67/firmware).
Reuse [035's inventory](035_ACTION_DISPATCHER.md#controls-display-and-equipment)
and [036's routing evidence](036_DEVICE_ROUTER.md). This checkout carries
033 and 034 as [configuration](../probes/qualify_033.py) and
[queue](../probes/qualify_034.py) probes and architecture records, without
separate numbered investigation files.

## Transfer

Historical paths start at firmware/clonker. main.py polls physical controls,
actions, CONFIG web service and OLED in the same application. Preserve the
following boundaries on Linux.

1. controls/pins.py and switches.py, buttons.py, encoders.py and selectors.py
   acquire raw signals. Leave pin choices, polling, scan costs and memory
   workarounds with the platform.
2. Normalize stable edges and signed detents before application input.
   Invalid quadrature transitions discard partial movement. Ambiguous selector
   readings retain the last stable position. A future physical source must
   gate dispatch until assigned and show UNASSIGNED for an absent slot.
   Do not map missing positions to the Dispatcher's startup room. Keep wake
   consumption and debounce comparisons for hardware integration.
3. controls/physical.py resets selection on change, wraps in either direction
   and executes only on push. [Controls](../../docs/ARCHITECTURE.md#normalized-controls)
   delegates selection and admission to Dispatcher. Repeated volume events
   keep individual admission times. Empty and incomplete recipes stop locally
   before strict submission. Fidget Mode retains local feedback at capacity.
4. Dispatcher retains captured work, Fundamental ID precedence, ordering,
   waits and accepted toggle history. Router and adapters retain ownership
   through cleanup. No execution or network changes.
5. display/oled.py and ../tests/system/test_oled_rendering.py inform later
   rendering. Volume precedes admission and repeats refresh activity.
   Navigation, POW! and recipe acknowledgment follow admission. Mute text
   follows acceptance and can arrive late. Preserve original room and ticket.
   Defer inversion, replacement, unchanged redraw suppression, 15 s sleep
   and DE-002. No equipment confirmation inferred.

## Pending integrations

Follow [029](029_ROKU_TRANSFER.md) and ../tests/system/test_dumb_queue.py DQ8/11.
Only single activations exist today. Future arrows and skips need one
press-first tap, release processing before 250 ms promotion, no second tap
on release, and captured target across room changes. Qualify promotion
retry, re-press gating, release under saturation and cancellation, native
volume demand extensions, fixed 100 ms braking and release before reversal.
Service caps and bounded defensive retries even when idle. Keep 029 owner
questions open for Roku. No decision blocks normalized input.

main.py starts the listener only in CONFIG and stops it on RUN. Physical
polling continues. www/remote.html loads saved v5 rooms
from GET `/api/config` without renumbering,
disables controls while busy, offers 14 Fundamentals and a separate Custom
chooser and execution button. net/web.py handles POST
`/api/action?room=room-1&action=volume-up` via _action_request and
actions.dispatch. The browser displays the returned message or error.
Preserve independent browser selection with Dispatcher.submit(action_id,
room_id=...), without physical edges. Preserve admission feedback including
configured status. Account for Linux no-ops when translating historical
queued responses, never claim delivery or invent queue entries. Port with
the editor. No mode or endpoint changes here.

## Qualification

Cloud Python 3.12.14. [037](../probes/qualify_037.py) shares the 036
loopback fixture, preserving its tests. Synthetic calls and recorders flank
real preparation, Dispatcher, Dumb Queue, Router, HTTP, Denon TCP and UDP
magic packets. Peers withhold replies, reject or drop requests. One test
gates connection creation and HTTP retirement. Global cancellation is
explicit. Repeated synchronous selection checks establish progress while
blocked, without a physical latency or display benchmark. No live equipment,
GPIO, web, OLED, native gestures or deployment.

```sh
python -B -m unittest -v engineering.probes.qualify_037
PYTHONPATH=.:engineering/probes python -B -W error::ResourceWarning -m unittest -v qualify_010 qualify_011 qualify_014 qualify_015 qualify_022 qualify_023 qualify_025 qualify_028 qualify_030 qualify_031 qualify_033 qualify_034 qualify_035 qualify_036 qualify_037
```

Development runs caught a fixture extraction syntax error, sandbox denial
of all ten loopback binds (0.039 s), then five assertions in ten tests
(0.152 s) assuming two recipes. Corrected the fixture, used loopback access,
derived wrapping from the prepared list and added non-first execution.

- Focused **11/11 passed in 1.040 s**.
- First combined **201/202 passed in 97.781 s**. All 037 tests passed.
  qualify_023.Poll.test_decline_restore expected “declined” but got
  “no numeric MV candidate before deadline” (qualify_015.py line 194).
  This standalone Denon probe uses a 120 ms observation window and never
  invokes Controls. Cause undetermined. No deadline or assertion changed.
- Isolated repetition **20/20 passed in 7.497 s** using Bash below.

```sh
PYTHONPATH=.:engineering/probes python -B -W error::ResourceWarning -m unittest -v $(printf 'qualify_023.Poll.test_decline_restore %.0s' {1..20})
```

Combined rerun **202/202 passed in 97.531 s**. One asyncio slow-task
diagnostic in qualify_030.test_extensions (Session._exchange, 102 ms).
No Python warnings or ResourceWarnings observed in qualification.
