# Architecture

Clonker 20000 is an input-driven Linux remote control. This is the [approved design](../engineering/decisions/APPLICATION_ARCHITECTURE.md). Linux startup configuration, the Dumb Queue, Action Dispatcher, Device Router, transports, and the Denon, Roku and LG adapters are implemented. Normalized controls are available for synthetic input. The production entry point owns startup, durable configuration replacement and retirement. The application and standalone monitor share [physical acquisition](#physical-input-boundary).

## From input to equipment

Simulated controls use the command path intended for physical controls and the CONFIG Test Remote. Controls express intent without knowing equipment protocols.

| Responsibility | Question it answers |
|---|---|
| Controls | Which normalized press is still eligible to promote? |
| Dumb Queue | Which accepted items are pending or in flight? |
| Dispatcher | When may this action or next Custom Action step run? |
| Device router | Where does the active room configuration direct it? |
| Device adapter | How does this equipment perform the operation? |
| Transport | How are messages exchanged over the network? |

The Dumb Queue bounds all outstanding work. Independent commands can run during a Custom Action wait. Operations and adapters enforce the ordering they need, including [optional Denon pacing and Roku braking](PROTOCOLS.md). Adapters manage device sessions, including LG pairing, and service replies and releases even when the queue is empty.

For example, arrows and skips act on press. If a press becomes a hold and the user switches rooms, the release still belongs to the original device. Use [progressive recovery](../engineering/decisions/APPLICATION_ARCHITECTURE.md#progressive-recovery), including bounded defensive releases even after cancellation. An unreachable device may miss the release. Commands with uncertain transmission outcomes are never replayed automatically.

Equipment owns its state. The remote keeps operational information such as holds and predicted toggle directions. Queue admission, command acceptance and verified equipment changes are different observations.

## Normalized controls

Use `clonker.controls.Controls(dispatcher, feedback)` on the application loop.
The physical source handles wiring, debounce and stable selector
positions. An unassigned position inhibits new equipment commands while
releases still reach their original targets. An invalid ID raises and
leaves the prior selection intact. OLED idle never consumes a command.
In physical mode the switch controls CONFIG/RUN. The
[D42 selector event](../engineering/decisions/APPLICATION_ARCHITECTURE.md#black-box-decisions)
remains informational in the monitor and development sessions. With the
physical appliance configuration at /opt/clonker/data/config.json the final
verified room update triggers [one poweroff request](APPLIANCE.md#handshake-shutdown).
The task allows OLED rendering before it calls logind with fixed arguments
and no authentication prompt. Systemd sends SIGTERM. Ordinary shutdown
cancels the task and joins it before retiring the display. Killing the
local client cannot recall a request that logind already received. No
request state persists across processes. On failure the journal includes
the busctl exit status or local error and at most 256 bytes of single-line
stderr. The OLED retains concise status only. See the
[poweroff permissions](APPLIANCE.md#separate-administrator-preparation).
Diagnostic capture and downloads stay independent.

- `select(room_id)` selects a configured room. `scroll(delta)` moves by signed
  detents and returns the selected Custom Action or None. `run_selected()`
  activates it. Empty or incomplete selections produce local no-op feedback.
- `volume(+1)` and `volume(-1)` each represent one detent. Repeat for continued
  movement. `activate(action_id)` takes one Fundamental ID, including
  `mute-toggle` and `power-toggle`. This complete activation never promotes.
- The optional synchronous observer receives `(phase, room, subject, ticket)`.
  For `room` and `selection` the subject is the current recipe or None.
  Otherwise it is the action ID (None for an empty press). Volume emits
  `movement` first. Activation returns a ticket for `admitted`, None for
  `noop`, or raises OverflowError after `full`. Only admission carries a ticket.
  Keep observers short and avoid reentry.
- Correlate with Dispatcher feedback by ticket and original room for each
  executed step. Use accepted direction for mute feedback. Pending work
  discarded before execution may have no result. Use join for drain.
- The CONFIG Test Remote uses explicit-room Dispatcher submission
  for single IDs without moving the physical selector or generating gestures.

### Normalized button gestures

Feed stable edges to one Controls instance per Dispatcher. For example,
`controls.press("nav-up")` immediately attempts ordinary admission.
`controls.release("nav-up")` ends demand even after a room change. Pair
every press with release, including rejected and blocked presses. Duplicate
edges and unmatched releases do nothing. Unconfigured actions stay local.

For arrows and skips the router recognizes native support from the prepared
command. A supported press retains the immutable room, action, original
owner and tap ticket. The room and action identify the exact command and
its prepared native key. Other mappings keep ordinary activation behavior.
After tap acceptance and successful cleanup, Controls schedules one callback
for 250 ms from press (immediately eligible if overdue). It yields a turn
for observed releases, rechecks elapsed time and submits a separate down
ticket through the same bounded queue. Capacity failure waits for retirement.
A failed, uncertain or cancelled tap cannot promote.

Promotion feedback uses the captured room and reports `deferred` or
`admitted`. Dispatcher feedback identifies the down by `operation.promotion`.
Local `released` means the edge was handled. A still-owned down ticket
blocks a fresh press of that button across rooms (`blocked`). Release
withdraws unsent promotion or marks the matching owner record due directly.
Only the adapter sends up, under its existing serialization and retirement
rules. A competing button can tap. A second down while the first record
remains active fails busy, even for two mappings to one key.

Stop input before shutdown. Global Dispatcher cancellation invalidates
timers and deferred promotions synchronously, retaining edge latches
until release. Selective cancellation matches outstanding work only.
Await Dispatcher close, then Router close to finish release maintenance.

## Dumb Queue

[`DumbQueue(capacity=128)`](../clonker/dumb_queue.py) runs synchronously
on one event loop. The provisional limit covers pending items (including
delayed continuations) plus in-flight items. No tasks start here.

- `admit(payload)` returns a distinct WorkItem holding the original reference
  and monotonic admission time. A full queue raises `OverflowError` without eviction.
- `take()` moves the head into flight. `take(eligible)` selects the first
  matching item without reordering the rest. Both return None if unavailable.
  The dispatcher supplies a synchronous predicate over items, leaving the
  queue unchanged during selection.
- `requeue(item)` moves the same item to the tail even at capacity.
  `retire(item)` releases its place. Both raise `KeyError` for an item
  outside this queue's in-flight set.
- `clear_pending()` returns the number discarded. Keep active work in
  flight until cleanup makes retirement safe. Only requeue work that can
  safely be discarded by a pending clear.
- `outstanding` counts both groups. `status()` also reports pending depth,
  capacity, lifetime peak outstanding and the oldest original admission's
  age in seconds (None when empty). Only inspection scans for age.

### The Dumb Queue comes of age

**From cooperative execution to asynchronous concurrency.** The Clonker
10000 put a deliberately simple queue between physical input and equipment
commands. A button could express intent without knowing how long a receiver
would take. CircuitPython's cooperative implementation limited how far
independent network operations could progress together. On Linux, Python's
asyncio loop can keep several operations moving while each waits for I/O.
The same queue that buffered commands now keeps track of concurrent work.

**Pending versus outstanding.** Imagine looking at the queue during
[Chapter 9 live qualification](../engineering/investigations/040_INTEGRATED.md#mixed-equipment).
Three outstanding commands might sound like a backlog. In fact the
dispatcher was driving two receivers and a Roku independently. Meanwhile
the other Roku adapter released a hold in the room the user had just left.
Four equipment exchanges across two rooms overlapped within about 49 ms.
The fourth needed no queue entry at all.

**The value of keeping the Dumb Queue dumb.** Admission, pending and active
counts, retirement, cancellation bookkeeping, capacity and timing metadata
are useful regardless of the equipment. None requires the queue to
interpret a gesture, understand a Custom Action or choose transport policy.

- The Dumb Queue accounts for the work.
- The dispatcher determines when.
- The device router determines where.
- The device adapter determines how.

**Capacity is a safeguard.** The 128 places leave room for bursts,
concurrent operations and delayed work. Ordinary trials rarely exceeded
one or two outstanding entries and the highest observed peak was four.
During sustained mixed operation, 120 exchanges completed without reported
failures at a peak of two entries and 1.68% average process CPU. Low
occupancy is a good result. The queue earns its keep even when little
waits in it.

**Fulfillment of a design intention.** The Clonker 10000 already had the
separation it needed. A more capable execution environment lets the
Clonker 20000 realize more of that original design with the same simple
idea.

*Same Monster. Bigger Brain.*

## Action Dispatcher

Construct [Dispatcher(config, executor, capacity=128, feedback=None, terminal=None)](../clonker/actions.py)
on the running asyncio loop. One instance serves one prepared snapshot.
Execution has simulation and loopback coverage.

- `select(room_id)` returns the room. Changing rooms resets the local recipe
  index. `scroll(delta)` wraps and returns the selection or None, including
  under saturation. Read with `scroll()` and submit the selected ID on eligible release.
  The first configured room is the initial selection until controls select one.
- `submit(action_id, room_id=None, delay=0)` captures the prepared action and
  room immediately. Explicit room requests leave local selection alone.
  Delay is in seconds. A ticket identifies admitted work. Unknown IDs,
  invalid delays and incomplete recipes raise ValueError. OverflowError
  rejects without eviction. Fully unconfigured Fundamentals return None
  before admission even at capacity. A partially configured toggle with
  outstanding work may need a place until its branch is known. A blank
  branch retires as a noop without execution or prediction change.
- Show selection and admission feedback locally. An optional synchronous
  `feedback(operation, result)` receives attempted step outcomes before
  cleanup, including the original room and predicted direction for mute
  text on acceptance. Keep it short. Display replacement, expiry and
  acknowledgment belong to the display and controls.
- Optional synchronous `terminal(summary)` observes each admitted ticket once
  on retirement, including pending removal, pairing exclusion, a blank branch
  and cancellation before task entry. Keep this observer short and passive.
  `Terminal` carries the ticket, reason, accepted prefix length, zero-based
  interrupted index if any, last current-step outcome, unattempted count
  and a separate cleanup failure flag. An interrupted step consumes one
  position even with uncertain delivery. Pending work has no current result.
  A cleanup failure can follow a fully accepted action. Future incomplete
  action notices can use this summary independently of recorder retention.
  Rejections and local noops without tickets end at the admission decision.

### Scheduling and execution contract

Admission, completion, cancellation and external `wake()` notifications
coalesce into a loop callback. One timer covers the earliest future
deadline. No periodic scan runs at idle. A pure `policy(operation)` returns
a Policy with an optional hashable ordering group. A pure `ready(operation)`
checks external availability. Signal wake when that changes. Earlier due
operations block conflicts even while busy. Future steps reserve nothing.
The router must group conflicting routes across protocols, including
shared owners. The dispatcher adds ordering for prediction effects.

One task per claimed operation awaits `execute(operation)`. Preserve the
ticket, original command, device, monotonic admission time and zero-based
recipe step (None for Fundamentals). Return Result at acceptance, failure,
cancellation or uncertainty. Translate transmission evidence explicitly.
Denon write completion differs from an HTTP success response and neither
proves equipment state. Never replay uncertain work. A failed step ends
its recipe. Acceptance starts the configured millisecond wait. After safe
cleanup the same item rejoins the tail even at zero wait. The final step
retires immediately after cleanup.

Power and mute start ON independently per room and device slot. Each v5
toggle has one target, so both prepared branches share the same Device.
Resolve in execution order and alternate on accepted Fundamental toggles
only. Identical native Roku key branches stay native. Explicit mute or
power commands in recipes do not alternate the prediction.

The executor marks volume commands with `Policy(volume_adjustment=True)`,
including recognized recipe steps. This orders them with mute for that
room and target. Acceptance alone resets the next mute direction to ON.
Roku policy recognizes exact POST volume keypresses by method and path,
including literal recipe steps and remapped directions. An accepted local
extension counts. A volume label alone gives arbitrary HTTP no such effect.
No mute query, extra command or report is required. Failed, cancelled
and uncertain sends leave history unchanged. Room changes,
late equipment errors and manual cancellation preserve accepted effects.
Retain the instance for unchanged saves. A fresh instance resets history
on restart or future changed activation.

### Cancellation and retirement

Use `cancel(lambda op: op.ticket is ticket)` for one operation or recipe.
Match current steps by device or ownership group for wider failures.
Use `cancel()` for an established outage. Pending matches disappear,
active matches receive one cancellation request and cannot continue
their recipes. New submissions remain possible. `await join()` waits for
queue idle. `await close()` stops network admission, cancels and drains.

Global `cancel()` also calls the executor's optional synchronous
`cancel_holds()` even when the queue is empty. The router requests
immediate release of every managed hold on its original owner. Existing
workers, retry deadlines and retirement fences still apply. A late down
acknowledgement cannot postpone that release. Selective cancellation and
ordinary command errors leave unrelated holds alone. Queue idle does not
confirm release. Await router close after dispatcher close for shutdown.

The executor must classify interrupted sends and keep original-target
release obligations. Awaited `cleanup(operation, result)` must finish or
securely transfer those obligations and fence unresolved owners before
returning or raising. Dispatcher cancellation never interrupts that phase.
Capacity and ordering remain charged until task completion. Retiring an
item releases queue capacity. The executor must keep `ready(operation)`
false for conflicts while ownership or a release remains unresolved,
allow independent work and call `wake()` when availability changes. Primary
failure and secondary cleanup error are retained separately. Outage detection and automated stuck-owner escalation
remain integration work. See the [historical transfer](../engineering/investigations/035_ACTION_DISPATCHER.md).

## Device Router

Use one [DeviceRouter](../clonker/device_router.py) with the same immutable
snapshot as its dispatcher. Wire them on one running loop before accepting
input. Stop producers first. Cancel and drain before retiring owners.

```python
from clonker.actions import Dispatcher
from clonker.device_router import DeviceRouter

async def run(config, controls):
    router = DeviceRouter(config, lg_control=True)
    dispatcher = Dispatcher(config, router)
    router.wake = dispatcher.wake
    try:
        await controls(dispatcher)
    finally:
        try:
            await dispatcher.close()
        finally:
            await router.close()
```

As in main, this example enables equipment control. Standalone callers
that omit `lg_control` leave LG WebSocket routing disabled. The router
prepares a route per configured command identity, including
both toggle alternatives and each recipe step. The dispatcher picks the
branch. The captured Device determines destination across room changes.
[Device types](../clonker/devices/device_types.py) supply editor order,
suggested ports and configuration capabilities independently of runtime
support. See [protocol selection](PROTOCOLS.md#linux-routing).

- Policy groups HTTP by numeric endpoint. Denon groups by receiver IP
  across TCP and configured HTTP ports, including Generic HTTP aliases
  of those endpoints. Each receiver has a separate single-owner adapter.
  Wake-on-LAN groups by MAC. Slots and room names never identify sockets.
- Readiness fences the whole affected group through HTTP retirement.
  Successful retirement wakes dispatch, including after idle expiry.
  Failed retirement or unresolved selector removal requires external
  recovery. Cancel affected pending work before shutdown if using join.
  A room change never discards an owner.
- Execution reports transmission evidence. Cleanup hands idle input back
  to the receiver and reports unresolved retirement separately. Shutdown
  attempts every close and groups errors. Roku releases survive queue retirement.

### Roku ownership

One [Roku owner](../clonker/devices/roku.py) per configured numeric HTTP
endpoint serializes managed gestures, literal commands and Generic HTTP
aliases on a persistent Session. Rooms share equipment while retaining
separate toggle predictions. Other endpoints can progress during a hold.
Changing rooms leaves the original timers and targets intact.

The dispatcher schedules ordinary commands. An endpoint timer wakes
independent release maintenance even at zero or full queue occupancy.
Readiness and a final check under the endpoint lock give due releases
priority. Cancelling a waiting reversal cannot cancel its release.
The button and volume records have separate retry deadlines. HTTP
retirement fences both and all aliases. Successful retirement rearms
maintenance and wakes dispatch. Closing a connection never releases a key.

Drain dispatch before router close. Close advances outstanding releases
using the same attempt limits and reports unresolved ownership through
the shutdown exception group. Preserve the old owner across any future
configuration replacement until cleanup resolves. After abandonment or
permanent retirement failure, independently establish that equipment has
stopped and retire the old process before starting a fresh controller.
Room changes and reconnects cannot reset unknown state.

### Candidate pattern for asynchronous adapters

The [Denon driver](../clonker/devices/denon_async.py) illustrates a
lifecycle that other adapters can use. Give each equipment resource one
owner. Run commands asynchronously and maintain idle input or releases
even with an empty queue. Join conflicting observers before taking over.
Retain transmission evidence through cancellation, report cleanup errors
separately and fence unresolved ownership until recovery. Wake the
dispatcher when readiness returns. Drain dispatch before closing owners.
The dispatcher alone schedules application work.

Denon bridges a synchronous service API to asyncio. Roku uses the
asynchronous HTTP transport directly. LG uses long-lived WebSocket readers.
Revisit shared implementation only after both integrations
provide evidence. No module split or common base class is required.

## Application and feedback

One asyncio loop coordinates synchronous decisions and asynchronous work. Bound dispatcher admission before task creation and isolate slow synchronous operations selectively. Main assembles subsystems and coordinates operation and shutdown. Each subsystem manages its own resources and instrumentation. In physical operation Main owns acquisition and
[display feedback](#independent-oled) across graph changes. Simulation
opens neither hardware interface.

The process [Flight Recorder](../clonker/system/diagnostics.py) retains the
latest 4,096 [catalog events](../clonker/system/diagnostic_catalog.py) in RAM.
Mode changes and graph replacement leave this history intact. Use
`diagnostics.emit(events.MODE_REQUESTED, mode)` with an approved catalog
definition and safe scalar fields. Inspect `diagnostics.recorder.snapshot()`
in sequence order and call `diagnostics.render(record)` off the control path.
Production file workers forward warnings to the loop. Their timestamps mark
loop receipt. The CLI displays INFO and above asynchronously with monotonic
nanoseconds, event number and symbol. `--log-level DEBUG` includes successful
execution. `--no-event-console` retains catalog events silently. WebSocket
close warnings use this same path. The library wire logger stays disabled.

Each normalized action or CONFIG Test Remote attempt has a process-local
integer invocation. Request events identify source, published activation
sequence, revision, captured room key, validated action ID and resolved type.
Unknown input and rejected HTTP envelopes omit untrusted values. A promoted
down has its own invocation linked to the tap. The opaque ticket keeps its
identity across recipe steps. DeviceRouter receives it on `Operation` and
uses a separate process-local LG owner number across endpoint aliases.
No equipment addresses, command data or display names enter the history.

Depth counts all outstanding work. Dispatch age starts at original admission.
First dispatch age includes any initial delay. Later age includes previous
steps and waits. Lateness uses the current step's due time on Linux's
monotonic clock. A programmed wait starts at acceptance and overlaps cleanup.
Requeue records identify actual continuations. A pending removal can interrupt
a wait. A local pointer send establishes no physical state. Read LG receipts
before translated results, cleanup errors and terminal summaries.

On the loop, `diagnostics.providers.sample()` includes an `application`
sample of current identity, mode, queue statistics, outstanding progress and
control state. The provider follows a weak reference to the run and looks
up the published graph at sample time. It returns None without a graph.
The same lookup serves named `denon`, `roku`, `http` and `lg` samples.
Each returns a tuple of current owners with detached scalar statistics.
An empty tuple means no matching owners. HTTP includes Roku sessions,
joined by numeric owner. LG includes parent and pointer resource state.
The `runtime` sample records the count and maximum positive lateness of
a one-second loop callback. Each tick schedules from actual wake time.
Short stalls between ticks can go unnoticed. This is a coarse health
indicator. No periodic resource scan runs.

#### Diagnostic capture and retention

[Captures](../clonker/system/reports.py) lives across visits and graph
changes for one run. Component owners call `diagnostics.incident` in place
of `emit` for significant failures. This emits once, then notifies the
run. The recorder remains passive. Shutdown disarms new incidents.
Capture immediately takes UTC and monotonic anchors, identity, ring references,
loss counters and six detached, timestamped provider samples on the loop.
Keep provider functions short, synchronous and free of I/O. Extend the export
field list deliberately. Catalog arguments must be safe at their source.
Never supply endpoints, raw errors, commands, keys or device and room names.

The first fault pins an automatic snapshot. Each further notification
within 60 seconds of the last, or during a busy writer, increments its
suppression count. Counts include multiple layers reporting the same
failure. One second later, attach up to the newest 128 subsequent events
across all owners. Check sequence gaps and correlate by invocation, owner,
operation and generation. Long cleanup or recovery may fall outside that
window. For a primary with an invocation, retain one matching TERMINAL
independently of ring turnover. Show it separately if absent from both
sections. Missing evidence at the report cutoff leaves the outcome unknown.
A late terminal can update Latest in RAM until replacement or exit. The
archive remains frozen at its original cutoff. Use a manual capture for later context. It occupies a separate
slot and never writes history to storage.

Workers render versioned UTF-8 text and sample Linux resources on demand.
The Linux timestamp can differ on repeated RAM downloads. Each provider
has a 4,096-value traversal budget and 32 KiB of text plus a truncation
notice. Each report fits 1 MiB, dropping oldest history first. An empty
owner list means none configured. Unavailable or omitted facts are marked.
One CONFIG job and one automatic job may run concurrently. A disconnected
browser cannot enqueue another job behind its stalled worker. Each admitted
job runs in a short-lived daemon thread. This keeps blocked report I/O out
of the default executor that asyncio joins at exit.

The private configuration directory must have one application writer.
Three 0600 reports rotate by modification time inside the 0700
`.clonker-incidents` directory. A fixed private pending file is synced,
renamed over the oldest slot when full and the directory synced.
Ignore interrupted staging on read and reclaim it at the next write.
Allow one attempt per five minutes per run and check the newest file time
across restarts. A clock rollback can delay writing. RAM survives write
errors until replacement or exit. There is no periodic flush or retry queue.

Orderly shutdown cuts short the follow-up window for an already pinned
incident. Its writer proceeds under the usual rate limits while application
cleanup runs. At the end, wait up to 500 ms for that writer within the
remaining shutdown deadline. An ordinary stop creates no incident.
Shortened follow-up can omit late cleanup. A blocked worker, expired
deadline, rate limit or power loss can still cost the latest report.
A sync error after rename leaves durability uncertain.

#### Transport evidence

The router binds invocation and step for the duration of execution.
A weak task reference prevents an inherited context from labeling unrelated
tasks or retaining callers. LG borrows the binding for registration and
pointer setup, then clears it before passive reads. Autonomous Roku keyups
and Denon idle reads have no action binding. Link later HTTP retirement by
owner and operation, TCP by connection generation, and WebSocket by channel.
LG channel events map parent and pointer to the registration generation.

The Failure Fingerprinter is distributed across the owners. TCP copies the
phase, byte certainty and errno before retirement. HTTP saves the first
failed library phase on the operation and resolves delivery at the existing
cancellation boundary. A status alone does not establish a complete response.
WebSocket captures the original class and numeric code before translating
to Failure. LG records delivery before invalidating a failed send. Later
cleanup, release attempts and fresh connections have separate records.
Provider failure tuples use catalog field order. They describe the latest
failure of each kind and may predate current state. Recorder wrap and a
later failure can still remove evidence. Incident pinning, combined reports
and remote retrieval remain planned.

Denon observations count configured native volume submissions including
queue refusals. Reversals compare successive normalized directions on that
receiver across gaps. Admission spacing uses successful queue timestamps.
Execution spacing measures volume calls entering the receiver, including
recipe commands. Both keep count, last timestamp and latest/min/max gap
in seconds. TCP totals cover all commands. A short send leaves bytes to
write, while a partial write ends with a nonempty prefix. Reports count
complete nonempty unsolicited lines. No metric controls pacing.

### Diagnostic identity

On the application loop, `requests.identity` returns an immutable snapshot
for application correlation. Permanent numeric message IDs and
symbolic names identify event types. These four fields identify the
execution context in which an event occurred.

| Field | Meaning |
|---|---|
| `boot_id` | Linux boot UUID read once from `/proc/sys/kernel/random/boot_id`. Missing or invalid yields `unavailable` and a sanitized warning |
| `run_id` | Full UUID4 created with Requests for each application invocation, including failed startups |
| `active_revision` | Published graph's eight-hex v5 FNV-1a content token, or None without a graph. Collisions are possible |
| `activation_sequence` | Run-local count of publications, zero before startup succeeds, one at first publication |

Startup, publication and shutdown diagnostics carry the full snapshot.
Shutdown records the last published graph before removal. A proposed or
durably saved but inactive revision appears separately in save diagnostics.
Returning to earlier content restores its revision and advances the count.
Mode changes, identical submissions and failures leave the count alone.
No identity metadata enters v5, and the application writes no identity file.

## RUN and CONFIG

Run from the project root with a private absolute path of your choice.

```sh
python -m clonker.main --config /absolute/path/to/private.json
```

[Main](../clonker/main.py) defaults to `--input simulated` with `--mode run|config` (default run)
and `--log-level INFO|DEBUG` (default INFO). No implicit file location.
DEBUG adds control and action events without command data. The application waits
for input after startup. Use `--input physical` without `--mode` for GPIO and OLED.
Only the CONFIG switch controls management in that launch. USR1 and USR2
are handled and ignored. SIGINT and SIGTERM still request shutdown.
With [local LAN settings](PLATFORM.md#administrative-access) each CONFIG
visit starts one [aiohttp site](NETWORKING_API.md#configuration-http)
on the existing loop. Without those settings CONFIG reports
`admin=unavailable`. A failed bind returns simulation to RUN absent newer intent. Physical CONFIG follows the switch even if administration fails.
The editor uses the active graph and the application save slot. Test
Remote submits each explicit room and action to that graph's Dispatcher.
The visit check, pending-save check, loaded revision comparison and submission
run in one loop turn. The web gate covers even the initial disk check, while
ordinary controls retain their application gate. Browser choices never move
the physical selector. Recipes, queue capacity, ordering, adapter sessions
and prediction history are shared. A reply describes admission only.
[Remote contract](NETWORKING_API.md#test-remote) covers recovery and errors.
LG pairing uses the same trusted CONFIG visit and origin checks.
One visit owns one expiring session. Begin binds the current editor revision
and unsaved endpoint. Status exposes progress, take transfers the key once,
and cancel or exit discards it. Pairing excludes saves until handoff or
release. The temporary plain-text console distinguishes registration,
usable key receipt and clean retirement. A received key remains provisional
until retirement succeeds. Only bounded, screened LG error descriptions
accompany local classifications. The browser checks device identity before
filling the field.
Only normal Save persists and activates the document. Protect the browser,
network, exports and backups as credentials.

The [LG adapter](../clonker/devices/lg_webos.py) owns registration and
the dedicated SSG trust policy over [direct WebSockets](NETWORKING_API.md#direct-websockets).
Use one adapter per immutable device generation. A registered context
owns a fresh connection until exit. Retire and join before replacement.
A standalone session transfers reads to one SSAP reader and retains
a supervised pointer child. It joins affected operations and blocks
replacement on unresolved cleanup. Independent replies need not complete
before discovery. Child ports are WS 3000 and WSS 3001 on the configured host.
Main enables saved LG routing on each DeviceRouter. One lazy Commands
owner serves aliases with the same canonical IPv4, port and exact valid
key. Omitted port means WS 3000. Explicit 3001 requires verified WSS.
Conflicting ports, conflicting keys or an invalid alias disable SSAP and
pointer commands on that host. Padded IPv4 identifies collisions only.
A missing endpoint leaves network commands unconfigured. Wake-on-LAN
retains its independent MAC and broadcast contract.

Pairing fences the requested host synchronously in the Dispatcher.
New actions reaching it are refused, pending recipes touching it are
removed, and active target tasks are cancelled and joined. An independent
active step can finish but loses a suffix reaching the host. Only after
retiring its owner may the temporary connection start. Keep the fence
through handoff or discard and confirmed cleanup. Unresolved ownership
blocks replacement. After handoff only saved credentials can run until
Save publishes a new graph. Room selection, mode changes and unchanged
Save retain healthy owners. A changed Save retires the entire old graph.

In simulation on the application loop call `requests.request_mode(CONFIG)` or
`requests.request_mode(RUN)`. Linux SIGUSR1 and SIGUSR2 respectively
request those modes. Wait for the actual mode log before dependent signals.
Signals can coalesce or change order. A single coroutine reconciles the
latest request. Ordinary input through `requests.control(Controls.press,
"nav-up")` and corresponding release remains independent of mode.
Neither transition changes selection, predictions, recipes or owner lifetimes.

SIGTERM and SIGINT permanently close both admissions. Existing releases
can still reach captured controls during drain. Administrative cleanup
precedes dispatcher close, which cancels pending work and joins protected
cleanup. Only then can the router close its owners. A missed retirement
deadline or unresolved ownership requires inspection before restart.
The [lifecycle record](../engineering/investigations/046_APPLICATION_LIFECYCLE.md)
covers provisional observation budgets and escalation.

On the [Pi with iPad Safari](../engineering/investigations/050_PI_SAFARI.md#process-and-listener),
the CONFIG listener disappeared in RUN and returned in CONFIG within one
process and publication. Restart after an earlier SSH disconnect preserved
the saved revision and boot ID while changing the run ID and resetting the
activation sequence to 1.

### Startup configuration

Main uses bounded recovery with a single candidate validator. It retains
the normalized document, canonical bytes, revision and immutable runtime
snapshot together. Exhaustion requires offline restoration and relaunch.
For runtime-only callers, [device_config.load(path)](../clonker/device_config.py) returns one immutable
snapshot after [validated recovery](PLATFORM.md#configuration-storage).
The application owns the active reference. For an already parsed document,
`device_config.prepare(data)` validates and prepares an independent snapshot.
Neither interface publishes state or contacts equipment.

```python
room = config.rooms["room-1"]
navigation = room.actions["nav-up"]
power_on = room.actions["power-toggle"].on_command
first_recipe = room.custom_actions[0]  # when present
```

Use room membership to distinguish an unassigned position from a present
room with all commands disabled (Fidget Mode). A room exposes its name,
devices by slot, Fundamental Actions by ID and ordered Custom Actions with
ID, name and steps. Each command refers to its room's device and exposes
read-only v5 command data, including nested SSAP objects and arrays.
Recipe steps also carry the original `wait_after_ms`. Retain the command
for later work such as release. Selection, gesture state, toggle predictions
and sessions live outside the snapshot.

`configured` requires a nonblank command and an endpoint, except that
Wake-on-LAN uses its own destination. A toggle needs either alternative,
and the selected alternative has its own flag. A Custom Action needs every
step. Authentication, adapter support and reachability are separate.
Historical Denon HTTP fields survive intact for the adapter's TCP routing
rules. Configuration performs no transport selection.

### JSON and future editing

Browse Recipes opens the Clonker 10000 site. Download a recipe, import it
in the editor, confirm replacement and review targets before saving.
[Safari qualification](../engineering/investigations/050_PI_SAFARI.md#editor-and-restart)
covered this path through activation for the Roku/Denon starter.

[config_json](../clonker/config_json.py) implements the
[Clonker 10000 v5 schema](https://github.com/djacobson/clonker-10000/blob/c908b67/docs/CONFIGURATION.md).
`from_json` accepts UTF-8 bytes or text. `validate_config` accepts parsed
data. Both return independent normalized dictionaries. `to_json` produces
compact canonical text and `revision` computes the historical FNV-1a editor
token. Only version and rooms belong at the root. Editor revision and
device metadata travel separately. Generic HTTP, Denon, Roku and LG webOS
are valid even before adapter integration. Apple TV and Fire TV remain disabled.

Linux accepts up to 262,144 bytes (256 KiB) for each storage candidate,
UTF-8 JSON input and canonical JSON output. Both published starter recipes
load directly in their original formatting. All v5 structural limits remain
unchanged. Clonker 10000 retains its 16 KiB limit. Check the size of the
actual file before transferring it back. Compact serialization with
`config_json.to_json` may help, but a file still exceeding 16 KiB cannot
be loaded there.

### Runtime replacement

A trusted CONFIG visit calls `await requests.save(visit, revision, raw)`
with the active editor token and bounded UTF-8 document bytes. The caller
separates the revision from the document. Check `requests.admin is visit`
after awaits before admitting administrative actions. One application task
owns a claimed save through disconnect and mode reversal. RUN invalidates
the visit immediately. Cleanup and save settlement precede RUN achievement
or another visit.

Compare normalized canonical bytes with the active document and check the
best validated disk candidate even for unchanged saves. Unchanged leaves
files, sessions, gestures and predictions alone. Keep external edits offline.
For a change, assemble an idle graph, gate admissions, recheck disk and
[write durably](PLATFORM.md#configuration-storage). Accepted work continues
and releases reach the original controls. After primary durability close
the old dispatcher then router. Publish the new graph together on the loop,
retaining the selected room ID if present, otherwise choosing the first.
Predictions and recipe selection start fresh. Physical input requires a new verified baseline and release of held buttons.

A definite pre-install failure keeps the original graph. Uncertain writes
or a durable save without activation require controlled exit and inspection.
If shutdown exhausts its budget with a save still pending, report unresolved
graph cleanup and leave retirement with its owner. After save settlement
a remaining filesystem worker has no graph access and can be observed
independently of device retirement.
Shutdown supersedes publication. Never replay or roll back automatically.
See the [result contract and recovery cases](../engineering/investigations/047_CONFIGURATION_PERSISTENCE.md).

## Linux design choices

Prefer mature networking facilities and initially favor non-blocking I/O. Qualify transports and adapters independently against the [Clonker 10000 reference](https://github.com/djacobson/clonker-10000) before building the core.

One owner drives each persistent TCP stream, including receive maintenance while idle. The Linux application uses nonblocking Session with EVENT readiness by default to avoid periodic idle polling. Engineers can select POLL at initialization for comparison and troubleshooting. Both share the same transport. Standalone use requires no asyncio loop and retains NativeSession for timeout and blocking investigations. Keep both timeout and blocking calls off the application loop even after readiness. True blocking can stall the owner and delay cancellation indefinitely. Wakeups must cover absolute deadlines even without socket activity. Adapters choose policy and pacing by device or command category. The transport reports local byte acceptance and never replays commands.

See the [Networking Library API Guide](NETWORKING_API.md) for lifecycle, deadlines, policy selection and runnable examples.

Each [Denon adapter](PROTOCOLS.md#linux-denon-avr) accepts one
operation at a time. The router supplies the destination and preserves
the original action context. The dispatcher retains queued detents and their
timestamps. The [async driver](../clonker/devices/denon_async.py) maintains service during pacing and idle. Only the adapter drives its session. Integrated service latency budgets remain open.

## HTTP

[Ordinary HTTP](NETWORKING_API.md#ordinary-asynchronous-http) uses direct asynchronous httpcore connections for one-shot and persistent sequential requests. Router integration covers cloud loopback.

[HTTP ownership and scope](../engineering/decisions/APPLICATION_ARCHITECTURE.md#http-ownership-and-scope) separates adapter policy from shared connection management. Room selection routes new work. Healthy endpoint connections can survive a switch until normal idle expiration. Prefer explicit ownership and practical response checks. The CONFIG browser server uses aiohttp independently. Fixed, bounded command batches remain an experiment separate from sequential HTTP.

## Physical input boundary

[Schrödinger’s Switches](DEVELOPMENT.md#schrödingers-switches) and the application use the same reader. The modules in [controls](../clonker/controls/)
share one asyncio loop.

| Module | Responsibility |
|---|---|
| [pins.py](../clonker/controls/pins.py) | BCM assignments, header positions, terminal labels and wiring notes |
| gpio.py | One active-low request, one fd reader, bounded batches of 64 edges, resynchronization and release |
| recovery.py | Production fault evidence, retry budgets and quiet probes on the same request |
| decode.py | Share phase state and monotonic deadlines for verified samples and edge replay |
| buttons.py | All pushes including both knobs. Require 30 ms stable except 10 ms releases for arrows and skips |
| encoders.py | Four net transitions per detent. Backtracking cancels travel and a diagonal jump clears it |
| selectors.py | Seed a unique room, stabilize changes for 50 ms and retain through travel. Enter CONFIG after 50 ms grounded and exit immediately on open |
| monitor.py | Print baselines, decoded changes and optional physical duration feedback |
| `__init__.py` | Production Controls owns command admission, tap retirement, native promotion, cancellation and release coordination |

[Physical](../clonker/controls/physical.py) starts after graph publication.
Only settled positions can select a target, even at unchanged startup or
recovery. A configured Fidget room allows local no-ops. Missing positions
block physical commands. CONFIG Test Remote still targets explicit rooms.
Failed listener startup leaves CONFIG unavailable until a new visit.

Changed saves close admission and release recorded gestures before writing.
The reader follows switches throughout. After publication or a definite
write failure it drains notifications, resets button and encoder state
and verifies the room against current membership. A continuously verified
CONFIG visit retains handshake progress. Unchanged saves leave input alone.
On shutdown the application ends demand and awaits reader teardown before
retiring the graph. After shared or Custom phase loss, physical
Custom Run requires a fresh scroll to a choice, including single-choice
wrap. An imperfect detent alone leaves selection authority unchanged.

### Physical Time Snapshot

In verified RUN the physical Custom ring wraps from the last recipe through
Time to the first. At startup the first recipe remains selected. Turning
back from it reaches Time. With no recipes, either direction alternates
between Time and NO CUSTOMS. An unassigned position allows only this local
scroll. Selector travel and CONFIG guards still inhibit it.

[Physical](../clonker/controls/physical.py) leaves the dispatcher cursor
on the adjacent recipe. Changing configured rooms still selects the first
recipe. Reverification clears the utility selection and uses the existing
dispatcher cursor rules. While on Time a press retains assigned-room Shift
but cannot arm Run. A turn while held consumes Run as usual. Time never
clears a recovery interlock. Only scrolling onto a recipe does.

Blanking, replacement feedback and a mode switch alone leave the cursor
in place. A tap on Time stays silent even after blanking. Turn away and
back for a new reading. Protected notices retain priority.

[Display](../clonker/display/__init__.py) checks the volatile
`/run/systemd/timesync/synchronized` marker once on entry. It indicates
a successful systemd-timesyncd sync this boot, without guaranteeing current
connectivity or accuracy. If absent or unreadable, or if local time fails,
show **Time unavailable** until replacement or idle. Otherwise capture
OS local hours and minutes once and publish an immutable frame. The OLED
worker fits the digits and smaller AM/PM together on 128×64. The existing
15-second monotonic blank deadline remains the only idle deadline.

### Physical Shift

[Physical](../clonker/controls/physical.py) arms Custom Run silently on a
normalized knob press. Only its matching release can run the selection.
Other button edges and detents consume Run immediately and leave Shift
available. Only Power and Mute presses change meaning. The reader supplies
one press per stable actuation and suppresses held buttons at startup and
rearm. Room changes, cancellation, input quarantine or loss, mode
transitions and pause (including graph replacement and shutdown) discard
the gesture. A new press is required. The Custom selection interlock and
ID collision check apply to Run independently of Shift.

In an assigned RUN room, `Controls.correct_toggle(action_id)` asks Dispatcher
to reverse the current branch prediction synchronously. It returns the
new direction (True for ON, False for OFF) or None for an unconfigured
toggle. Physical sends the result to the independent OLED with the room
heading. Neither outcome creates a ticket or falls through to activation.
Event 20124 (`LOCAL_CORRECTION`) records room ID, toggle ID, applied or
unavailable outcome and previous and next directions (both absent when
unavailable). It carries no equipment or admission evidence.

There is no pending-command check. A queued toggle may resolve using the
correction. Accepted work can still advance the prediction or reset Mute
through ordinary volume reconciliation. See [operation](APPLIANCE.md#physical-shift).

### Physical duration and command promotion

The monitor opts into `observe_hold(pin)` for arrows and skips.
[Buttons](../clonker/controls/buttons.py) measures 250 ms from the stable
press in the GPIO timeline. A stable release wins a tie. The default
decoder schedules no such deadline and the ordinary event callback never
receives a hold. The application passes only stable press, release and cancellation
events for these keys to [Controls](../clonker/controls/__init__.py).
Only Controls can promote after successful tap retirement and its own
250 ms deadline from application press handling. A delayed batch can
therefore show physical duration without establishing command eligibility.

Use `Selectors.assigned_room` for new commands, inhibit missing rooms and
always allow release cleanup. Custom scroll stays local. Only the separate
Run push requests execution. Six stable room changes 2–3–2–3–2–3 within
ten seconds in physical CONFIG produce one handshake after room feedback.
See [D42](../engineering/decisions/APPLICATION_ARCHITECTURE.md#black-box-decisions)
and the [source analysis](../engineering/investigations/080_MAPPING.md#what-the-original-actually-does).

### Recovery

Notifications wake one owner. Check per-line continuity and monotonic
baseline bounds, then compare predicted levels with one grouped read.
Repeated polarity and irregular request-wide numbering alone proved
unreliable as loss signals. Retry a disagreement once. An unconfined
mismatch, bad line counter or timestamp, or exhausted verification
invalidates input. Normally allow four passes of up to 64 notifications.
In verified production RUN only, if readiness or a snapshot race consumes
the fourth pass with no selector activity, disagreement or pending rearm
and at least 64 of the 256 notifications still budgeted, yield once and
try one read and verification. Preserve predictions, touches, raced
changes and the remaining budget. If readiness or a race persists on
one rotary phase with a first-pass read, no unrelated movement, pending
deadlines, active or muted buttons, probes or ownership uncertainty,
reserve another 64 within that same 256 and yield once more. Require
the oldest event to be at most 5 ms old through final whole-request
verification. Only the same pair may appear in the tail. Count pressure
before silently reseeding that pair with zero travel. Custom requires a
fresh decoded selection. Volume leaves selection protection unchanged.
Active Shift remains subject to global loss. See [bounded recovery and
recorder outcomes](../engineering/investigations/116_COOL.md).
No decode or deadline advancement until verified. Retain line history
across reseeding. After an exhausted turn, suspend readiness for 30 ms
while invalid, then drain again even without a new edge. Keep the request
open. Four consecutive exhausted turns retire that request and end
the standalone monitor. Reseeding resets the consecutive count and
starts fresh selector guards. Production retains a separate fault history.
Wake on readiness or pending deadlines, including a 50 ms check while
buttons are down. No idle polling. A cycle between reads can disappear.

The caller supplies assigned room IDs. Inhibit during startup, travel,
ambiguous positions, unassigned rooms and CONFIG. Selector activity
cancels live presses (`cancel` by BCM for original-owner cleanup), clears
partial travel and mutes held inputs until release. Even discarded reads
can veto. Only a single first-pass room notification with unchanged
verified contacts, full prediction agreement and already eligible RUN
can bypass this reset. CONFIG never qualifies. Revoke CONFIG immediately
on activity and require 50 ms quiet before assertion or RUN admission.
The validating sample itself cannot contribute travel.

Discard partial travel, pending gestures and CONFIG on loss. Consumers must end outstanding gestures on loss before accepting a new
baseline. Recheck readiness after timestamping the grouped read and
retry if activity raced it. An interrupt delivered later with a timestamp
older than that baseline forces a fresh read. Never synthesize a press
from a held startup level. Sequence checks cannot prove electrical fidelity.

### Production resilience

Production keeps the grouped fd. Local containment requires two
consecutive drained, race-free reads at the start of a turn with the
same wrong levels confined to one button or phase pair, intact counters
and timestamps, agreement elsewhere and no selector activity. This is
an operational inference. GPIO cannot distinguish a silent stuck level
from a legitimate long hold. Standalone monitoring still reports global
loss on persistent disagreement.

Remove a quarantined button from debounce, holds and watch. Cancel its
original owner once. Discard both phases of a suspect encoder, leaving its
push independent subject to the Custom Run guard. Continue checking all
edge histories. A gap even on a masked line may indicate shared FIFO loss.
Probe after 250 ms, then require two matching reads at least 50 ms apart
without intervening activity. Require release for a button. Rejoin at the
last verified line count and current phase with zero travel. Discard guard
samples and reject late edges predating rejoin. Failed probes wait 500 ms,
1 s, 2 s, then 5 s between attempts. Quarantine survives publication and
request replacement. Reseeding restarts quiet verification.

Wider uncertainty revokes CONFIG and targeting, drops handshake progress
and ends physical gesture demand. Even room acquisition loss revokes
CONFIG conservatively. Normal room movement in CONFIG keeps the visit.
Reopen after source errors, four losses within two seconds, four consecutive
exhaustions or sixteen completions on pass four or later within one second. Remove
the reader and release the request before retrying indefinitely at 250 ms,
500 ms, 1 s, 2 s, then 5 s. Only ten seconds of verified operation after
the selector guard reset escalation. One deadline checks sustained health
even at idle. No command is generated from recovery samples.

Recorder event 20123 identifies transitions by BCM group or whole request.
Masks use bit positions equal to BCM offsets. Software quarantine cannot
prevent fd starvation. Selective kernel edge suppression remains disabled
pending [platform verification](../engineering/investigations/098_NERVES.md).

## Independent OLED

Physical operation starts one optional [feedback owner](../clonker/feedback.py)
before building the first graph. One SH1106 worker uses the [provisional 300 kHz bus](PLATFORM.md#oled-bus-and-rollback). Graph construction binds short synchronous Controls and
Dispatcher observers. Publication replaces the foreground and rearm waits
for verified position. An assigned RUN room heads the word RUN. Assigned rooms show CONFIG alone,
even after selector changes. The mode heads each missing-room
message. During travel, admission closes immediately. The worker allows
100 ms from the first missing-room post for a settled room to replace
No room or Unassigned before starting output. Later ordinary feedback
cancels this wait and protected notices take priority. An assigned no-op room still allows local selection and shows
No action for an unconfigured press. Quarantine and rejoin name the affected
control. Inputs paused indicates wider loss. Recovery still requires a fresh
selection when the Custom interlock is set.

New local intent takes focus. The owner holds only the currently admitted
ticket, whose identity spans one graph and invocation. Its source separates
physical selection and activation from delayed promotion, direct requests
and browser Test Remote. Movement, release and deferred promotion never
grant focus. A stale success cannot replace a newer selection. The step
observer removes inversion on acceptance before cleanup. Toggle direction
is the accepted command. Recipe progress counts accepted steps. Done requires
completed retirement, all steps accepted and successful cleanup.

Incomplete physical recipes and cleanup failures can interrupt focus even
after graph replacement. The terminal observer uses the original graph's
room and action labels. In `1/3 OK 2? 1 SKIP`, one step was accepted,
step two is uncertain and one was never attempted. A step marked `!`
failed and `X` means cancelled. HALT or CLOSED indicates a stop without
an interrupted step. CLEANUP! flags cleanup failure even at full acceptance.
Detailed evidence remains in the terminal record. Long names use the same
ellipsis as other frames.

[Display](../clonker/display/__init__.py) accepts local feedback in a
single-use async context with an explicit opener. Use `room(name)` on a
room transition. Use `show(text, originating_room)` for commands and
Custom Action selections, omitting the heading for global mode changes.
Selection stays local. Use `inverted=True` for successful admission.
Only a subsequent report can indicate completion or incomplete work.
No display call dispatches commands, changes selection, confirms equipment
state or triggers capture.

Ordinary feedback, including inverted admission, persists until replaced
or blanked. Every publication renews the 15-second idle timer, even when
pixels repeat. An explicit `duration` in seconds runs from publication and
falls back to the current room, or blank if none. A room or mode transition
replaces the ordinary message. The first command after idle wakes the panel.

A condition protects the room, latest ordinary frame and one alert. An
alert overlays ordinary feedback for at least four seconds from successful
presentation. Only a newer alert can supersede it early. Each publication,
even identical text, gets its own hold once presented. Confirming identical
pixels already visible counts as presentation without another write. A late
transfer for the previous alert cannot start the new timer. Ordinary input
continues to coalesce underneath. On dismissal show the latest unexpired
state, respecting idle. An alert cannot revive an already idle command.

One worker owns initialization, [Pillow layout](../clonker/display/render.py),
[SH1106 output](../clonker/display/oled.py) and release. Neither rendering
nor bus access holds the state lock. Internal `REFRESH` spaces update starts
by at least 100 ms. Rendering and transfer count toward the interval.
After a slow write the latest eligible state can start immediately. There
is no catch-up queue or editor setting. Packed-pixel comparison suppresses
duplicate writes. Hide retains display RAM.

Output is optional. Retry an update raising OSError once against current
state after invalidating cached pixels and power state. Initialization,
other rendering or driver errors and exhausted retries end the worker.
Inspect `error` and `retries`. Publishers drop feedback after failure.
Exit requests stop and joins asynchronously. The worker attempts to hide
and release even after a fault. Display errors including cleanup failures
stay local by default. The standalone demo uses `strict=True` and checks
during the exercise and on normal exit. Even recovered retries fail
qualification. Restart with a fresh instance after investigation. There
is no automatic reopen or guaranteed shutdown deadline. Cancellation
cannot interrupt synchronous I²C. Main keeps observers through graph
retirement, then detaches the output and joins off-loop. A blocked transfer
can outlive the application stop budget and prevent process exit. Panel
presentation during shutdown is best effort. Application samples expose
OLED readiness, retry count and failure class. Event 20026 reports a
latched failure without recording names or raw exceptions.
