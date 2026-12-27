# 045 — Assembling the Monster

**Engineering proposal for owner review. Documentation only.**

## Executive summary

Build one application around the existing dispatcher and router. Give main
one active configuration and one place to admit commands. Start in RUN by
default. In CONFIG add a small aiohttp server on the same loop. Let the Test
Remote submit explicit-room actions. For a real edit, prepare offline, pause
input, persist, retire the original owners and publish once. A failed write
before replacement can leave the entire running system intact. A failed
retirement after replacement must leave commands disabled.

[Accepted decisions](../decisions/APPLICATION_ARCHITECTURE.md) ``5.1.01–12
and the [roadmap](../decisions/CHAPTER_ROADMAP.md) establish the single loop,
division of responsibilities, bounded execution, durable v5 storage,
CONFIG boundary, familiar editor and application-before-LG sequence. The
owner also approved retaining generic pairing with implementation deferred.
Owner review broadly endorsed the architecture, persistence before retirement,
failure handling, compatibility, pairing accommodation, Test Remote and
sequence. Direct LAN access and early runtime switching are requirements.
Signal mapping, budgets and library selection remain proposals.
No departure from those decisions or modification
of qualified execution internals is requested.

## Evidence and limits

Fetched GitHub main at `003f1754fab728ff17ab93a528fd020a7bd1bbb4`
(#50), first parent `daea84d` (#49). The initial Cloud checkout `53d8f9b`
predated both. [Owner report](040_INTEGRATED.md#owner-qualification)
records **297/297** Pi regression at `fa6de6e` and **25/25 distinct live
stages across revisions**. The first 21 stood, then revised cancel,
shutdown, sustain and rooms passed. Real Denon/Roku, synthetic controls,
Pi Zero 2 W, Python 3.13.5. Evidence includes concurrent owners, persistent
TCP and HTTP, recipe interleaving, gesture cancellation and release to the
original room. Private logs were outside this review. Retain the
[intermittent Denon observations](037_SYNTHETIC_CONTROLS.md) and original
[200 / UNCERTAIN](041_CANCELLATION.md). [042](042_CANCELLATION.md) requires
timely complete response evidence on the same attempt. Status alone cannot
establish acceptance. [044](044_READABILITY.md) found normalized AST
equivalence across 16 modules against `daea84d` after five presentation
edits. No new execution evidence there or here. Production integration remains unqualified.

Target the deployed Pi. Python 3.11 was a planning reference only.
Add another interpreter only for a demonstrated compatibility need.
Before dependency installation David should verify the [recorded
platform](../../docs/PLATFORM.md) against the Pi. Confirm Raspberry Pi OS
Lite release (Debian 13.8 Trixie), architecture and userland (64-bit
aarch64), kernel (6.18.65+rpt-rpi-v8), service interpreter path and
version (CPython 3.13.5), project virtual environment, installer target
and free storage. Record drift before selecting packages.

## Production inventory and ownership

Paths under [clonker](../../clonker), read alongside the
[execution contract](../../docs/ARCHITECTURE.md).

| Existing modules | Responsibility to preserve |
|---|---|
| system/storage.py, config_json.py, device_config.py | Bounded candidate reads, normalized editor document and wire revision, detached immutable Config |
| devices/device_types.py | Ordered editor capabilities and port suggestions independent of runtime availability |
| controls/__init__.py | One logical source, selection, gesture timers, captured tickets and local feedback |
| actions.py, dumb_queue.py | Dispatcher owns predictions, ordering, acceptance-based waits and tail continuations. Queue counts pending and in-flight against 128 before task creation |
| device_router.py | Two-pass alias discovery and prepared command identity routes. Owns receivers, Roku owners and shared HTTP sessions |
| devices/denon.py, devices/denon_async.py | Translation and framing, unpaced default, persistent receiver and idle reader |
| devices/roku.py | Native recognition, press-first holds, independent keyup and fixed 100 ms volume braking |
| net/http.py, net/wake_on_lan.py | Outbound framed exchanges with retirement fences, bounded datagram send |
| net/tcp.py, net/tcp_async.py, net/tcp_native.py | Session and EVENT readiness for production Denon. Native blocking options stay outside application operation |

Proposed additions shown with +. Keep construction and retirement in short
functions in `main.py`. Use a tuple of named fields if passing the active
references together helps. No Application class, separate lifecycle module,
background queue pump or import from engineering probes.

```text
python -m clonker.main (+)   asyncio.run once
  ├─ settings, stop event, mode requests, separate gates, single save task
  ├─ device_config / config_json → system.storage (+ durable write)
  ├─ active document + revision + Config
  │    ├─ Controls → Dispatcher [owns Dumb Queue] ← explicit-room submit
  │    └─ same Config → DeviceRouter ← Dispatcher executor
  │                        ├─ Receiver → TCP + readiness
  │                        ├─ Roku / generic HTTP → endpoint Session
  │                        └─ Wake-on-LAN
  │       router.wake → dispatcher.wake
  └─ CONFIG only → admin_web.py (+) + www/{index,remote}.html (+)
                     → current read / save / submit callbacks in main
                     → temporary pairing session → future adapter
```

### Startup, operation and stop

1. Parse local settings (private absolute file path, log level, fixed bind
   address/port, `--mode run|config`). Keep them outside v5. Initialize
   sanitized logging. On Linux install loop handlers for SIGTERM and SIGINT
   that set the same stop Event. Repeated signals must not cancel cleanup.
2. Load once as described below. On the running loop build
   `DeviceRouter(config)` then `Dispatcher(config, router)`, assign
   `router.wake = dispatcher.wake` and build `Controls(dispatcher, feedback)`.
   Router construction prepares owners for routes. No eager connectivity
   checks. Select first configured room, including a valid Fidget room.
   Keep lightweight feedback separate from equipment verification.
3. Unwind partial graph construction on error. Otherwise publish once,
   check stop and open ordinary command admission. Start without a site
   and apply the CLI choice (default RUN) via the runtime request path.
   Before GPIO, exercise RUN via an in-process engineering input fixture.
   No hidden RUN endpoint.

### Runtime mode ownership

Introduce synchronous `request_mode(RUN)` and `request_mode(CONFIG)` on
the application loop in assignment 1. Recommend Linux
`loop.add_signal_handler` callbacks requesting CONFIG on SIGUSR1 and
RUN on SIGUSR2. They need no new service. Check service signal conflicts
and install before announcing readiness because unhandled signals can
terminate the process. Later GPIO can call the same interface. No toggle
or async lifecycle work in callbacks. Signals may coalesce or arrive out
of send order. Observe achieved mode before sending dependent requests.

Main keeps desired and actual mode, one wake Event and one coroutine
owning transitions. Record the latest delivered request and wake it.
Clear the event before reading desired mode, serialize operations and
recheck stop and intent after awaits. Ignore settled repeats. An invalidated site always needs teardown,
even when desired and actual mode match again. Once exit
starts, complete cleanup even if CONFIG is requested again, then rebind.
Log actual mode separately from requests. No state-machine framework.

- **Enter CONFIG.** Gate web requests until runner setup and site start
  succeed and CONFIG is still wanted. Reverse requests or stop during
  startup require cleanup before publication of another mode. Allow 5 s
  for startup, then cancel and settle startup and clean partial resources
  within a separate 5 s cleanup budget. On port conflict, address loss
  or timeout report failure, return to RUN after verified cleanup and
  wait for a fresh CONFIG request. No retry loop or wider bind. Ordinary
  controls remain available.
- **Leave CONFIG.** Immediately invalidate the site's admission flag on
  a RUN request. Stop accepting sockets. Reject late keep-alive requests
  and check the original site's flag after body reads before mutation.
  Cancel future pairing sessions, drain or cancel bounded handlers and
  clean the runner. Discard unclaimed submissions. A claimed save remains
  application-owned through settlement even on browser disconnect. Finish
  it under the save policy before declaring RUN or rebinding. Reload on
  next visit if the reply was lost. Existing Remote tickets belong to
  dispatch. Confirm socket closure before declaring RUN. If cleanup
  cannot establish closure, keep admin disabled, prohibit rebinding and
  escalate to bounded shutdown.
- **Ordinary transitions** never reload configuration, rebuild owners,
  reset selection or predictions, interrupt accepted commands or retire
  persistent connections. Normal idle expiry continues. Only a changed
  save invokes replacement and pauses ordinary commands. Its completion
  can reopen ordinary input in either mode but cannot reopen web admission.
- **Full shutdown.** SIGTERM and SIGINT latch stop, close both gates and
  wake the same coroutine. Ignore subsequent requests. Finish any web
  cleanup underway, settle the owned save under stop rules and retire
  the graph exactly once. Use this order on fatal errors too. Record
  primary failure before secondary cleanup errors.

**Retirement barrier.** Stop new edges, allow existing releases to reach
their captured controls. Call `await dispatcher.close()` then
`await router.close()` after dispatch drain. Use immediate global
cancellation for changed saves and stop, so long recipe waits cannot set
shutdown duration. [Dispatcher.cancel](../../clonker/actions.py) invalidates
gesture timers, clears pending work, signals holds even at zero occupancy
and spares protected cleanup. Join covers outstanding items only.
[Router.close](../../clonker/device_router.py) gathers owner closes.
[Roku.close](../../clonker/devices/roku.py) shields the worker, services
paced releases and reports remaining unknown keys. A Sunroom keyup can
still be due after selection moves to Den and the queue empties. Never
redirect it, drop the owner early or treat socket close as keyup.

Use monotonic deadlines, initially 10 s combined for dispatch and owner
retirement, 5 s for web drain, 10 s for file work, within a proposed 30 s
process stop budget. Verify against actual retry timing and Pi storage tails.
Observe owned tasks with timed `asyncio.wait`. On timeout keep the fence,
allow remaining safe cleanup within the outer deadline, never close under
a live writer. A task cancellation cannot stop a running fsync. Python
loop teardown can also wait for workers. Require an external hard stop
(e.g. systemd TimeoutStopSec with margin) for a wedged process, report
uncertain effects and inspect storage and equipment before manual restart.
No promise of a hard bound on kernel I/O. Prefer existing local retirement
and reconnect for ordinary failures. Escalate stuck ownership to controlled
process exit, no blind retries, reboot, restart loop or new supervisor.

## Persistence and replacement

[Storage](../../clonker/system/storage.py) tries primary, `.bak`, `.bak.old`
in order, checking size and read length. OSError or ValueError permits
fallback with path and exception class. Exhaustion raises RuntimeError.
[load](../../clonker/device_config.py) returns only frozen runtime data.
For editing use the same `read_validated` with a callback returning
`config_json.from_json(raw)`, canonical bytes, revision and
`device_config.prepare(data)` together. This also checks serialization
size before accepting a candidate. Test the edge case of compact UTF-8
whose escaped canonical output exceeds the limit. Report it as an editor
compatibility issue rather than silently overwriting the original. Keep
the normalized document private and serve a detached copy. Do not reconstruct
credentials from routes or read a second file for the UI.

[Codec](../../clonker/config_json.py) bounds input and compact output at
262,144 bytes each. Store only version and rooms. The eight-hex FNV-1a
revision is a compatibility check with collision risk, never authorization.
Compare canonical bytes for equality, including credentials. Preserve
command field exceptions, step waits and unsupported but valid LG data.
No valid candidate means fail closed with a sanitized actionable error in
either mode. Restore a reviewed private v5 file offline and relaunch.
No default device destinations, automatic rewrite or emergency listener.

### Save algorithm

1. Accept one bounded CONFIG submission at a time. Claim the slot on the
   loop before awaiting preparation. Reject concurrent saves or pairing
   with 409. Remove only the required revision from the submitted object.
   Reject missing/stale revision, unknown fields, invalid schema, oversize
   raw document or canonical output. Normalize, serialize and compare
   against the current document. Re-read the best valid disk candidate
   and compare canonical bytes with active before accepting even an
   unchanged save. Reject external divergence or exhaustion. Use one
   service writer and a private directory, require offline external edits.
   This check alone cannot serialize arbitrary filesystem writers.
2. Identical returns unchanged, including after backup recovery. No repair
   writes. Invalid, stale and identical requests never gate commands, reset
   selection, disturb owners or refresh connections. For a change prepare
   the complete detached replacement on the loop before gating. Keep it
   idle. Reject construction errors and dispose any partial resources.
3. Gate new commands and control activations in one loop turn. Continue
   maintenance, releases and already accepted work during the bounded write.
   Run blocking filesystem steps via `asyncio.to_thread` with immutable
   bytes. Recheck disk consistency immediately before writing. Require a
   positively validated source. Distinguish missing/invalid primary from
   permission or transient I/O errors on save, refusing ambiguous reads.
4. Add a small atomic byte writer in `system/storage.py`. Caller supplies
   validated content and destination. First install the validated previous
   active bytes as `.bak`, then candidate as primary. For **each** use
   exclusive mode-0600 temporary creation in the same directory, complete
   write, flush, file fsync, close, bounded byte comparison and v5 readback
   validation before `os.replace`, then fsync the opened parent directory.
   Propagate the failing phase and whether replacement occurred. Close
   descriptors and unlink only owned leftover temps on failure. Never
   rotate corrupt bytes over good ones. A matching valid backup can stay
   if known durable, otherwise reinstall atomically. Leave `.bak.old` as
   a legacy fallback. No third rotation required.
5. Only after primary durability retire the old graph as above. On clean
   close publish all new references together without awaiting, reset
   predictions and recipe index, retain selected room ID if present,
   otherwise select first. Reopen only if still running and ready. Future
   GPIO must consume held edges through neutral before admitting fresh
   presses. All handlers resolve current state at admission, never cache
   dispatcher references across an await.

Persistence first lets a definite write failure retain old connections.
The tradeoff is that a restart may load the new file before anyone saw
success. A save click does not instantly cancel ongoing steps. An earlier
quiescence would sacrifice healthy sessions even on ENOSPC. No hot mutation,
dual execution or queue migration. Existing close and submit contracts
suffice. New work consists of application gating, save coordination, disk
inspection with source/error detail and durable write helpers. Qualify
those boundaries and the newly chosen cancellation points. Any change to
release deadlines, adapter fences or dispatcher semantics requires separate
approval and regression.

| Outcome | Administrative result and recovery |
|---|---|
| Before primary rename, definite failure | 500, unsaved, old active. Discard candidate, reopen old admission unless stopping. For external divergence require reload/restart before further edits |
| Rename happened, directory sync failed or worker timed out | 503, durability unknown. Fence commands and saves, settle worker if possible, retire safely and exit for inspection. Never race a rollback |
| Durable file, old cleanup failed or activation failed | 503, saved but inactive, identify persisted revision, no admission. Dispose idle resources, report unresolved releases and require operator reconciliation before restart |
| Clean publication | 200, saved and active with new revision. On lost reply reload before deciding what to do |
| Stop during save | Abort before write if possible. Once started, retain and join the application-owned task despite browser disconnect. Record durable result, skip publication if stopping, retire both graphs once |

Allow bounded response delivery before fatal exit where possible. During
transition return busy for action requests and configuration reads that
could misrepresent disk state. Never reopen from an unconditional finally.
On abrupt DFRobot power loss ignore orphan temps. Before primary replace
expect the old primary or validated fallback, afterward validate whichever
survived, falling back in order. A successful directory sync completes the
Linux contract, subject to media honoring flushes. No periodic writes,
scheduled sync, database or guarantee against SD failure. Test interruption
at each boundary, including recovery from backup alone.

## Historical transfer

Source tree pinned at [Clonker 10000 c908b67](https://github.com/djacobson/clonker-10000/tree/c908b67f390159556c0a7476a84d5857f9ce0511/firmware/clonker).
Paths below are relative to firmware/clonker.

- `main.py:267–646` loads settings, polls physical inputs, actions and
  adapters and starts, polls and stops web from the CONFIG switch. Keep
  mode ownership and independent servicing. Linux tasks and callbacks
  replace cooperative polling, low-memory aborts and heap management.
- `device_config.py:647–674,783–968` separates recovery from repair,
  checks revision, bound path and disk equality, skips identical saves,
  prepares adapter cache, verifies temporary content and rotates backups.
  `devices/device_adapters.py:165–243` prepares and activates routes.
  `net/web.py:664–766` resets controls and clears actions/toggles after
  change. Linux must finish original releases before switching. Use the
  validated backup as baseline when primary is damaged, extending the old
  save path that expects a readable primary.
- `net/web.py:_build_response` and `www/index.html` define the actual
  exchange. Preserve no-store, save then refresh, and explicit uncertainty
  after a lost response. Leave flash streaming, manual HTTP parsing,
  response caching for memory pressure and send pacing behind. Adapt
  `firmware/tests/host/config_refresh_test.py` page/config refresh coverage
  after removing its clock dependency. The historical standalone pairing
  probe `firmware/tests/test_lg_webos_pairing.py` prints a key. Never copy
  that behavior into production or qualification logs.

## CONFIG administration

Recommend [aiohttp.web](https://docs.aiohttp.org/en/stable/web_reference.html)
with a maintained release compatible with the verified Pi environment.
Use `AppRunner` and `TCPSite` on the existing loop, stopping the site and
cleaning the runner per CONFIG visit. Avoid a nested `run_app`. Check
transitive packages (including multidict, yarl and frozenlist), security
updates, ARM wheel or OS package availability, install size, idle RSS and
CPU on the deployed platform before adoption. No install here.
Standard library http.server is synchronous and raw asyncio streams would
make the project own parsing. An ASGI server plus framework adds lifecycle
integration for two pages. Outbound `net/http.py` keeps all device ownership.

Proposed limits to measure on Pi:

- Preserve direct CONFIG access at `http://<pi-host>:9090/` (historical
  `net/web.py:41`). Bind the trusted private LAN address and restrict
  ingress to the household subnet. Check IPv4 and IPv6. No public or guest
  access, internet forwarding or public tunnels. Optional engineering
  loopback binding. No SSH, login service or certificates required.
- Any reachable client can read and change configuration and issue
  commands. Plaintext HTTP exposes credentials including client keys to
  traffic observers and permits tampering. Use CONFIG only on a trusted
  LAN. Return to RUN promptly. Browser checks cannot authenticate clients.
- Allow only configured Pi names or addresses and port in Host. Require
  matching same-origin Origin on POST, reject missing/null or foreign
  origins, ignore forwarded headers and disable CORS. Prevent framing,
  set no-referrer and no-store, restrict routes and methods and render
  untrusted strings as text. Suppress access/body logs and tracebacks.
  Never forward documents to recipe services. Review imported endpoints.
- Require JSON on document/pair POST. Allow 256 KiB plus 1 KiB envelope
  for revision, separately enforce codec limits on document and output,
  512 bytes for pairing, empty action body. Reject compressed bodies
  before inflation (disable auto-decompression), duplicate parameters,
  invalid encoding and excess length including chunked input. Bound
  request line and field sizes (8 KiB each), use supported parser header
  count limits and verify selected version. Return safe JSON errors.
- Initially allow eight active handlers, refuse excess with 503 before
  reading bodies, one save slot, 5 s body deadline and idle keepalive,
  bounded replies and 5 s shutdown drain. Save completion follows its
  own budget. Keep request tasks separate from accepted work. Middleware
  cannot bound pre-header trickles or all sockets. Test slow headers,
  stalled readers and disconnects against the pinned runner. Verify
  parser limits, process FD ceiling and isolation before widening access.
  Verify subnet isolation and absence of internet exposure before
  household use. If network trust is uncertain, keep CONFIG off.

### Browser contract inventory

All paths below are CONFIG only. Preserve JSON `error` on API failure,
400 invalid, 403 read-only, 409 conflict, 413 too large, 503 transitioning.
Reject unknown routes and wrong methods. Keep platform settings out of v5.

| Historical method and path | Chapter 10 disposition and contract |
|---|---|
| GET / | Required. Serve adapted www/index.html |
| GET /remote.html | Required. Serve adapted www/remote.html |
| GET /api/config | Required. Top-level version, rooms, revision, device_types from DEVICE_TYPES and boolean filesystem_writable. Writability is advisory, actual write errors still matter. Include client_key for authorized editing |
| POST /api/config | Required. Flat v5 plus revision. Return message, saved boolean (false unchanged), revision. Add separate persisted/active outcomes on failure, unknown where necessary |
| POST /api/action?room=…&action=… | Required. Explicit IDs and admission response below |
| POST /api/pair/begin | Temporary. Valid type and endpoint, 501 unavailable |
| POST /api/pair/status | Temporary. Session, 409 unavailable/expired |
| POST /api/pair/take | Temporary. Session, 409 unavailable/expired |
| POST /api/pair/cancel | Temporary. Session, 409 unavailable/expired |
| GET /api/clock | Obsolete Pico clock status. Remove browser polling and panel, rely on Linux time service |
| POST /api/clock?utc=… | Obsolete browser synchronization. Never grant clock-setting privilege |
| GET /api/flight-recorder and ?backup=1, 2 or 3 | Deferred. Historical current/numbered text attachment, 404 when absent. No file browser or journal substitute. Later delegate to bounded diagnostics |

Reuse layout, Fundamental and Custom editing, descriptions, chooser and
local recipe import. Preserve the historical Browse Recipes link and file
workflow. Inspect actual fixtures under [recipes](https://github.com/djacobson/clonker-10000/tree/c908b67/recipes):
LG starter has two rooms, Roku/Denon three. Exercise both, disabled types,
manual keys, Unicode and blank assignments. Raise the editor's hardcoded
16384-byte check and message to Linux limits. Warn on export back to the
16 KiB platform. Browser JSON byte count can differ from canonical Python
escaping. Server has final say. Keep revision and metadata out of imported
and stored v5. Update the historical catch path that treats every non-2xx
as a definite failure. Disable resubmit on ambiguous or inactive outcomes,
show recovery instructions and reload to verify. Never auto-repeat a POST.

### Test Remote

`www/remote.html:450–485,535ff` populates rooms and recipes from config,
serializes clicks with busy state and displays result.message or error.
`net/web.py:_action_request` calls `actions.dispatch(room_id, action_id)`.
Use `dispatcher.submit(action_id, room_id=room_id)` directly in the gated
callback. Controls would introduce selector mutation and artificial
press durations. Validate exactly one room and action, capture current
references and submit without an intervening await. Have the adapted
page send its loaded revision in a header, reject stale pages with 409
and prompt refresh. Require the header to avoid dispatching a reused ID
after replacement. This narrows compatibility with older callers.

Retain `ok, status, room, room_name, action, configured, queue_depth,
message`. Use `dispatcher.status()["outstanding"]` for depth and report
queued on ticket, no-op on None (a blank toggle direction need not mean
both alternatives are blank). Derive configured from the prepared action.
Historical dispatch could enqueue unconfigured work. Preserve Linux local
no-op behavior and reject incomplete recipes or unknown IDs with 400,
capacity with 429. Admission never promises a supported adapter, successful
transmission or observed state. Label LG control unavailable in the UI.
No arbitrary endpoint command, direct adapter calls, per-browser queue or
replay after a lost response. Physical gesture timing needs separate tests.

### Pairing compatibility

`devices/device_adapters.py:55–78` selects by enabled type and pairing
capability independently of action lookup. `devices/lg_webos.py` owns
registration and connection roles, `devices/lg_webos_pairing.py` handles
begin, poll, safe versus UI status, take and cancellation.
`net/web.py:250–452` owns the short browser session.
`www/index.html:496–806` captures the edited destination and key field,
shows instructions and target responses, allows manual copying and
checks the destination before Use Client Key fills the form.

Keep `lg-webos` metadata and manual `client_key` (up to 512 characters).
Show availability separately. Implement only the four explicit errors
above after request validation. No token, network access, dummy adapter
or simulated success. A test-only fake can exercise the future contract:

1. Begin with `{type, endpoint}` from unsaved fields, including a device
   absent from active rooms. Validate supported type and destination
   (historical nonblank endpoint up to 64 characters). Exclude saves and
   competing begins while reserved. The adapter must coordinate any
   conflict with runtime connections internally, outside the Dumb Queue.
2. Bind one opaque random session to the authorized client, expire after
   60 monotonic seconds even if the browser vanishes. Status by session
   returns session, state, endpoint, error, key_available, remaining_ms,
   instructions and bounded responses. Historical 250 ms adapter polling
   is an implementation detail. UI responses may themselves contain keys.
3. Take once returns `{client_key}` then clears. Cancel returns state
   cancelled. Reject wrong, expired or consumed sessions. Cancel adapter
   work and drop sensitive references on failure, timeout or CONFIG exit.
   No tokens, responses, credentials, submitted JSON or parser messages in
   logs, exceptions, metrics or downloads. Only a separate explicit Save
   can persist or activate the edited key.

## Proposed implementation assignments

Each row requires a separate work order. Run existing automated regression
alongside focused checks. Reserve live equipment for the assembled system
unless execution internals change or a specific unresolved failure demands
earlier evidence.

| Order and prerequisite | Scope and production files under clonker | Automated exit evidence | Live need and principal risk |
|---|---|---|---|
| 1. Lifecycle after work authorization | main.py composes existing modules, startup reads, request_mode, separate gates, signals and teardown. Use a test-only listener double until 3 | Subprocess mode and stop signals, overlapping requests and partial startup failures, simulated input, real loopback owners, empty and full shutdown. No leaked tasks or late admission | No devices. Risk of losing releases or closing under active writers |
| 2. Save after 1 and failure-policy review | system/storage.py durable helper, device_config.py document loading if needed, main.py serialized replacement | Fault matrix below, unchanged identity, deterministic concurrent submissions, original-target release before publication. Every outcome distinguishes disk and runtime | No devices. Risk of split state or duplicate ownership |
| 3. Administration after 2 and platform and dependency review | admin_web.py, www/index.html, main.py and project dependency declaration. Editor, pairing errors and runner lifecycle | Actual runtime site transitions, loopback and direct LAN browser checks, hostile requests, disconnect and bind recovery, Pi package and idle measurements. RUN unreachable and logs clean | Pi OS smoke only. Risk of credential exposure and loop stalls |
| 4. Remote after 3 | www/remote.html, admin_web.py and main.py submit callback | Browser to real dispatcher to loopback peers, malformed/stale calls, overload and no-op. Same owner identity and unchanged local room proven | No devices until 5. Risk of bypassing ordering or confusing admission with delivery |
| 5. Integration after 1–4 and owner-approved fixtures | Engineering tests and evidence only expected. Review any production fixes separately | Full regression on recorded revisions, repeat mode/save/failure matrix, resource comparison and recovery report | Pi and both device families below. Close only with observed outcomes, unresolved anomalies dispositioned and owner review |

Document supported server interfaces and validated examples in the
Networking Library API Guide when introduced. Update architecture and
platform references when implementation changes what is true.

## Integrated qualification plan

**Automated, no equipment.** Record build, interpreter, OS, dependency
versions, fixture revision and individual results. Run on the verified Pi runtime.
Use private disposable paths and synthetic
credentials. Exercise clean, missing, malformed, oversized, truncated and
all-invalid loads, valid .bak.old alone, repeated backup recovery, disk
drift, read-only, full disk and errors at write, flush, file fsync,
verification, replace and directory fsync for both files. Kill a child
process between phases and restart. Assert validated old/new content,
backup survival, temp isolation and no success before directory sync.
Process death is not a physical power-cut test. Check permissions and
search captured logs for canary secrets.

**Simulated and loopback.** Use controlled peers with the production graph.
Record identities, connection counts and ordered wire events. Block a
reply, hold a key, switch rooms and fill capacity. Race save with a
delayed recipe, an active send, empty-queue release, client disconnect
and each stop signal. Verify old release, no continuation on new routes,
no replay of uncertain sends, no overlapping writers and failed-close
fencing. Force preparation and activation failures independently. Prove
unchanged, invalid and stale saves leave timers, predictions and healthy
sessions intact. Race two writers with one revision. Test real browser
refresh, import, post, reload and stale remote across edits. Exercise
pair errors without packets, fake-only timeout/take/cancel, slow requests,
oversize, origin rejection, repeated CONFIG launches, port conflicts,
keep-alive shutdown and refused RUN connections. Use Fidget inputs to
prove absence of traffic.

**Runtime transitions.** In package 1 test the interface directly and
with subprocess signals. In package 3 repeat with the real server.
Start in each mode. Cycle RUN → CONFIG → RUN 50 times in one process,
including duplicate requests, reversal during bind, re-entry during
drain and both stop signals during each phase. Check actual mode after
each settled request. Expect exactly one site in CONFIG, no listener
or surviving keep-alive access in RUN and no growth in tasks, sockets
or descriptors. Verify direct LAN port 9090 access from a trusted browser,
reject wrong Host and missing or foreign POST Origin, inspect network
isolation and check logs for secrets.

Hold a port busy, simulate unavailable address and slow startup, release
the conflict and retry explicitly. Verify control progress through failure
and no orphan bind. Force failed cleanup and verify bounded escalation.
Switch mid-recipe and during a held gesture. Compare graph identity,
selection, predicted next toggle, step ordering, original release and
TCP/HTTP reuse inside idle lifetime. Race exit with a partial body,
claimed save, second save, failed write and stop during fsync. Verify
one writer, no stale handler admission after re-entry, correct revision
on reload and no double retirement. Only changed activation or shutdown
should cancel unrelated work.

**Actual Pi and equipment, future authorization only.** Use a reviewed
private test copy and a separate engineering driver for normalized events
where needed. No production test routes. Preflight exact device mappings,
safe volume, visible Roku menus, recovery remote and a harmless recipe
with a wait. Record acceptance, cleanup and owner-observed effects
separately. Compare idle, burst and drain CPU, RSS, descriptors, sockets,
tasks, loop lateness, queue peak, release delay and command latency against
a same-build RUN control. Record CONFIG overhead separately. Require no
unexplained resource growth, stuck keys, leaked listeners, duplicate
commands or missed ownership barriers. Investigate timing outliers before
signoff. Do not repeat the entire transport campaign.

Proposed prompt protocol in exact order. Each deadline starts when that
prompt appears. Show the entire sequence before any future command.
Wait for the exact uppercase token. On mismatch, timeout or owner stop,
gate new actions, perform required releases, record incomplete status and
check equipment manually. Never advance automatically.

| Token | Deadline | Owner action and authorized next step |
|---|---|---|
| `READY` | 120 s | Verify targets, safe levels, menus, fixture and recovery remote. Permit RUN Denon volume-down and Roku navigation via normalized input, then wait for confirmation |
| `RUN_OK` | 60 s | Confirm movement ended. Permit runtime CONFIG entry and listener check in the same process |
| `WEB_READY` | 120 s | Open LAN editor on port 9090 and Remote, verify rooms and unavailable pairing. Permit browser actions and refresh workload |
| `WEB_OK` | 120 s | Use Remote for reviewed Denon down, Roku navigation and safe recipe, refresh during wait, check effects. Permit unchanged and stale saves, then RUN and CONFIG requests during repeated commands within idle lifetime |
| `CHANGE_OK` | 90 s | Verify no interruption and review changed test mapping. Permit controlled save during a recipe wait and captured Sunroom Right hold after selection moves to Den |
| `RELEASED` | 60 s | Confirm Sunroom stopped without movement at the new target. Permit one reviewed new-route click, runtime RUN request, port refusal check and SIGINT |
| `DONE` | 120 s | Confirm new target, stopped motion and restored safe equipment settings. Verify test copy isolated and review shutdown evidence |

If the overlap is missed, record insufficient exposure. Use event evidence
and a newly authorized attempt. Physical observation alone cannot prove
TCP or HTTP reuse. Correlate transport evidence with timings and original
targets. Never infer that a failed release reached the device.

## Decisions required and remaining risks

- Confirm private bind address, allowed names and trusted subnet locally.
  Verify the Pi baseline before choosing an aiohttp release. Check parser
  protections and slow-client resource use on that version.
- Confirm SIGUSR mappings against service conventions. Measure listener
  and storage deadlines and release tails before fixing stop budgets.
  Set acceptable latency limits from RUN observations.
- Authorize the first work package separately. Later approve exact private
  fixtures and interaction script. No deployment or live authority follows
  from this plan.

Keep [deferred choices](../DEFERRED_ENHANCEMENTS.md) intact. GPIO will
feed Controls, OLED will consume feedback and future Flight Recorder
will own bounded evidence and retrieval. No pacing or gesture comparisons,
battery redesign or unrelated refactoring. Follow the [Chapter 11
matrix](../decisions/CHAPTER_ROADMAP.md) for one shared LG adapter.
Separate Sunroom G1 WS 3000 (historically reliable) from Den C6H WSS/TLS
3001 (intermittent Gremlin). Standalone CircuitPython tests rarely exposed
the integrated failure. The historical
[lab section 29.13](https://github.com/djacobson/clonker-10000/blob/c908b67/firmware/tests/TRANSPORT_FAILURE_LAB.md#2913-relationship-to-the-classic-gremlin)
distinguishes GH23A from the classic stall. Neither TLS causation nor a
Linux cure is established. Qualify transport, actual equipment and mixed
integrated RUN/CONFIG workloads separately then. No LG networking here.
