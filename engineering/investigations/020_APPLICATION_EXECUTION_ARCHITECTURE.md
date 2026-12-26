# 020 — Application execution architecture

**Recommend A for the next integration experiment.** One application asyncio loop, synchronous decisions, independent adapter progress and targeted isolation of slow calls. A dedicated network thread preserved network progress under a sleeping main thread but could not admit a button or act on a completion for it. Isolating the actual slow work helped all four models. Revisit B if real foreground work cannot be bounded or moved and materially delays network maintenance. No execution model or library selected.

## Start with a gesture

Source baseline [ded657d](https://github.com/djacobson/clonker-20000/tree/ded657d) and [Clonker 10000 c908b67](https://github.com/djacobson/clonker-10000/tree/c908b67/firmware/clonker). Historical paths below are relative to firmware/clonker. Apply the [owner decisions](../decisions/APPLICATION_ARCHITECTURE.md) over earlier proposals. These are proposed responsibilities, not supported interfaces.

- main.py cycles through physical.poll, actions.poll, CONFIG selection, adapter maintenance, web and OLED work. Background duties outlive a queue entry. Keep startup, mode changes and shutdown legible in main. Each subsystem should own its timers, evidence and close.
- controls/encoders.py accumulates signed transitions. buttons.py times stable changes with distinct release debounce. selectors.py resolves room, switches.py allows CONFIG overrides and physical.py handles selected actions, hold progression and retries pending releases. Deliver ordered observations, including timestamps, before decoding. Sampling only the latest level after a stall can lose a whole detent. Preserve press-first arrows/skips and distinguish physical action from simulated Test Remote intent.
- actions.py allocates 16 field dictionaries, a free bit mask and bytearray order. _admit claims a slot, _release frees references, _move_to_tail reorders indices. poll bypasses delayed work with local type barriers, advances recipes after acceptance and clears disposable work on significant failure. Keep central eligibility and bounded storage. A small dynamic collection plus a count covering continuations and in-flight reservations should suffice on Linux. Neither the slot count nor a barrier per manufacturer is a requirement.
- device_config.py validates, checks expected revision and prepares routes before activating a changed save. devices/device_adapters.py combines cache publication, lookup, readiness, execution and maintenance. Its activate closes old sessions best effort. Separate publication from retirement when an old release is owed. denon.py drains idle replies and adapts pacing to input. roku.py keeps release state and enforces a button hold limit. lg_webos.py separately drives setup, registration, pointer discovery, pending responses and retention. These concerns have different lifetimes.
- display/oled.py tracks dirty text, inversion, activity and idle sleep, then issues synchronous page writes. Preserve latest message, touch/overwrite and expiration through a simple display function. net/web.py polls a client with timeout and file progress, handles pairing and actions, and caches configuration responses. system/flight_recorder.py packs values into slots, collects providers and renders later. Preserve useful bounded history and on-demand export without assuming identical packing or single-browser limits.

### Proposed flow in A

```text
timestamped edges -> controls ----+                         +-> latest OLED message
CONFIG Test Remote --------------> dispatcher / Dumb Queue --+-> eligible captured route
                                      ^                             |
                         timer or acceptance                  adapter operation
                                      +--------- evidence <--- owned connection
CONFIG save -> prepare + durable write -> publish one snapshot
old release obligations ----------------> captured adapter, independent of queue clear
```

1. Bound admission before scheduling a task. Capture operation ID, input time, room, validated revision, adapter and endpoint together. The dispatcher chooses when, routing chooses where and adapters choose how. Avoid awaiting a complete command in the input callback. Serialize only conflicts (a stream, key gesture or required device sequence). Maintain fair service across ready devices with bounded work per callback, including already-buffered reads that might never suspend.
2. Separate admission from execution, local byte acceptance, protocol acceptance and observed equipment state. On acceptance, append a recipe continuation with an absolute due time even for zero delay. During a wait allow unrelated commands including eligible work on the same device. For a dependent step await the matching reply, then choose the branch and route from the captured recipe. Failure cancels disposable work globally by default. Preserve uncertain outcomes.
3. Reserve release capacity before keydown. When transmission becomes possible retain an adapter obligation for that original target even through cancellation, room switching or publication. Maintain the fixed 100 ms Roku volume idle brake and separate hold limits. Prioritize due releases, fence conflicting new holds and report a missed release. A defensive keyup is distinct from replaying a lost command. Do not discard obligations when an operation task exits.
4. Room selection affects future admission only. Retain healthy connections until normal expiry. Reject stale saves and leave unchanged saves alone. For changed saves serialize writers, validate v5 and prepare routes, preserve the last good backup, flush/fsync a same-directory temporary file, atomically replace and fsync the directory per [platform contract](../../docs/PLATFORM.md). Publish configuration and routes together on the application owner. Distinguish persistence failure from activation failure and reconcile from durable state before further edits if publication fails. Stop new admissions on retired bindings, retain needed old resources, finish or explicitly cancel old work and fence shared physical targets across generations. Record late completions against old IDs only. Bound retained revisions by delaying further changes if needed, while serving unaffected controls. Unresolved holds during changed saves still need owner policy.

## Integration choices

| Responsibility | A · application asyncio | B · networking asyncio thread | C · cooperative | D · blocking workers |
|---|---|---|---|---|
| Main, GPIO, switch, OLED | asyncio.run, short callbacks, timer handles, isolate slow I/O | Main owns gestures, display, selection and mode, network loop owns sockets | Sample or drain every turn, explicitly budget refresh | Keep foreground dispatcher, assign hardware to one owner if needed |
| Queue, routing, actions | Synchronous admission and ready scan, await per operation, schedule continuations | Main sends immutable resolved work, consumes acknowledgements, owns recipe timers | Explicit pending states and due scan, close to historical source | One bounded submission per free lane, return results to main, avoid sleeping through recipe waits |
| Adapters and persistent TCP | Local task per active sequence, timer for Session | Same progress inside network loop, pass input timestamps for pacing | Natural Session.service and reply deadlines | Device affinity, finite calls, wake for idle receive |
| Ordinary HTTP and batches | Direct async core, separate batch coroutine driving Session + h11 | Same clients confined to network thread, one completion per operation or batch | Session fits, supply parser, scheduling, expiry and recovery for each contract | Sync client needs independent retry qualification, keep batch send/read interleaving |
| TLS and WebSocket | Library handshake/close budgets, one receive owner, keepalive tasks | Same facilities, bounded unsolicited message path back | Drive read/write wants, protocol timers, buffering and close states explicitly | A blocking receive can starve sends, need duplex ownership or extra scheduling |
| CONFIG, Test Remote, save | Async listener in CONFIG only, delegate dispatch, offload durable I/O | Network owns clients, main acknowledges mode, dispatch and snapshot publication | Extend web.poll style with per-client state and budgets | Limit simultaneous handlers separately from device workers, marshal saves |
| Diagnostics and exit | Single writer, retain retirement tasks, await shutdown | Merge tagged completions, stop admissions, drain, close loop then join | Deterministic turn order, explicitly drain pending states | Collect worker results, cancel queued calls, join may stall |

**A** keeps pure decoding, validation of small prepared fields, routing, deadline arithmetic, display replacement and bounded recording synchronous. Use coroutines where progress suspends. asyncio timers, streams, TaskGroup and queues remove scheduling work. A TaskGroup failure cancels siblings, so contain expected device failures at the adapter boundary and keep required retirement outside disposable groups. Stop ingress, settle writers, service releases and closes, report outstanding work, shut down hardware and join workers before loop exit. Test with deliberately non-yielding handlers and timer races. One blocked callback affects everyone.

**B** makes ownership explicit at the cost of a second lifecycle. Reserve command and result credit before call_soon_threadsafe or run_coroutine_threadsafe (neither bounds its own backlog). Use a separate control path for cancellation and shutdown. A wakeable pipe/eventfd can notify a foreground selector on empty-to-nonempty transition. Polling futures, as measured here, is simpler but adds wakeups and turn latency. A cancelled proxy future cannot acknowledge writer termination. Send cancellation by operation ID and wait for a loop-side terminal record. Reject stale results on main. On network-loop failure stop admission, classify in-flight sends uncertain, account for owed releases and establish old owner termination before restart. Do not let main synchronously wait for a callback needing main. Threads share memory, GIL, process failures and resource limits. Test full queues, lost wakeups, mode races and failed joins.

**C** gives understandable turn order with a few devices. Maintain earliest absolute timers and limit bytes, callbacks and admissions before revisiting controls. Polling each idle session trades wakeups for latency. An asyncio-only client or server requires a separate runner or replacement protocol machinery. Reimplementing fair multiplexing, cancellation and TLS progress throughout the application outweighs the familiar dispatcher structure. Keep explicit turns locally where already useful.

**D** can simplify a genuinely synchronous driver. Limit submissions outside executors, keep one writer per device and enforce remaining absolute budgets at each blocking boundary. Future cancellation cannot retract running calls. Executor shutdown can outlive the user-visible timeout and interpreter exit can wait on workers. Test unavailable devices, exhaustion and permanently wedged calls. Thread stacks, synchronization, snapshots and per-device teardown scale with worker count. Prefer a small owned worker for measured I/O stalls. Separate display from storage only if sharing causes unacceptable delay.

### Linux boundaries

- Linux GPIO character device v2 offers edge timestamps and sequence numbers. Where a binding provides a public request fd (for example [libgpiod LineRequest](https://libgpiod.readthedocs.io/en/master/python_line_request.html)), use [add_reader](https://docs.python.org/3/library/asyncio-eventloop.html#watching-file-descriptors) on a Linux selector loop or register it with the foreground selector. Drain bounded batches, check gaps and timestamp clock, remove watchers before closing, re-read stable switches after loss. Test bounce, simultaneous channels, buffer overflow and long holds on target. A blocking-only binding could use one collector with bounded notification. No library chosen.
- Measure actual bus transaction tails. A synchronous I2C write can block even when rendering is cheap. If needed use one owner with one in-flight write and latest pending text, check expiration before transfer and ignore obsolete acknowledgements. Startup reads before accepting input can be synchronous. Large reads, fsync and diagnostic export during activity deserve isolation. Pure Python rendering can still compete for the GIL.
- [Session](../../docs/NETWORKING_API.md) and [source](../../clonker/net/tcp.py) expose no borrowed fd. service() polls internally, checks deadlines, reads up to 4096 before bounded writes and can return None after progress. Inspect pending and saved records. Call immediately on admission and reschedule against the earliest pending or separate reply deadline, using bounded quick turns under load and slower idle maintenance. Never call service(future_time) on the shared loop. snapshot is diagnostic. take transfers an established idle socket away permanently, so using loop.sock_recv afterward forfeits Session ownership. No public direct readiness hook. A dedicated owner could wait in short service windows, with cancellation latency and per-session fairness costs. Seek approval for a borrowed readiness interface only if measured polling warrants it. Require stale-registration protection on retirement or fd reuse. [NativeSession](../../clonker/net/tcp_native.py) restores nonblocking mode after reusable exits, yet positive timeouts can wait inside a turn and blocking calls can hang even after readiness. Keep these off the loop. qualify_010/011 exercise pressure, cancellation, stale readiness and restoration failures, qualify_014 covers adapter pacing, replacement and uncertainty.
- [017](017_HTTP_LIBRARY_INVESTIGATION.md) and http_017/http_sync_017 found action replay. [018](018_HTTP_COMPARATIVE_EXPERIMENTS.md), http_018 and pipeline_018 exposed overlap, surplus responses and scheduling sensitivity. [019](019_HTTP_CONNECTION_OWNERSHIP.md) and http_019 preserve the association limits. Keep direct httpcore as the leading ordinary candidate. Do not rely on async scheduling to detect a delayed extra final. Compare one-shot isolation where needed. Separately evaluate Session + h11 for fixed independent batches, bounded count and aggregate bytes, one deadline, ordered finals and whole-batch cancellation. Preserve confirmed prefix, uncertain sends and unsent suffix, retire after each batch. Never pipeline dependent recipe steps.
- Async streams offer TLS handshake and shutdown timeouts and flow control. Budget DNS, connect, identity verification, handshake and close separately within operation and retirement policy. A persistent WebSocket receiver should correlate IDs, route unsolicited events to a bounded path and let library ping/pong and close timers progress even without commands. Avoid competing readers and unbounded queues. In CONFIG, use an independently selected server with concurrent client limits, header/body and idle deadlines, chunked file generation with backpressure and bounded snapshots. Stop accepting and fence pending Test Remote work on RUN transition. Delegate pairing to LG. No live server, TLS or WebSocket trials here.

## Reproduce

Cloud Linux 6.18.64 x86_64, CPython 3.12.14, preinstalled httpcore 1.0.9, h11 0.16.0 and AnyIO 4.14.2. All required repositories and packages available after fetching main and historical source. Sandbox denied loopback binding, so runs used the cloud environment outside that restriction. No target access. Use a disposable environment as in 018, no production dependency changes. From the repository root with local sockets enabled:

```bash
cd engineering/probes
export PYTHONPATH=../.. PYTHONDONTWRITEBYTECODE=1
for model in A B C D; do
  for case in normal burst slow recipe config oled storage room replace cancel shutdown mixed gil; do
    timeout 8 python execution_020.py "$model" "$case"
  done
  for case in mixed gil; do
    timeout 8 python execution_020.py "$model" "$case" --offload
  done
  timeout 8 python execution_020.py "$model" mixed --trace --offload
  timeout 8 python execution_020.py "$model" burst --capacity 4
done
for model in A B; do
  timeout 35 python recovery_020.py "$model"
done
timeout 100 python -m unittest qualify_010 qualify_011 qualify_014 qualify_015
```

[Execution probe](../probes/execution_020.py) accepts --verbose for peer records, --block, --delay and --tick in seconds and --capacity for admission. Use defaults for these comparisons. Cases and timings are editable fixtures. Keep assertions enabled. External timeout guards the experiment, with no claim of graceful recovery on a hang.

### Shared load and measurement boundaries

One fresh process per cell. A child schedules absolute input offsets and records connection number, unique token and monotonic arrival after reading each request. It shares its own loop between input and peer, independent of the application. One port simulates three persistent lanes (two HTTP, one TCP). Room and generation travel in tokens, not different physical addresses. A/B use direct async httpcore GET and public Session TCP. C uses Session for all lanes. D uses device-affine blocking sockets with finite socket timeout. C/D only recognize the exact fixed HTTP fixture response and TCP acknowledgement, so their timing excludes general HTTP parsing. No comparison of parser quality or production throughput.

Shared dispatcher scans on nominal 1 ms turns, one active operation per lane, 64 admitted by default plus reserved release. A runs the scan as a coroutine. B submits to a network thread, D to individual workers, both poll bounded outstanding futures. C steps each active stream. A/C service idle TCP on turns, B checks every 10 ms on its loop, D checks idle readability on main between jobs. Quiet peers only. The 320 ms minimum observation window normally includes idle time. Shutdown case exits earlier. This intentionally uses a common scan to expose scheduling differences. Event-driven input and immediate completion wakeups could change the comparison.

Injected defaults in ms: 70 decoded encoder intents 2 apart, buttons and switches, OLED 0.4, page handler 0.3, slow OLED/save/export 40 each, slow reply 80, recipe wait 50 after validated HTTP success before TCP step. The config case invokes 20 handlers, no browser or HTTP listener. Export serializes a copy of a 64-entry history and sleeps. Save sleeps independently of publication. OLED overwrites pending messages, expires after 200 and carries a slow transfer cost to the next refresh. Offload uses one worker with up to four outstanding jobs including at most one display transfer. The gil case substitutes a 40 ms Python spin amid encoders. Mixed combines burst, pages, slow display, storage, hold, cancellation, recipe, switches, publication and slow HTTP. These are assumptions, not measured GPIO, I2C, storage, device or Pi timings.

Input measures child emission to foreground handling before the admission decision (including non-command events). Source measures intended to actual emission. Start measures accepted queue insertion to owner start, including any intentional wait. Handoff starts at submission. Network runs from owner start to observed reply completion. Notify ends when main consumes it, essentially immediate for C because main also detects it. OLED measures emission to completed transfer for displayed events only. Late samples the first overdue 5 ms foreground heartbeat per turn, skipping missed periods. Turn is foreground service time excluding sleep and separately scheduled work. Depth counts pending items before dispatch. Shutdown starts when stop is processed or the trial drains. CPU is application process time including threads, RSS is process high-water KiB, counts are sampled application threads and /proc/self/fd entries (including harness pipes, selector and enumeration). Peak is separately traced Python allocations after setup in KiB. Instrumentation includes timestamps, per-turn fd enumeration, assertions and retained sample arrays outside the bounded recorder. Tracing perturbs scheduling. Single short samples cannot predict battery draw, leaks, absolute deadlines or sustained idle CPU.

### Mixed results

Each distribution is nearest-rank median / p95 / p99 / maximum in ms. Input n=106 per row. For fewer than 100 observations p99 equals maximum and is omitted. Plus denotes targeted offload.

| Model | Input | Starts n | Admission to start | Completion to notification | Network max |
|---|---|---:|---|---|---:|
| A | 31.062/60.978/65.542/67.625 | 69 | 96.605/133.891/139.521 | 1.089/1.41/1.978 | 160.832 |
| A+ | 1.061/1.499/1.646/2.52 | 73 | 15.365/28.949/63.566 | 1.093/1.115/4.186 | 86.595 |
| B | 31.364/61.512/65.557/67.638 | 70 | 93.431/133.273/139.19 | 0.99/1.964/87.063 | 85.766 |
| B+ | 0.999/1.362/1.464/2.386 | 73 | 12.502/25.253/61.37 | 1.025/1.474/4.54 | 85.808 |
| C | 30.359/61.106/65.717/66.792 | 72 | 94.521/134.258/137.569 | 0.001/0.002/0.003 | 161.717 |
| C+ | 0.806/1.224/1.459/1.5 | 74 | 12.086/22.427/59.377 | 0.001/0.002/0.003 | 83.271 |
| D | 30.824/61.612/66.251/68.33 | 78 | 50.504/90.296/139.333 | 0.987/1.029/80.633 | 81.007 |
| D+ | 1.023/1.384/1.913/3.245 | 78 | 0.058/2.748/57.753 | 1.004/1.054/1.088 | 80.761 |

| Model | OLED n | OLED | Late | Turn | Handoff max | Depth max | Release ms |
|---|---:|---|---|---|---:|---:|---:|
| A | 20 | 1.363/7.774/40.972 | 0.749/4.09/85.488 | 0.031/0.919/40.575/85.556 | 0.463 | 55 | 141.198 |
| A+ | 24 | 1.634/41.26/41.479 | 0.445/1.088/1.739 | 0.03/0.465/0.526/0.809 | 0.184 | 13 | 65.019 |
| B | 22 | 1.359/8.279/40.904 | 0.683/1.628/85.267 | 0.039/0.933/40.695/86.047 | 0.394 | 55 | 140.58 |
| B+ | 23 | 1.564/41.568/41.842 | 0.684/1.081/1.151 | 0.031/0.473/0.945/1.238 | 0.35 | 12 | 62.633 |
| C | 23 | 1.323/7.61/40.955 | 0.545/1.518/84.132 | 0.044/0.917/40.547/85.848 | 0.011 | 56 | 139.839 |
| C+ | 24 | 1.582/40.667/41.619 | 0.508/1.076/1.199 | 0.039/0.448/0.606/1.133 | 0.042 | 11 | 61.614 |
| D | 22 | 1.567/8.107/41.5 | 0.716/2.212/85.166 | 0.028/0.964/40.646/86.165 | 0.421 | 52 | 140.283 |
| D+ | 23 | 1.633/41.369/41.554 | 0.495/1.024/1.28 | 0.033/0.474/0.793/3.552 | 0.386 | 5 | 58.918 |

| Model | CPU ms | RSS KiB | Threads | FDs | Overwrites | Cancelled pending | Old revision completions |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 28.67 | 22404 | 1 | 13 | 60 | 11 | 59 |
| A+ | 36.47 | 22408 | 2 | 13 | 56 | 7 | 6 |
| B | 33.34 | 22532 | 2 | 13 | 58 | 10 | 58 |
| B+ | 43.89 | 22404 | 3 | 13 | 57 | 7 | 6 |
| C | 13.62 | 21892 | 1 | 10 | 57 | 8 | 59 |
| C+ | 21.92 | 21896 | 2 | 10 | 56 | 6 | 6 |
| D | 19.67 | 22020 | 4 | 10 | 58 | 2 | 50 |
| D+ | 28.07 | 22152 | 5 | 10 | 57 | 2 | 3 |

Mixed source lateness peaked at 2.068 ms across rows. Each established three connections, so arrivals minus three gives observed reuse. Separate offloaded trace peaks A/B/C/D were 734/745/70/257 KiB. Different cold library paths and sample counts matter. D started many commands quickly because it could finish a tiny blocking exchange between scans. A/B yield between TCP progress turns and C pays explicit turns. Timing also changes how much disposable work remains at cancellation. A faster start here does not establish a better transport.

B reduced worst network time from A's 161 to 86 ms with foreground stalls, while its worst notification took 87 ms. A+ brought network time to 87 ms and foreground admission below 3 ms in this trial. Slow writes still took about 41 ms to display. Offloading protects other work without accelerating the bus. The number and composition of surviving messages changed substantially.

### Focused checks

| Model | Max input ms normal / burst / pages | Slow OLED / storage | Python spin inline / offloaded | Capacity 4 drops | Recipe overshoot ms | Cancel to release ms | Stop to exit path ms |
|---|---|---|---|---:|---:|---:|---:|
| A | 1.04 / 1.62 / 1.14 | 36.73 / 30.95 | 41.15 / 21.57 | 22 | 0.026 | 64.08 | 75.01 |
| B | 1.06 / 1.58 / 1.14 | 37.12 / 31.14 | 40.95 / 27.19 | 21 | 0.584 | 64.97 | 68.62 |
| C | 1.04 / 1.56 / 1.02 | 36.45 / 31.14 | 41.10 / 19.34 | 20 | 0.963 | 61.80 | 63.62 |
| D | 0.70 / 1.57 / 1.12 | 36.22 / 33.19 | 41.00 / 24.25 | 0 | 0.390 | 59.22 | 65.17 |

- All 68 trials passed input sequence, submitted-versus-arrived multiset, duplicate and per-lane wire order checks. Capacity drops above are admission refusals. Intentional cancellation and display overwrites are separate. These checks compare submissions to peer arrivals, not every dispatcher choice to an independent reference scheduler. Inputs are intents, with no physical edge-loss claim.
- In every slow case two other-lane requests arrived inside the 80 ms interval following the slow arrival. Recipe continues across lanes after its reply and wait. Overshoot is dispatch lateness beyond that due time, one sample per model. Room and replacement cases checked old and new tokens. Old completions were recorded without a current-state update. There is no live configuration store or UI to validate.
- The cancel case clears queued work but drains the active down, then sends matching up to the old room and revision despite the switch and replacement. Release time ends at completion handling. In mixed, synchronous interference pushed this interval to about 140 ms. This tests obligations, not full Roku timing. Shutdown discarded one pending operation and drained one active slow call. Timing excludes peer teardown. Python spin still delayed admissions after offload, consistent with GIL contention and scheduling, without isolating their contributions.

## Retirement under cancellation

[Recovery probe](../probes/recovery_020.py) reuses the separate 019 recording peer. A runs the sequence on the main loop, B submits the entire sequence to the dedicated loop. Same library lifecycle in each. The foreground in B waits for the suite, so cross-thread cancellation races and a saturated control channel remain untested.

```text
reserve endpoint -> run writer -> mark suspect before requesting cancellation
observe terminal task -> retain one owner-close task outside the caller
    observer cancelled -> keep strong reference, observe again
    budget exceeded    -> record overdue, keep endpoint blocked
    clean retirement   -> allow fresh owner for a different operation
```

One external admission slot, one retained cleanup task and eight recent outcome tuples per suite. The fixture retires even the normal control for comparison. A cancelled writer remains uncertain, including cancellation at response close. Two cancel calls before awaiting the writer can coalesce. Retirement separately tests two delivered cancellations with a yield between them. Reject admission throughout retirement. Never infer termination from a timeout, shield or cancelled waiter. A failed close must leave the endpoint quarantined until the resource disposition is understood. Bound quarantine by configured endpoints, preserve unresolved evidence outside rotating history and decline further work instead of repeatedly allocating replacements. This is a proposed failure policy.

Three repetitions × two models × direct and one-slot pool = 12 per case, retries disabled. All 84 trials received 200 on a **different** next operation. The peer checked 168 ordered arrivals on 168 distinct connections with no replay. Sampled fd count was 10 after each owner group. Ranges in ms across the 12 observations per row.

| Case | Primary | Cancel to writer termination | Retirement through observation |
|---|---|---:|---:|
| Normal | 200 | — | 0.068–0.253 |
| Partial headers, cancel after 15 ms | uncertain | 0.203–0.376 | 0.035–0.131 |
| First byte of incomplete body consumed | uncertain | 0.133–0.245 | 0.026–0.075 |
| Pause at response_closed.started | uncertain | 0.013–0.056 | 0.065–0.281 |
| Cancel observer and interrupt retirement twice | 200 | — | 0.105–0.223 |
| Cancel observer, delayed close | 200 | — | 5.194–5.295 |
| Cancel observer, stalled close at shutdown check | 200 | — | 20.221–20.805 |

Headers and body use actual partial replies. The trace pause is injected. The last three use a public AnyIO backend and stream wrapper to gate the real owner aclose before forwarding stream close. The wrapper deliberately catches cancellation. This is **not evidence that httpcore itself ignores cancellation**. All 12 stalled tasks remained pending at the 20 ms shutdown observation. The fixture then released them to finish the run. No indefinite hang, process kill, remote execution proof or detection of all buffered late transmissions. Writer termination plus completed retirement prevented overlapping application sends by construction. The peer order is corroboration, not proof of remote quiescence. No attempt to rehabilitate a damaged pool. The [019 overlap failure](019_HTTP_CONNECTION_OWNERSHIP.md) still matters. Neither pool capacity nor a general supervisor solves it. A retained close and an explicit blocked state were sufficient here. Next test writer stalls, actual close exceptions, cancellation from main and bounded exit when cleanup never returns.

## Evidence and review boundary

Keep transport evidence available without Flight Recorder. Correlate stable numeric and symbolic events with operation and parent recipe IDs, captured endpoint/revision, connection generation, source sequence, monotonic admission/start/acceptance/completion, local byte counts where known, final status, expiry and cancellation phase. Record unknown transmission as unknown. Freeze the primary exception and chain before close, attach secondary errors and later recovery separately. Never imply equipment confirmation from a successful send. Use bounded compact events on the hot path and opt-in traces for detail. In A/C take a short immutable snapshot on the owning turn. In B/D send immutable tagged records with source sequence and timestamp, retain collector order separately and count gaps. Reserve terminal events independently of verbose traffic. Snapshot at a defined collector sequence, indicate lagging providers and render/export outside that turn. Avoid holding locks through I/O.

All 42 existing qualification tests listed above passed, including simulated 015 guards. No production or supported API change justified. DE-001 and DE-002 remain deferred. No Pi, actual controls, storage durability, live browser, TLS, WebSocket, equipment or deployment work.

**For David's review** approve or revise the next narrow A experiment before committing to an execution model. Measure idle wakeups, CPU, RSS, battery, real GPIO gaps, display and fsync tails, release timing and shutdown on Pi under RUN first and CONFIG separately. Compare timer-driven Session with an approved readiness design only if needed. Decide acceptable admission limits, response isolation, outstanding-hold save behavior and escalation on stuck owners. Then qualify ordinary transport and optional batches independently, followed by individual adapters and combined workloads before application integration. Keep B as a contingency for measured interference. The approved separation of HTTP contracts is independent of these open decisions.
