# Application architecture decision

**Status:** Accepted direction for Clonker 20000 including Chapter 7 owner decisions. See [current architecture](../../docs/ARCHITECTURE.md) for implementation status.

This record governs where it differs from [Assignment 006](../investigations/006_COMPARATIVE_ARCHITECTURE.md). That independent investigation remains the source for traces, risks and proposed experiments. Its proposed file tree and experiment order are illustrative. Below, **Decision** records required behavior or responsibility, **Preference** guides tradeoffs, and **Open** marks choices still to make. Examples do not commit the project to an implementation.

## 5.1.01 — LG pairing ownership

**Decision.** Pairing belongs to the LG adapter. Registration, credentials and connection state are closely related. The separate, tightly coupled pairing file in Clonker 10000 was intentional and reflected CircuitPython dependency constraints.

**Implementation.** Share registration in one LG module. The CONFIG
visit owns the expiring browser handoff and cancels the adapter task.
No second credential store or cross-visit pairing state.

## 5.1.02 — Main application responsibilities

**Decision.** Main composes the application, coordinates work and manages lifecycle. Each subsystem handles its own processing, instrumentation and resources, including cleanup. This keeps startup, normal operation and shutdown readable.

**Preference.** Favor clear boundaries. Require measurements before making performance exceptions.

**Decision.** Use a single application asyncio loop. Keep short decisions synchronous and selectively isolate slow synchronous operations. Keep a dedicated networking thread as a contingency for measured interference. Maintain one production execution architecture. Native socket mode and choice of wakeup are separate. Keep potentially blocking native calls off the loop.

