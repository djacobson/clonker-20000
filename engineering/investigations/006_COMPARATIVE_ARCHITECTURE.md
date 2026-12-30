# 006 — Comparative architecture and separation of concerns

**Investigation for owner review.** Static evidence only. The Linux design below is a proposal. The most important boundary is the lifetime of a command. A button can be released after the room changes, a recipe can be waiting while other work runs, and a device can fail after the queue has forgotten its command.

## Findings in priority order

1. **Protect releases and uncertain sends first.** Activation currently attempts final Roku keyups but can erase the only retry state on failure. Moving persistence off the control path creates an additional opportunity for old work to cross into new routing. Give each release its original destination and a lifetime independent of ordinary queue cancellation.
2. **Keep one decision maker for eligible work.** The queue, adapter coordinator and individual adapters currently share ownership rules. A task per button with independent retries would lose ordering and could duplicate effects. Keep the existing scheduling contract as the reference even if the mechanism changes.
3. **Separate equipment policy from I/O mechanics.** LG's two connections form one session. Denon HTTP and TCP can address the same receiver. A socket alone cannot define ordering. Measure endpoint isolation against today's type barriers before changing failure scope.
4. **Simplify the infrastructure first.** The reference spends substantial code on transport progress, compact diagnostics and memory layout. Linux can supply much of that machinery. Preserve the evidence needed to tell a slow write from a failed setup.
5. **Keep management usable in degraded operation.** Integrated CONFIG, optional inputs and display, and recovery from invalid files need explicit startup paths. Network readiness can follow process startup.

## Evidence and change since 002–005

- [10000 main, dfeb9114b4d0e1e8fae5af1aeead9e4e6e39fcfb](https://github.com/djacobson/clonker-10000/tree/dfeb9114b4d0e1e8fae5af1aeead9e4e6e39fcfb/firmware/clonker) is **exactly the snapshot in all four investigations**. No intervening source changes. The early TCP import experiment is already present. Source paths below start at firmware/clonker unless indicated otherwise.
- [20000 main, 2e1cd7494e2ce764d9ccdc19edb407234dc5c23a](https://github.com/djacobson/clonker-20000/tree/2e1cd7494e2ce764d9ccdc19edb407234dc5c23a) contains a [conceptual architecture](../../docs/ARCHITECTURE.md), no production application modules or application import graph. Since 002–005 the significant changes are platform qualification, private runtime separation and a durability contract. See [controller decision](../decisions/CONTROLLER_PLATFORM.md), [checkpoint](../CURRENT_WORK.md), [platform](../../docs/PLATFORM.md) and [customization](../../docs/LINUX_CUSTOMIZATION.md).
- **Historical evidence** from L8–L13 includes local nonblocking TCP/UDP/TLS, orderly reboot and Wi-Fi recovery. Charger removal rebooted the Pi in three NORMAL and one HOLD trials. Recovery does not establish write integrity. Root errors=remount-ro and volatile journaling matter to both configuration and diagnostics. The application service, battery runtime and remote WSS remain unqualified.
- Reading guide: [002 behavior](002_APPLICATION_ARCHITECTURE.md), [003 wire contracts](003_DEVICE_PROTOCOLS.md), [004 experiments and owner preferences](004_PLATFORM_WORKAROUNDS.md), [005 hardware](005_HARDWARE_REUSE.md). The findings below distinguish code paths from those reports of equipment behavior.

## Verified production inventory

Names in each directory omit .py. These are responsibility groups, not a proposed file-for-file port.

| Source | Work actually performed and boundary assessment |
|---|---|
| firmware/boot, code, boot_history/__init__ | Sample storage ownership and remount, establish early TCP import, record reset/run history before main. Separate controller service switch from live CONFIG. |
| main | Composition, configuration load, optional hardware, diagnostic providers, listener lifecycle, cooperative schedule, error policy, performance reports and teardown. Reporting obscures control flow. |
| actions | Public dispatch and hold admission, slot pool, deadline scan, room lookup, sequence continuation, toggle prediction, OLED acknowledgments and failure handling. Keep scheduling near dispatch, move rendering out. |
| device_config | Strict schema, normalization, revision, active dictionaries, backup/load/save and publication of adapter caches. File replacement and application activation have different failure modes. |
| controls/pins, buttons, encoders, selectors, switches | Board mapping, input allocation and debounce, quadrature decoding, stable room selection and physical/simulated mode. Electrical reads are mixed with reusable filtering. |
| controls/physical | Orchestrates polling, gesture timers, captured routes, retry of release admission, selected Custom Action, feedback, sleep and reboot gestures. Reaches through routing to adapters. |
| display/oled | Bus setup, SH1106 writes, glyph rendering, pending text, refresh and acknowledgement timing. A useful single output boundary. |
| devices/device_types, device_adapters | Capability table and enabled flags, resolution, prepared map, readiness, execution, maintenance, cancellation and close. Combines pure routing with live session coordination. |
| devices/denon | Persistent receiver connection, command mapping, adaptive pacing, send and status drain. Also manages connection progress and metrics. |
| devices/roku | ECP specialization, request owner, persistent HTTP instance, separate volume and button holds, braking and defensive releases. |
| devices/lg_webos, lg_webos_pairing | Registration, prepared payloads, control/pointer setup, IDs, reply tracking, retention, recovery, trust, OLED warning and pairing/verification. Pairing is a separate file with intimate access to the same session. |
| net/http_transport, wake_on_lan | HTTP request construction, synchronous and resumable paths, status/body handling, persistent reuse and deadlines. Wake builds and broadcasts a magic packet. |
| net/tcp, tls, websocket | Connector, send helper, proxy instrumentation and pacing, TLS progress, upgrade, framing, masking, partial writes and receive progress. Extensive platform plumbing. |
| net/failure_diagnostics | Captures primary error and optional radio/socket/native evidence, associates recovery with earlier failures. |
| net/web, web_diag | Listener and client progression, static files, API routing, clock, configuration activation side effects, pairing, remote and downloads. Companion tracks request/send phases. Management is an application entry point despite its net location. |
| www/index.html, remote.html | Editor with client validation, revisioned save, clock and pairing UI, plus Test Remote using configuration and action API. Browser validation duplicates part of server policy (index lines 1100, 1237–1293). |
| system/clock, sleep_manager | Uptime/ticks and UTC mapping, inactivity, wake and experimental power behavior. OS time and controller sleep are separate Linux decisions. |
| system/logger, diagnostic_catalog, diagnostic_renderer, flight_recorder | Event routing, permanent definitions and parameter layouts, deferred presentation, bounded history, providers and rotated snapshots. Four files largely serve one reporting path. |
| system/perf, memory_monitor | Timing aggregates, heap/GC sampling and exit evidence. Retain meaningful latency and resource signals. |

Empty package markers, data, certificates, recipes, experiments and tests are outside the executable module count. Neither actions_dq nor legacy/device_config is reached by the production imports. Maintaining two similar queue bodies would obscure which behavior is authoritative.

## Dependencies and initialization

Selected **actual imports**, arrow from importer to dependency. Grouped lines omit common logging edges. Indentation does not imply transitive imports.

```text
code -> net.tcp, boot_history, main
main -> web, physical, switches, selectors, oled, actions, device_config,
        device_adapters, denon, http_transport, failure_diagnostics, system services
web -> web_diag, tcp, physical, oled, actions, device_config, device_types, device_adapters
physical -> buttons, encoders, switches, selectors, pins, actions, device_config,
            device_adapters, oled, sleep_manager, flight_recorder
actions -> device_config, device_types, device_adapters, oled
device_config -> device_types, device_adapters
device_adapters -> device_types, denon, roku, lg_webos, http_transport, wake_on_lan
```

```text
roku -> http_transport -> tcp, failure_diagnostics
denon -> tcp, failure_diagnostics
lg_webos -> lg_webos_pairing, oled, device_types, tcp, websocket, failure_diagnostics
websocket -> tcp, tls, failure_diagnostics
tls -> tcp
failure_diagnostics -> logger, diagnostic_catalog, (local import) tcp
logger -> clock, diagnostic_catalog, diagnostic_renderer, flight_recorder
flight_recorder -> clock, diagnostic_catalog, diagnostic_renderer
diagnostic_renderer -> clock, diagnostic_catalog
sleep_manager -> (local import) oled
```

Static AST inspection of the 32 active Python modules under clonker found 101 distinct direct module-level internal import pairs, topologically sortable. Including local imports gives 104 pairs and a self-cycle. In lg_webos:2004–2033 four functions import their own module and pass it to pairing. The real reverse dependency is invisible to a normal import diagram. Pairing:124–187,196–225,285–338 reads adapter._pending and _setup, passes mutable _stats and calls private setup, registration and close helpers. Keep pairing within the LG session boundary. A second public transport interface for pairing would add little.

Other hidden contracts:

- main:72–74 assigns flags in http_transport, denon and memory_monitor at import. main:356–385 registers callbacks through device_adapters.roku/denon/lg_webos. The recorder thus depends on live service lifetimes without importing those services.
- device_adapters:426 invokes roku._request even for generic Roku HTTP. lg_webos:1705 writes control activity from pointer activity. actions:307–313 knows about LG ownership separately from the Roku check in device_adapters:271. Provide one readiness/ownership answer per session.
- device_config:689–700 copies public data but :746–781 returns mutable internal references by convention. Prepared routing and those references must belong to the same configuration. Publish one read-only snapshot with its revision and routes.
- The apparent low-level imports include board/busio in oled, reached even from LG, and radio checks scattered through HTTP, LG, Denon and web. Deferred board access in switches:75, SSL in lg_webos:548 and reset imports in physical:311 do not make the full graph hardware independent.

**Creation order.** firmware/boot.py:9–19 selects filesystem ownership. firmware/code.py:14–22 loads TCP before boot history and main. Import already allocates action slots/order/free mask (actions:42–54), web receive storage (web:90), Denon RX buffer (:57), Roku persistent connection object (:695), clock origin, recorder boot ID and parallel arrays (system/flight_recorder:12–29). This does not imply open connections. Pools and sockets are acquired later, e.g. denon:310 and http_transport:206–210. Module globals also retain gesture maps, toggle histories, current config, adapter cache, pending replies, pairing secrets, TLS context and diagnostic counters across calls.

main:267–385 loads routes before physical initialization, initializes sleep monitoring and optional display and registers providers. The loop (:388–651) services physical/web at nominal 1 ms and actions at 2 ms, with additional work and sleep. CONFIG starts the listener with five-second retry, RUN stops it. Adapter polling continues without queued work while awake. Exit closes listener, adapters and display. Optional initialization catches cannot recover a missing hardware module at import.

**Historical limit.** 004 reports four MI1 early-TCP passes, failures with other import/allocation changes and unresolved persistent failures. Neither causation nor a Linux initialization recipe follows. Preserve explicit ownership and cleanup. Retire import ordering as a resource-tuning tool.

## The Dumb Queue contract

**Verified** in actions:42–79,118–313,322–543,545–617 and devices/device_adapters:79–162,271–272,317–525.

- Dispatch validates intent and delay, rejects unknown IDs and overflow, and distinguishes admission from configuration. Fundamental and custom work carries room and ID for later lookup. A captured hold carries its resolved target. Blank or missing ordinary destinations can yield a logged no-op. Missing required custom destinations fail. Wake-on-LAN needs a MAC, no command endpoint.
- Scan in admission order, skip future deadlines, finish at most one command a pass. A due but unready or pending type blocks subsequent work of that type for the pass. Other types can progress. Preserve task identity across continuations and cancel ownership before reuse. A wait alone holds no device lock.
- Resolve toggle direction at execution, initially ON per room and action. Flip only after acceptance. A later failure cannot establish the inverse. Keep admission, pending, accepted, protocol reply, verified observation, no-op, cancelled, failed and delivery unknown distinguishable. For example, a successful TCP write is evidence of transmission from the client. Another remote can change actual mute state.
- A Custom Action advances the same task after acceptance, sets a monotonic deadline from that point and moves to the tail even for zero wait. No sleeping inside the dispatcher. Continue key releases, reply drains, timeout and idle maintenance when depth reaches zero.
- An execution exception or returned LG maintenance error triggers best-effort global cancellation and discard without replay. Raised Roku/Denon maintenance errors take main's logging path (main:458–474). An exception early in device_adapters.poll can also skip later adapters on that pass. Cancellation covers Roku requests/holds, LG setup and Denon connect. It cannot retract transmitted bytes.

**Proposal.** Keep dispatch and the Dumb Queue in one file with separate functions. Use a small bounded ordered collection and stable operation identities. Start comparisons at 16 slots, expose full/oldest age/rejection and measure detent bursts and release latency before resizing. Avoid silent eviction, unbounded waiting producers, slot bitmaps and a separate timer heap until justified. A release waiting for admission must survive saturation and gate a new press. A dedicated safety path must still respect any in-flight down.

| Scope | Benefit | Cost and recommendation |
|---|---|---|
| Device type | Matches existing barriers and singleton sessions | Two independent TVs can stall each other. Use as parity control. |
| Logical endpoint | One ordering domain per equipment identity across rooms and protocols | Requires explicit alias rules. Prefer for a measured isolation trial. Group Denon host across applicable HTTP/TCP routes and LG control plus pointer. Avoid merging unrelated services solely by IP. |
| Connection | Natural single writer, reader and teardown owner | Too narrow for cross-socket ordering. Use inside a session. Invalidate dependent pointer work when control fails. |

Keep global discard until an owner-approved comparison. Candidate alternative: fail the affected operation, its remaining recipe even across targets, and work dependent on the failed session. Preserve independent work and release obligations. Fence stale completions by operation and configuration generation. Stop all ordinary execution on lost routing integrity. Test same-equipment aliases, two independent same-type rooms and one recipe crossing both. Narrower cancellation changes what can still happen after a visible failure.

## Representative traces

These are source walkthroughs, not observed runs. Proposed changes are marked separately.

### 1. Volume encoder rotation

controls/encoders:124–161 counts signed phases, clears invalid jumps and emits detents. physical:890–925 shows or refreshes direction and dispatches each step for the selected room. actions:448–457 supplies enqueue time, avoiding acceleration from queue drainage. For a Denon volume-up mapping, device_adapters resolves the matching GET to MVUP over persistent TCP port 23. denon:519–565,615–684 schedules spacing after send, normally 50 ms, down to 25 ms quadratically for same-direction input below 80 ms. Reversal restores normal spacing. Drain receiver status independently.

A Roku room instead starts a volume keydown, extends matching movement, releases before reversal and brakes after **fixed 100 ms** idle with a 2 s safety cap (roku:365–485). An extended hold need not produce another wire request. Neither display direction nor elapsed braking proves the resulting volume.

### 2. Roku navigation hold and release

controls/buttons:75–110 and physical:464–636,855–887 debounce press at 30 ms and hold-button release at 10 ms. For a mapped Up, dispatch the initial tap immediately on debounced press (POST /keypress/Up). A short release adds nothing. If still pending at 250 ms, enqueue /keydown/Up. Process release before threshold evaluation when both become visible together. The same press-first rule covers all arrows and both skips. Unsupported native holds fall back to one generic press.

A room switch leaves the original target attached to /keyup/Up. Retry failed admission before another press. Once the adapter owns the release, its maintenance retries failures after 500 ms and 2 s, records abandonment on third failure and enforces a 30 s button cap (roku:581–655). These defensive keyups are distinct from replaying a tap. Local abandonment leaves equipment state unknown.

### 3. LG Picture Cycle

The action dial selects within the room and push dispatches the ID (physical:402–458,768–804). Browser dispatch can start the same recipe. In /recipes/david-lg-webos-starter.json:140–199 the Den sequence is launch com.webos.app.quicksettings → 750 ms → DOWN → 250 → DOWN → 250 → ENTER → 500 → RIGHT → 750 → BACK → 250 → BACK. Each arrow here represents sequence progression, including a return to the queue tail. A due Home can run during a wait. The menu may consequently be elsewhere when the sequence resumes.

lg_webos:1522–1753,1753–1927 establishes registered control on demand, sends SSAP launch with an ID, tracks replies, drains outstanding requests before pointer discovery, validates the returned socket path and uses the second connection for buttons. A pending setup retains its owner. Late errors still matter after step acceptance. Final acceptance proves neither menu position nor picture mode. The Sunroom MENU-based sequence in 003 is a different mapping. Keep waits and buttons in configuration.

### 4. Configuration save and activation

**Current.** device_config:36–71,397–580 defines v5 with one to three rooms in fixed slots, three typed device slots per room, complete fundamental mappings including separate toggle directions and custom IDs with 1–16 steps, waits 0–60000 ms and zero final wait. Validate targets and command kinds server-side. Enabled generic HTTP, Denon, Roku and LG differ from disabled Apple TV and Fire TV entries (device_types:33–84). The editor helps author a candidate. Pairing yields a temporary key for explicit save, never implicit activation.

web:696–744 extracts revision. device_config.save:885–953 checks path and revision, validates, compares primary with active data, skips equivalent content, prepares cache, replaces with backup, retires sessions, publishes routes and updates current data. Only a changed save then clears physical captures, pending releases and selection, cancels queue work, resets toggle directions and shows CONFIG SAVED. Losing the browser response cannot undo the save.

**Important gap.** device_adapters.activate:224–242 tolerates close failure. roku.close:512–526 attempts final synchronous keyups and resets both records in finally. physical.configuration_changed:226–241 drops pending admissions. Later actions.clear calls cancel_active, which can mark only surviving holds (roku:220–229). A failed final up can therefore lose retry ownership. This is a source-derived risk, without evidence of occurrence on equipment.

**Proposed transition using the approved [storage design](../../docs/PLATFORM.md).**

1. Serialize saves. Check expected revision and disk consistency, validate and prepare a complete candidate without touching live sessions. Reject stale, invalid and unchanged work without resetting runtime. Keep editor conveniences subordinate to server checks.
2. For a change, pause new ordinary admission and starts, continue servicing replies and releases, and retain old identities. Bound in-flight work and record uncertain effects. Offload durable I/O so a slow sync cannot disable safety timers. Keep one writer and detect external edits before replacement.
3. Caller validates content. clonker/system/storage.py preserves a durable last-known-good backup, writes a same-directory temporary, flushes and fsyncs it, atomically replaces the destination and fsyncs the containing directory before success. Clean up temporaries and propagate errors. Never promote a corrupt primary to good backup.
4. On definitive pre-replace failure retain old routing and queued work, recheck deadlines and report failure. A failed directory sync after replace leaves durability uncertain. Withhold success, inhibit conflicting saves and reconcile disk and active revision before resuming. A lost HTTP reply calls for revision refresh.
5. After durable success cancel old ordinary work and recipe waits, keep original-target release records outside that cancellation, drain or bound final keyups before retiring their connections, record unresolved releases and inhibit conflicting downs. Publish prepared routes and active revision together in one scheduler turn, reset gestures, selection and predictions, then reopen admission. Ignore old completions for new state while retaining diagnostic evidence. If publication fails, enter recovery from validated disk with dispatch disabled. Never route old work through the new map.

An alternative is to reject changed saves during active holds. It is simpler but can block repair when equipment disappears. Owner review should decide whether activation may proceed with an explicitly unresolved release.

### 5. Network failure and recovery

For an LG runtime write that returns all bytes after deadline, capture phase, role, elapsed time and bytes before cleanup. Treat effect as unknown. actions:545–597 abandons queued work on execution failure or asynchronous LG failure. No rewind of accepted toggles. Distinguish this from failure before a command write, when bounded setup recovery can be safe.

**Proposed Linux path.** On disconnect invalidate affected connections, retire pointer before control, bound recovery attempts with backoff and preserve pending safety releases. Let Linux recover link, address and route. Avoid accumulating stale button presses offline. Re-establish sessions lazily on fresh intent, register again and rediscover pointer. Restore CONFIG availability independently. Never reconnect and resend an uncertain command automatically, including after a process restart. A cancelled coroutine or timed-out worker supplies no proof that its write stopped.

## Transfer decisions for review

| Classification | Scope |
|---|---|
| Preserve | Shared dispatch interfaces, room mappings, eligibility and tail rotation, bounded admission, press-first arrows and skips, captured releases, fixed Roku braking, matching Denon TCP Custom Actions, integrated CONFIG, Flight Recorder and remote retrieval, durable storage requirements and evidence levels. |
| Reimplement | Electrical input and display with Linux drivers, explicit session lifetimes, scheduling deadlines, validated activation, pairing, transport progress, structured diagnostics and shutdown. |
| Retire | Pico USB write ownership, early-import tuning, manual heap/stack sizing, routine forced GC, duplicate queue and legacy schema implementations, custom protocol framing where libraries qualify, supervisor reset machinery. |
| Reconsider | Queue size and polling, preallocation, session caching, fairness and failure scope, numeric catalog, idle power policy and any shared WSS throttle. Require measurements before retaining complexity. |

**Discrepancies to keep visible.** Original /docs/ARCHITECTURE.md:1002–1008 and actions_dq:42–44 suggest 128 entries. main imports actions with 16. Original architecture:1494–1498 describes adaptive braking. roku:31,419–426 selects fixed and the owner rejected adaptive for the baseline. The adaptive comparison in 002 is historical. The single-room description in /recipes/README.md:23–29 conflicts with the two rooms in david-lg-webos-starter.json. Verify fixtures before importing. The simplified 20000 architecture diagram omits maintenance, management and feedback paths. It does not establish an implementation. Treat matching custom Denon TCP and press-first skips as intentional per 003/005. The reference's synchronous generic HTTP path and best-effort backup replacement do not satisfy the new nonblocking default and explicit Linux durability requirements on their own.

## Minimal Linux proposal

Start with one application and a few explicitly owned objects. A file need not imply a class, thread or public interface.

```text
clonker/
  main.py             compose, supervise tasks, coordinate activation and stop
  controls.py         filter samples, gestures, selection, release admission
  hardware.py         optional GPIO source and SH1106 output
  actions.py          shared dispatch, Dumb Queue, sequences, outcomes and predictions
  config.py           schema, revision, prepared room routes and active snapshot
  web.py              integrated CONFIG listener, editor assets, remote and downloads
  devices/
    denon.py          receiver mapping, connection, pacing and drain
    roku.py           ECP mapping, holds and release deadlines
    lg.py             pairing, registration, control and pointer session
    generic.py        HTTP command execution and wake datagram
  system/
    storage.py        approved durable file operations
    diagnostics.py    Flight Recorder, structured events and snapshots
```

Dependency direction: main constructs and connects everything. Hardware or simulated samples feed controls, controls and web call the same dispatch function, actions consults prepared config and invokes supplied session operations. Config can use pure capability tables supplied at composition. Devices depend on libraries and diagnostics, never on actions, web or GPIO. Pass the shared HTTP client to Roku and generic operations. Keep device matching rules beside each adapter. Web requests save through main's coordinator, which invokes config and storage. Return feedback through a supplied function to display or test recorder. Diagnostics consumes snapshots registered at startup. No service locator, event bus, plugin system or separate routing framework is needed.

**Simulation.** Supply timestamped raw A/B and contact levels through the same decoder as hardware. Exercise bounce, invalid quadrature, ambiguous selector contacts (retain last unique room after 50 ms stability), unassigned positions, wrapped selection and release-before-threshold. A separate direct room/action call from Test Remote or tests skips decoding. It cannot certify hold timing. Load hardware libraries only when constructing hardware. A recording display can check immediate volume, admission-based power/custom and acceptance-based mute feedback independently of verified equipment state. Do not conflate guarded equipment power with OS shutdown.

### Transport replacements

- Trial a mature asynchronous HTTP client/server such as aiohttp and either its WebSocket client or websockets. Evaluate one stack first. Require literal paths/query, empty-body GET/POST compatibility, bounded response consumption, status checks, timeout and connection retirement. Disable redirects and automatic resend, especially stale pooled GET retries since a GET can change volume. Reject a client mode that cannot demonstrate one effect per attempt. Test with a recording peer before reuse. Keep Roku custom HTTP free of physical hold semantics.
- Use Python socket/asyncio streams for Denon and UDP sockets for wake. Keep command selection, carriage-return termination, pacing, status drain and idle policy in the adapter. Linux handles TCP flow control and readiness. Stream drain cannot establish remote execution or exact wire byte count.
- Use ssl/OpenSSL and library upgrade, masking, control frames, fragmentation and close. LG retains request correlation, pairing exclusion, discovery-host checks, registration, pointer retention and deadlines. Preserve WS 3000 versus WSS 3001 with no silent downgrade. lg_webos:543–568 loads a CA and disables hostname checking. Qualify TV identity and certificate policy explicitly before transferring that exception. Exclude keys from logs.
- Wrap only demonstrated gaps such as phase timing, uncertainty classification or a tested no-replay policy shared by multiple consumers. Avoid a replacement TCPProxy, generic retry decorator or custom TLS engine. Expose unknown byte counts honestly. Test whether library diagnostics suffice before adding instrumentation.

### Execution model

| Candidate | Responsiveness, ordering and cancellation | Cost and testability |
|---|---|---|
| Cooperative polling | Closest parity. One slow call delays every release. Explicit state machines make waits and ordering inspectable. | Easy clock simulation, frequent wakeups and duplicated I/O progression. A selector with nearest deadline reduces idle work but requires custom integration. |
| asyncio | Single mutable-state owner, readiness and monotonic timers, independent maintenance. Awaiting entire commands in the scheduler would still block eligible work. | Broad client support, cancellation and task lifetime require discipline. Test pure eligibility separately from loop timing. |
| Threads | Blocking libraries can progress independently. Per-device workers need ordered mailboxes and synchronized activation. Cancelling a future cannot interrupt an arbitrary write. | More stacks, races and less reproducible tests. Useful for a proven blocking dependency. |
| Hybrid | One scheduler plus bounded worker for fsync or measured blocking hardware. Return results to owner, never let worker mutate live routing. | Keeps stalls off input path at cost of shutdown coordination and late completion handling. |
| Multiple processes | Stronger crash isolation for a troublesome driver or management workload. Requires IPC, restart coordination and explicit duplicate suppression. | Extra memory, serialization, wakeups and failure cases. Little current evidence for splitting the integrated application. |

**Recommend testing asyncio with one queue owner and limited blocking offload first.** Keep eligibility a deterministic function of clock, queue and session readiness. Wake on input, completion or nearest deadline. Start bounded operations, leave pending work owned, process one terminal command per scheduling turn and yield between turns. Run maintenance independently of admissions. Centralize completion order and discard stale callbacks. Per-adapter blocking experiments may use one bounded worker with real I/O timeouts and exclusive session ownership. Do not allow a timed-out worker and replacement to send concurrently.

**Hypothesis.** Fewer idle wakeups may reduce CPU and battery demand. Radio activity, keepalives and the power pack may dominate. Compare polling and readiness under identical idle and mixed traces using wakeups, CPU, RSS/PSS, descriptors, queue age, p95/p99 and worst input delay, release lateness and eventual battery-side current. A long event-loop stall or unreliable library cancellation would favor a worker for that dependency. No performance winner has been measured.

### Diagnostics and lifecycle

system/logger:30–52, flight_recorder:12–46,163–186,205–272 and net/failure_diagnostics:215–408 justify more than console logging. Preserve 64-event history and three rotated backups as comparison points, provider snapshots and CONFIG download. physical:265–315 ties Pico capture to reboot. [080](080_MAPPING.md) retires the proposed Linux physical trigger.

Use standard logging with structured fields, a bounded in-memory deque and a separate retained first-failure record. Record boot and application run IDs, monotonic timestamps and optional wall time, input origin, room, config revision, task/step, session/role, protocol request ID, phase, budget, bytes known, exception/errno and outcome. Link cleanup and recovery to the original event. Capture before optional probes and prevent probe failure or history wrap from replacing it. Bound field sizes, redact private configuration and keys, and stream a consistent snapshot without blocking release service. Test slow clients and provider exceptions.

Permanent numeric IDs support compact storage and existing decoders but require allocation discipline. Module-specific tables localize edits yet risk collisions and inconsistent rendering. Prefer stable namespaced event names and a versioned export with fields beside producers. Keep a numeric mapping only for demonstrated compatibility. Drop packed arrays and central formatting machinery unless measurements justify them. Send selected summaries to the volatile systemd journal for service correlation. RAM and journal can disappear on power loss. Use deliberate bounded durable exports for evidence that must survive restart, with retention and CONFIG access policy agreed first.

- **Start:** create recorder, validate primary then backups, prepare routes, construct lazy sessions, register providers and start optional peripherals and integrated management according to CONFIG. device_config:647–672 loads .bak then .bak.old without repairing primary. save:885–925 rereads primary, so ordinary save may fail after fallback. Provide explicit validated restoration preserving the good copy. If all fail, propose CONFIG-only repair with ordinary dispatch disabled instead of a restart loop. Retain SSH recovery if the mode input fails. Do not silently expose management in RUN.
- **Operate:** preserve service with absent OLED or GPIO, distinguish disconnected network from invalid configuration, limit pairing to one session and discard temporary keys on expiry/cancel. Linux owns Wi-Fi association, DHCP, clock synchronization and filesystem policy. The app owns connection health, retries, mode changes and readiness. Do not restart Linux to repair a socket.
- **Stop/restart:** on termination close admission and listener, bound outstanding save completion, stop sequences, attempt releases against original targets, close pointer before control and other sessions, capture diagnostics and release GPIO/display. Record unresolved effects. Restart with fresh owners, validated disk and no command replay. Later systemd supervision can supply stop deadlines, restart-on-failure with rate limits and journal capture. A physical power cut bypasses cleanup. Neither systemd nor atomic replacement guarantees a final keyup.

## Incremental qualification after separate authorization

1. Follow 003/004 with standalone LG WSS and WS controls. Compare cold/warm and early/delayed starts. Record peer timestamps and heartbeat. Historical signatures are distinct: roughly ten-second 59/59 ENTER stall, GH22C rapid discovery write EINVAL and GH23A pointer TLS-wrap MemoryError. Local TLS success resolves none.
2. Qualify HTTP, Denon, Roku and wake independently with recording peers. Inject split replies, stale keepalive, lost response after receipt, mismatched IDs and closure during writes. Require no duplicate effect and bounded resource recovery. Then mix LG, Denon pacing and Roku holds under load before choosing libraries.
3. Establish the dispatcher with fake time and recording sessions. Replay firmware/tests/system/test_dumb_queue.py scenarios, compare type and endpoint policies, saturate admission, interleave zero/positive waits and inject late errors. Assert stable ownership, toggle direction and cancellation scope.
4. Integrate CONFIG and storage using disposable files. Fail backup, write, fsync, replace, directory sync and publication separately. Restart at boundaries. Test fallback, read-only media, stale revisions, unchanged saves, lost response, active holds and sleeping recipes. Require one coherent revision, no redirected release and no old recipe continuation.
5. Run both simulation levels, compare browser and physical intents, test recording display, slow downloads, recorder wrap, optional failures and shutdown during pending operations. Use firmware/tests/system/test_app_driver.py as a scenario reference. Progress to separately approved bench inputs, equipment, power and battery work only after simulation.
6. Review measurements against the reference before changing defaults. Keep physical equipment observations separate from simulated acceptance and Linux platform evidence.

## Owner decisions in order of consequence

1. Should a failed device cancel independent rooms? Approve an endpoint identity rule and comparison against existing global discard before narrowing scope.
2. Should saves defer during holds or allow bounded cleanup with visible unresolved releases? What recovery access is acceptable with no valid file or selector?
3. Which LG identity checks and library retry guarantees are required for equipment trials? What observations may the UI label verified?
4. Authorize an execution-model comparison and choose latency, capacity and power targets from measurements. Decide whether numeric export compatibility, durable retention and capture without reboot are required.

## Audit method and limits

Read project instructions, checkpoint, architecture, investigations 002–005 and platform/storage material. Compared Git revisions and tracked trees, parsed Python source with ast, inspected internal imports and used graphlib topological sorting on the production package excluding markers, legacy and alternate queue. Reviewed selected definitions, callers, global assignments, editor/remote handlers, recipe and documentation against the paths above. Diagrams omit external libraries and selected secondary edges. Import analysis cannot establish runtime timing, callback ordering or equipment effects.

Validation was static, including report link and whitespace checks and review of the one-file change. No application imports, tests, dependency installations, deployments, hardware interaction or live equipment trials. All proposed experiments and architectural choices remain subject to owner review.