For plain TCP Session use [Readiness](../../docs/NETWORKING_API.md#readiness) when asyncio coordination is needed. The future Linux application uses nonblocking I/O. Select EVENT by default at initialization or POLL for engineering and troubleshooting. The [Pi comparison](../investigations/023_PI_QUALIFICATION_DENON_ASYNCIO.md#interpretation) favors EVENT for idle CPU and callback cost, though POLL used less burst CPU and had a smaller worst observed exchange time. Both mechanisms schedule the same Session without duplicating transport logic. Keep standalone operation independent of asyncio, including native blocking and timeout investigations. No runtime switching, editor controls or additional abstraction layer. One owner disarms before every mutation and retains bounded service turns, absolute timers and independent idle receive maintenance. Keep device policy in adapters. A dedicated Session-based HTTP batch may use this helper. Ordinary HTTP, TLS and WebSocket libraries retain their own loop integration.

## 5.1.03 — Device routing

**Decision.** The dispatcher determines **when** work is eligible. The router determines **where** the configured operation goes. The adapter determines **how** to perform it. Keep device knowledge out of generic scheduling.

**Preference.** Make routing visible without burdening it with protocol handling, session lifecycle or unrelated coordination. The original device_adapters.py spans several of these concerns.

**Open.** Routing may have its own module, for example device_router.py. Neither direct session calls as sketched in 006 nor a separate routing framework is required.

## 5.1.04 — Configuration data ownership and access

**Decision.** Maintain one authoritative validated active configuration. Parse, validate and prepare at controlled boundaries such as load and save. Provide efficient read-only access during command execution without repeated normalization, validation or needless copies. Routes must agree with active data. Keep live connections, gesture state and toggle predictions separate.

**Initial Linux implementation and qualification.** Preserve the Clonker 10000 v5 JSON format wherever practical. Start with a fixed configuration loaded at startup without requiring the HTML editor. Validate, normalize and prepare it during initialization. Efficient helper functions and immutable runtime structures optimized for Python are welcome. Verify startup with existing JSON files and confirm routine control events use the prepared data without repeating that work.

An unchanged save must leave active work and sessions alone. A changed save must preserve configuration integrity and cleanup for the original destinations. Never reinterpret old work using new routes. Persistence and activation can fail independently.

**Open.** Representation, delivery, publication and activation sequence. The revisioned snapshot and detailed transition in 006 are candidates. See 5.1.09 for durability.

## 5.1.05 — Administrative web subsystem

**Decision.** Keep integrated administration with the HTTP listener controlled by CONFIG and unavailable in RUN. Web handlers delegate validation and saving to configuration services, commands to shared dispatch, pairing to LG and diagnostic retrieval to application diagnostics. This keeps browser and physical operation consistent.

**Preference.** Use mature HTTP server facilities where appropriate. Avoid splitting files or creating a separate process solely for architectural symmetry.

**Implementation.** [admin_web.py](../../clonker/admin_web.py) owns one aiohttp runner per CONFIG visit. See [inbound HTTP](../../docs/NETWORKING_API.md#configuration-http).

## 5.1.06 — Functional subsystem organization

**Decision.** Group code by function. Preserve centralized pin assignments, dedicated control implementations and a coordinating physical-control component. Simulation should let developers exercise control behavior independently of installed hardware.

**Preference.** Retain recognizable boundaries such as controls/ and display/. Decline the combined hardware.py in 006. GPIO input and OLED output have different responsibilities, and fewer files is no measure of success.

**Physical mode (approved design).** The CONFIG/RUN switch controls management
access. A stable unassigned room inhibits new equipment commands while
preserving releases and ongoing work. Prefer libgpiod Python v2 subject
to platform verification. Share acquisition and decoding with the
[standalone monitor](../investigations/080_MAPPING.md#standalone-control-monitor).
Keep simulation independent of hardware dependencies. Direct action tests alone cannot qualify physical gesture timing.

### Physical integration decisions

David and ChatGPT approved the [integration review](../investigations/096_ANATOMY.md).

* Select simulated or physical input explicitly, retaining simulation as
  the default. In physical operation only the verified switch can request
  CONFIG. Keep one acquisition owner through graph replacements. Admit
  only against a settled assigned position. End gesture demand through
  its original Controls owner independently of gates and publication.
* Keep one grouped GPIO request for ordering and selector verification.
  Isolate only demonstrably local faults. Inhibit more widely wherever
  history or targeting is uncertain. Require indefinite automatic recovery
  with capped backoff for production. Selective v2 line reconfiguration
  remains a hypothesis requiring Pi verification.
* After acquisition loss that compromises selection, require deliberate
  Custom selection before physical Run. A fresh decoded scroll to a choice
  suffices, including wrap with one choice. Ordinary imperfect detents
  alone never set this interlock. Reject Fundamental ID collisions locally.
* One [OLED worker](../../docs/ARCHITECTURE.md#independent-oled) spans graphs. New intent owns ordinary foreground
  feedback. Associate tickets with their graph and originating room, suppress
  stale results and never let delayed promotion take focus. Protect the latest
  incomplete execution or cleanup alert across room and graph changes, with
  original labels and four seconds from presentation. New important alerts
  may replace it. Preserve acceptance, uncertainty and skipped counts
  separately. D42 remains presentation only. Final wording and integrated
  timing await feedback qualification.

## 5.1.07 — Dumb Queue

**Decision.** Keep the Dumb Queue as a bounded command buffer for an input-driven remote. Equipment owns its actual state. Retain only necessary operational state. Admission, command acceptance and verified equipment change are distinct. A predicted toggle direction is useful even when the actual setting is unknown.

Preserve the [dispatch baseline and regression scenarios](../investigations/002_APPLICATION_ARCHITECTURE.md) and [device behavior](../../docs/PROTOCOLS.md).

- Permit independent commands during Custom Actions. Advance steps in sequence after acceptance, time waits from acceptance and return continuations to the tail even for zero wait. A waiting recipe does not reserve equipment.
- Order work where correctness requires it, inside the relevant operation or adapter. Avoid strict global ordering and blanket endpoint serialization. Neither original type barriers nor the endpoint isolation trial in 006 establishes a universal ordering rule.
- Preserve press-first arrows and skips, release to the captured target across room changes, fixed 100 ms Roku volume braking and persistent Denon TCP reuse for matching Custom Actions. Denon defaults to unpaced transmission. Retain input-based pacing as an adapter option. Continue servicing releases and replies even with an empty buffer.
- Apply [bounded recovery](#progressive-recovery) to execution failures. Cancelling pending work cannot undo a transmitted keydown. Preserve necessary release attempts through cancellation and configuration changes, and report unresolved effects. An unreachable device may never receive the release. Never automatically replay a command whose transmission outcome is uncertain.

**Dispatcher implementation and qualification.** Keep the Dumb Queue independent of configuration. Exercise these cases with synthetic controls first and repeat with physical controls during integration.

- Keep room selection, Custom Action scrolling and local OLED feedback independent of network execution. Measure input-to-feedback latency during rapid scrolling with idle, slow and unresponsive peers to verify that selection stays exceptionally responsive.
- Accept intentional no-op assignments as valid configuration. Exercise a whole no-op room (Fidget Mode) and verify local feedback without device queue entries, network traffic or error diagnostics attributable to those inputs.
- Switch rooms with a command outstanding and a key held. Verify that outstanding commands and required releases retain their original device targets while new actions use the newly selected room.

**Storage decision.** Bound admission before creating asynchronous tasks.
Use a dynamic CPython deque and a set of in-flight items under one
[limit](../../docs/ARCHITECTURE.md#dumb-queue). David observed that normal
occupancy rarely exceeded one entry. A simple scan suits that workload.
Preallocation would add slot bookkeeping and field reset obligations for
little expected benefit on Linux. The provisional 128 is a new defensive
ceiling. Revisit with realistic bursts, input age and release delays.

**Historical transfer.** Clonker 10000 [actions.py](https://github.com/djacobson/clonker-10000/blob/c908b67/firmware/clonker/actions.py)
uses 16 slots. The deleted actions_dq.py backed up the earlier dynamic
implementation. Older references to 128 describe that history.
See firmware/tests/TRANSPORT_FAILURE_LAB.md §27.2 and system/test_dumb_queue.py.

- DQ1–7 and DQ12 retain FIFO among eligible items, rejection, bypass,
  stable identity, tail continuation and repeated retirement. [Simulated dispatch](../investigations/035_ACTION_DISPATCHER.md)
  covers progress across owners, ordering
  barriers and acceptance-based waits. Carry original prepared commands
  through routing instead of looking up current room mappings again.
- DQ8–11 require dispatcher, router and synthetic control tests for captured
  holds, releases under overload and failure cleanup. Apply progressive
  recovery instead of assuming every error clears unrelated work.
- DQ13–16 transfer full occupancy, retirement and cancellation safety.
  Pending clear leaves active capacity charged. Verify actual owner shutdown
  during integration. Permanent slots, masks and recycled fields no longer apply.

**Release ownership.** [Normalized gestures](../../docs/ARCHITECTURE.md#normalized-button-gestures)
admit taps and downs through dispatch. Signal existing release debt directly
by down ticket. This preserves bounded admission while allowing the owner
to stop repetition at full occupancy. Owner maintenance keeps its deadlines
and retirement fences through global cancellation.

**Open.** Determine application outage triggers and handle changed saves
during unresolved holds before live configuration activation.

## 5.1.08 — Display subsystem

**Decision.** Offer simple status messages. The display owns OLED access, replacement, expiration and refresh. Preserve overwrite and timed messages where practical so stale feedback gives way to current input.

**Approved design.** A single independent worker serializes OLED access
and consumes the latest pending state. Start with a 100 ms minimum refresh
interval as an internal constant. Preserve visible intermediate choices
where possible during scrolling. Use the DE-002 room header, blank after
15 seconds idle and process the first command normally on wake.

**Preference.** Avoid notification hierarchies, presentation frameworks and unnecessary queues. There is no established significant OLED performance problem in Clonker 10000. Measure before optimizing.

**Implementation.** Graph-bound observers report feedback without exposing display hardware to Controls or Dispatcher.

## 5.1.09 — RUN and CONFIG performance

**Decision.** Benchmark command latency and responsiveness primarily in RUN with CONFIG disabled. CONFIG still needs reasonable physical response, but administrative work including changed saves may temporarily interrupt it. Both modes require safe cancellation, necessary cleanup and configuration integrity.

Preserve the [platform storage contract](../../docs/PLATFORM.md) for clonker/system/storage.py. The caller validates content. Preserve a durable last-known-good backup, write a same-directory temporary file, flush and fsync it, replace atomically and fsync the directory before reporting durable success. Clean up and propagate failures. Validate recovery from backup when the primary is damaged. A successful reboot alone cannot establish write integrity.

**Open.** Activation timing and recovery transitions, including access when no valid configuration remains. The background sync and staged handoff proposed in 006 are optional. Uninterrupted performance during saves alone does not justify that complexity.

## 5.1.10 — Configuration and UI compatibility

**Decision.** Adopt Clonker 10000 v5 JSON as the initial contract. Preserve Configuration Editor and Test Remote layout and behavior, Fundamental Action and Custom Action editing, recipe drop-down chooser, descriptions and existing recipes, management and pairing. Familiar workflows and existing configurations are part of the product.

**Preference.** Reuse HTML, CSS and JavaScript and preserve management API contracts wherever practical. Avoid schema churn and redesign. Keep platform settings separate from ordinary user configuration where appropriate.

**Open.** Target bidirectional compatibility for supported features. Verify actual file round trips, credentials, pairing and API behavior during implementation and qualification. Exercise existing files, actions and recipes, checking actual fixture contents given the starter recipe room-count discrepancy in 006. [Pi Safari import](../investigations/050_PI_SAFARI.md#editor-and-restart) verified one starter through activation. Full bidirectional compatibility remains open.

## 5.1.11 — Application diagnostics and metrics

**Decision.** Retain Flight Recorder, Failure Fingerprinting, CONFIG capture and retrieval, bounded history and meaningful application metrics. Capture primary failure context before cleanup or secondary errors obscure it. Subsystems define event meaning and useful measurements. Centralize common collection, retention and retrieval.

Keep permanent numeric message IDs alongside descriptive symbolic identifiers and consistent subsystem and severity naming. Provide an obvious catalog entry point with human-readable descriptions and useful comments. Stable IDs are an intentional engineering convention. Decline the 006 suggestion to retain numbers only for decoder compatibility.

**Owner prerequisite.** Establish and qualify production diagnostics before
qualifying integrated Picture Cycles launched by physical GPIO controls
and the Custom Action rotary encoder. A local pointer write establishes
transmission only. Record observed TV behavior separately. See the
[review scope](CHAPTER_ROADMAP.md#production-observability-and-physical-controls).

### Black Box decisions

The owner approved the following decisions after [073](../investigations/073_BLACK_BOX.md)
and [074](../investigations/074_VISIBILITY.md). See the [foundation](../investigations/075_FOUNDATION.md) and
[application history](../investigations/076_ACTION_HISTORY.md) for current
coverage and remaining work.

* **D36. Passive bounded RAM recorder.** Record continuously across RUN,
  CONFIG and graph changes. Start with 4,096 deque entries. Measure coverage
  for a long recipe and its lead-up. Retain immutable bounded scalar tuples
  with monotonic time, sequence and ID. Count losses and render later.
* **D37. Permanent numeric catalog.** Maintain one searchable index with
  symbols, module, severity, positional fields with units and descriptive
  templates. Preserve TCP 9001/9002 and HTTP 9101/9102. Retire entries in
  place and allocate fresh IDs for changed meanings.
* **D38. Action invocation correlation.** Carry a run-local invocation
  number from attempt through retirement with graph, captured action, step
  and transport identity. Distinguish queue delay, scheduled waits, lateness,
  execution, cleanup and skipped work. Separate physical observations from
  admission and transmission.
* **D39. Explicit component-reported failure capture.** Components report
  faults, uncertainty and unexpected abandonment. Keep inference out of
  the recorder. Fingerprint the primary fault before cleanup and attach
  recovery and terminal disposition separately. Preserve native evidence.
* **D40. Diagnostic providers and inexpensive runtime statistics.** Components
  own metrics. Combine history and named provider samples on demand.
  Timestamp later samples, isolate failures and render a capped text report
  off-loop with identity, clock context and loss counts.
* **D41. RAM-first retention and staged bounded SD persistence.** Pin the
  first incident per burst in RAM with progress and repeat counts. Keep
  manual snapshots separate. Exclude ordinary shutdown and intentional
  noops. Plan private, atomic, rate-limited rotation with bounded off-loop
  work. No routine SD stream. Set write limits, burst rules and acceptable
  loss before persistence.
* **D42. Secret handshake (revised in [080](../investigations/080_MAPPING.md)).**
  In physical CONFIG, controls/selectors.py recognizes stable room changes
  2 → 3 → 2 → 3 → 2 → 3 within ten seconds and emits a purpose-independent
  event. Its only application effect is a playful OLED message such as
  “DAVID SENT ME”. Normal selection and ongoing actions continue. Retire
  diagnostic activation entirely. No snapshot, persistence, access change,
  new endpoint or reboot. D44 remains independent.
* **D43. Existing SSH and Linux facilities.** Use tmux, existing mode
  signals in simulation, OS inspection and tunneling where useful. Defer additional
  signals, listeners and services.
* **D44. Direct CONFIG capture and retrieval.** Allow capture by POST
  and read-only retrieval of saved slots by GET during an active CONFIG
  visit under trusted LAN restrictions. No handshake or PIN required.
  Retain peer, Host and Origin checks. Require protected access outside
  that trust boundary. Exclude private configuration, addresses, payloads,
  keys and raw exceptions at source.
* **D45. OLED incomplete-action feedback.** Derive a short, nonblocking
  notice from the terminal recipe outcome. Choose its visual layout and
  timing during physical OLED evaluation. Identify the original room,
  accepted progress, delivery uncertainty and unattempted suffix as
  applicable. A local send cannot establish observed equipment behavior.
* **D46. Unified diagnostic event stream.** Emit each fact once regardless
  of console verbosity. Offer eligible tuples without waiting to a bounded
  console worker. Preserve occurrence times and separate console loss
  counts. Default to lifecycle and warnings with detailed successes opt-in.
* **D47. Performance isolation and measured qualification.** Keep formatting
  and blocking I/O off the control path. Qualify representative Pi workloads
  before integrated physical trials. Measure timing tails, CPU, RAM, coverage,
  drops and writes under stalled output and capture load. The 20 ms p99
  lateness and 100 ms gap flags prompt investigation only. Owner acceptance
  remains required.

## 5.1.12 — Transport and adapter migration

**Decision.** Review original implementations, tests and [engineering evidence](../investigations/004_PLATFORM_WORKAROUNDS.md) before replacement. Separate platform workarounds such as early imports from general practices such as deadlines and error classification, and from required device behavior such as Roku braking. Preserve useful connection management, timeout handling, recovery policies and diagnostic instrumentation.

Qualify transports individually alongside CircuitPython counterparts, then qualify individual adapters with equivalent functional and behavioral workloads. Reuse standalone tests wherever practical and retain standalone qualification throughout development. Compare recovery and uncertain outcomes as well as success. Establish sufficient transport and adapter evidence before building the application core.

**Preference.** Favor mature Linux and Python libraries and let their facilities shape one idiomatic implementation per transport. Start with non-blocking production I/O. Keep useful per-adapter blocking and non-blocking engineering options where inexpensive and separate from user settings. Avoid divergent implementations solely for historical comparisons. Reference-quality modules are welcome. A general networking framework is outside scope.

**Open.** Library choices, transport boundaries, library retry controls and detailed qualification order. The stacks suggested in 006 are examples. Local TLS success does not resolve remote LG WSS failures.

## HTTP ownership and scope

**Approved direction.** Optimize ordinary sequential and one-shot HTTP for reliable equipment control. Bound work, consume complete framed replies, reject malformed or unsupported exchanges and retire suspect connections. Detect unexpected input where practical. Document residual association risks when evaluating mature libraries. Exhaustive detection of peer violations is unnecessary. Select inbound HTTP independently for ordinary browser use of CONFIG and Test Remote while preserving responsiveness.

Prefer an explicit owner per endpoint. Compare constrained pooling where it simplifies lifecycle work. Share establishment, expiration, stale checks, replacement, deadlines, bounds and failure evidence among consumers of the same operation contract. Adapters choose eligibility, pacing and retention policy. Route new commands by the selected room. Keep outstanding operations and defensive releases with their captured targets. Reuse healthy connections opportunistically until ordinary idle expiration. A selector change alone requires neither teardown nor a room manager.

**Approved organization.** Ordinary operations and bounded batches have different contracts. Use separate modules (illustratively `http.py` and `http_pipeline.py`) and composition. Their underlying implementations may be independent. Reuse request and response definitions, validation, outcome terminology, diagnostic conventions and deadline mechanisms where semantics genuinely coincide. Do not require common connection management, parsing, cancellation or scheduling. Avoid a base class or shared module for symmetry alone. Unlike Session and NativeSession, these operations are not interchangeable implementations of one contract.

**Experimental direction.** HTTP Pipelining v1 admits only small fixed batches of adapter-approved independent requests with predictable small replies. Bound count and aggregate bytes, use one absolute deadline and cancel as a batch. Associate finals in order, preserve the completed prefix and separate uncertain delivery from unsent work. Never replay automatically. Retire the dedicated connection after each batch. Exclude streaming, dynamic admission, dependent commands and individual cancellation or deadlines.

**Open.** Library, interfaces, limits, framing subset and promotion remain undecided.

## Progressive recovery

Choose the least disruptive reliable recovery for a handheld controller. These are options of increasing scope, without mandatory stages, implementation classes or automatic triggers.

1. Retire and reconnect the affected stream.
2. Cancel affected work and reconcile device or endpoint resources.
3. Cancel disposable work and reset communications globally.
4. Restart the Clonker application process.
5. Reboot Linux only if ultimately justified.

Preserve unaffected devices where practical. Allow global reset when local repair is unreliable or disproportionately complex. Extraordinary failure need not preserve outstanding work. Fence conflicting communication until the former writer and owner are known to have stopped. Cancellation alone is insufficient. Bound cleanup, evidence collection and defensive device releases so none can indefinitely delay escalation. Preserve the last valid persistent configuration and never automatically replay uncertain commands. Study supervised process restart with systemd separately, including protection against restart loops.

### Learning from recovery

Record original failure severity separately from the recovery required. Use efficient bounded routine events with stable numeric IDs, original operation and target, connection and configuration generations, primary evidence before cleanup and separate secondary failures. Record attempts, duration, escalation reasons, outcomes, evidence of restored service and remaining uncertainty. Rich observability does not require continuous verbose logs.

Correlate recurring signatures so engineers can investigate, for example, replacing a recurring global reset with a proven local repair. Refine policies through engineering review rather than automatic runtime adaptation. Investigate bounded retention of important evidence across restarts later. Avoid continuous routine SD card writes.

## LG TLS service identity

**Owner approved for LG implementation.** On the private household LAN, connect
directly to the configured television IP. The LG adapter owns a dedicated
PROTOCOL_TLS_CLIENT context with only the reviewed LG SSG intermediate
as trust anchor, STRICT and PARTIAL_CHAIN, CERT_REQUIRED, check_hostname
and explicit hostname_checks_common_name enabled. Supply `LGE TV SSG` as
server_hostname on each actual TLS connection, including WSS. This drives
SNI and native identity verification despite the SAN-less historical
certificate. Leave validity, signature, server purpose, SAN precedence and
path checks to OpenSSL. No global exceptions, custom validation, enrollment,
pinning, weaker retries or plaintext fallback.

The owner accepts manufacturer/service identity combined with a configured
destination. A redirected route or reassigned address reaching another
peer with valid credentials for the same identity can pass. This cannot
independently authenticate the physical television. Verify the address
out of band and stop on uncertainty. Revisit the decision if network
trust or identity requirements change. The [058 pre-HTTP experiment](../investigations/058_TLS.md)
remains reference material. No additional guard is justified today.
[Qualification](../investigations/059_NATIVE.md#owner-reviewed-pi-closeout) passed.
Keep [registration ownership](../investigations/060_LG.md) separate from LG command scheduling.

## LG pointer ownership

David approved the [062 recommendations](../investigations/062_LG_POINTER.md#decisions-requested-and-sequence).

1. **D1.** One LG owner per destination, one registered parent reader
   and ordered writes. Correlate requests within a generation. Independent
   replies can remain outstanding during cold discovery (D10).
   A reply proves neither equipment state nor menu readiness.
2. **D2.** Bind the child to the configured IPv4 address, matching scheme
   and explicitly reviewed ports independent of the parent port. Apply
   [LG TLS service identity](#lg-tls-service-identity) unchanged. Require
   separate discovery-only approval to characterize unknown equipment ports.
   See D19–D23 below for approved ports.
   No inheritance from parent ports, alternate ports or fallback.
3. **D3.** Preserve healthy sessions across ordinary room and CONFIG
   transitions. Explicit pairing, changed ownership and shutdown require
   quiescence. Isolate child faults when control remains healthy. Start
   with zero automatic retries and never replay uncertain sends. Determine
   idle retention from Linux measurements.
4. **D4.** Qualify controlled discovery, production dual-socket lifecycle,
   physical equipment and integrated endurance separately. Combine each
   implementation with automated regressions where practical.
5. **D5.** David authorized qualifying overlap to eliminate unnecessary
   serialization while preserving command dependencies. See D10.
6. **D6.** Keep eight outstanding requests provisionally. Require evidence
   before tuning capacity.
7. **D7.** Expose read-only local cleanup evidence on Channel independently
   of peer close and the original operation exception.
8. **D8.** Require former operation termination and confirmed resource
   retirement before replacement. Fencing alone cannot release ownership.
9. **D9.** Prepare separately authorized discovery-only gates on both TVs.
   Limit endpoint evidence to scheme, configured-host match and port.
   Stop before connecting to any unreviewed child.
10. **D10.** Physical condition met in [068](../investigations/068_COEXISTENCE.md#owner-closeout).
    David approved removing the blanket drain. The single reader routes
    either reply order. Keep serialized writes and dependent command order.
11. **D11.** Defer anticipatory preparation until integrated measurements
    justify it. Preserve eligibility, ordering and minimum settling times.
12. **D12.** Approve the structured, read-only
    [Channel.cleanup contract](../../docs/NETWORKING_API.md#direct-websockets).
13. **D13.** Provisionally allow two seconds for operations and subordinate
    shutdown together. Record unresolved ownership before returning from
    a bounded join. Parent transport retirement follows separately.
14. **D14.** Retain healthy sessions without arbitrary idle expiry or client
    heartbeat. Require measurements before adding policy.
15. **D15.** Require separate authorization per television and stage for
    discovery, connection and overlap qualification. No port approval here.

[Controlled lifecycle and cancellation review](../investigations/064_LG_POINTER_LIFECYCLE.md#engineering-review-follow-up)
covers standalone ownership. Application integration remains separate.

David approved the following additions after [066](../investigations/066_LG_PHYSICAL_CONNECTION.md#owner-closeout).
Earlier approvals and separate equipment gates remain in force.

* **D19.** Require explicit WS pointer port 3000.
* **D20.** Require explicit WSS pointer port 3001.
* **D21.** Bind to the exact configured IPv4 destination and scheme,
  validate the complete endpoint and enforce the existing TLS service
  identity policy independently on both secure sockets.
* **D22.** Use `$HOME/clonker-20000/lgqual/private/060/config.json`
  as the private qualification primary.
* **D23.** Share production `_valid_target` for engineering and production
  path/query validation. Only production authorizes a connection.

* **D24.** From 069 David approved comprehensive cloud regression plus
  targeted Pi checks for changed paths and platform risks. Reserve full
  Pi runs for architecture changes, integration milestones or unexplained
  failures. Consolidate controlled reporting and minimize physical stages
  with separate authorization per TV. Keep security and cleanup gates.

David approved all five [070 recommendations](../investigations/070_PICTURE.md#completion-and-owner-review).

* **D25.** Advance recipes and applicable simulated toggle history only on
  correlated successful SSAP response acceptance. Pointer buttons complete
  locally on transmission. Neither confirms visible equipment state.
* **D26.** Power-off sent without correlated success remains uncertain.
  Observe the equipment before considering an exception.
* **D27.** Provisionally allow eight seconds absolute per operation,
  including cold setup. Revisit with measured handheld responsiveness.
* **D28.** Abandon the failed or uncertain recipe suffix. Never replay
  commands. Preserve independent device work.
* **D29.** Continue to defer anticipatory pointer preparation under D11.

David approved six [071 lifecycle policies](../investigations/071_APPLICATION.md#approved-ownership-policies).

* **D30.** Share one saved LG identity per normalized IPv4 host. Disable
  ambiguous or conflicting aliases together, without borrowing keys.
* **D31.** Pairing excludes that host across rooms and future steps.
  Cancel and join affected work and retire its owner before opening.
  Hold exclusion through confirmed cleanup. Preserve independent work.
* **D32.** Taking a key changes only the draft. Until Save only the
  previous saved identity may control. Latch rejection on that owner.
* **D33.** Preserve owners on unchanged Save or definite write failure.
  Replace the entire graph on durable change, joining before publication.
* **D34.** Stop protectively for uncertain persistence, inactive durable
  replacement or unconfirmed pairing retirement. Inspect before restart.
* **D35.** Recover an inactive session only on independent demand after
  retirement. Retain healthy owners across modes without pings or idle
  eviction. Keep D27–D28 including no replay.

[072 owner qualification](../investigations/072_DANCE.md#owner-qualification)
supports retaining the Linux LG implementation for the tested application
workload. Both TVs advanced and dismissed their menus across cold, reused
and post-idle operation. The [physical application session](../investigations/105_GRADUATES.md)
supports retaining WS/WSS session policy on USB power. Pointer acceptance
remains local and intermittent failure remains possible.
