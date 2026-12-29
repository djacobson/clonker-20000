# 064 — Persistent LG dual sockets | The Gremlin’s Natural Habitat

**Engineering review.** Fetched GitHub main at
`f542a7a98ce54a74a8c568e8a7b4f32128efcecf` (merge #68).
[David’s December 29 Pi closeout](063_LG_POINTER_DISCOVERY.md#owner-pi-closeout)
at `1afc7ace37b06b812eac5fd40326328bc61248bd` passed 71/71
in 20.912 s combined, exit 0. Displayed pointer baselines returned
to 7 descriptors, 2 sockets and zero background tasks. Initial versions
and a separate process table are unconfirmed in the supplied screenshots.

[D1–D15](../decisions/APPLICATION_ARCHITECTURE.md#lg-pointer-ownership)
govern this work. David approved investigating overlap while retaining
drain temporarily (D5), eight provisional requests (D6), structured
Channel cleanup (D7), termination **and** retirement barriers (D8)
and separately authorized physical discovery only (D9). Cloud work used
loopback and synthetic credentials. No equipment, Pi execution, deployment,
new pairing or private configuration changes.

## Which dependency does the drain protect?

**Approved direction (D10).** Remove the blanket drain for independent
requests once the targeted equipment comparison below confirms coexistence.
There is no remaining Linux reply-routing justification. Keep the current
default until physical qualification. Preserve actual command dependencies, including the
minimum wait after launch. Do not start a second scheduler.

* **Source inference.** The [first adapter c22b135](https://github.com/djacobson/clonker-10000/commit/c22b135)
  already required a drain. In [c908b67, lines 1004–1018](https://github.com/djacobson/clonker-10000/blob/c908b67/firmware/clonker/devices/lg_webos.py#L1004)
  discovery took over control reads until its own ID appeared, counting
  and discarding everything else. Ordinary polling matched pending IDs
  separately. These competing consumers need not run simultaneously to
  lose a reply. This explains the local restriction without assuming a
  TV constraint. Warm pointer traffic already coexisted with pending
  control replies. See [062 source map](062_LG_POINTER.md).
* **Historical observation.** [210d335](https://github.com/djacobson/clonker-10000/commit/210d335)
  kept WSS warm. [b0d8c82](https://github.com/djacobson/clonker-10000/commit/b0d8c82)
  included setup in selective retirement. [Flight Recorder investigation](https://github.com/djacobson/clonker-10000/blob/c908b67/docs/TCP_GREMLIN_INVESTIGATION.md)
  §§17 and 45 found stalls despite changed idle policy. FR134 recorded
  two WSS failures after clean room-change closure, three context releases
  and 67 successful Roku requests. [GH22C and GH23A](https://github.com/djacobson/clonker-10000/blob/c908b67/docs/PYTHON_EXECUTION_CONTEXT_INVESTIGATION.md)
  distinguish a stack-sensitive discovery send failure from allocation
  at the second TLS wrap. None isolates a dependency on earlier replies,
  menu state or discovery side effects. Retain the [052 workload](052_LG_WEBOS.md).
* **External contracts and examples.** [Connect SDK MouseControl](https://github.com/ConnectSDK/Connect-SDK-Android-Core/blob/master/src/com/connectsdk/service/capability/MouseControl.java)
  separates connection from click/move. Its [WebOSTVService.connectMouse](https://github.com/ConnectSDK/Connect-SDK-Android-Core/blob/master/src/com/connectsdk/service/WebOSTVService.java#L1487)
  issues a service request and constructs a mouse socket from the callback.
  [aiowebostv](https://github.com/home-assistant-libs/aiowebostv/blob/0a31e797641370a5f19b9d9c2f30450847d2e57b/aiowebostv/webos_client.py#L486)
  requests INPUT_SOCKET using ordinary futures. Its connect handler starts
  the main reader, opens input and then subscribes. This example doesn't
  test pending-launch overlap. These are implementation references.
  No normative LG requirement to drain, or guarantee of side-effect-free
  discovery, child open or menu stability, was found in the available
  material. The public Connect SDK web guide returned HTTP 403.
* **Linux observation.** [063](063_LG_POINTER_DISCOVERY.md#cold-discovery-comparison)
  measured cloud means of 55.65 vs about 6.50 ms. Pi 92.56 vs 29.28 ms
  saved 63.28 ms (68.4%), with 12 independent ticks each. Here the same
  controlled comparison observed 58.32 vs 3.69 ms and 20 vs 19 ticks.
  The 50 ms hold is artificial. One reader matches both requests by ID.
  Overlap also completed retained preparation with an older reply held,
  without sending a button. Neither a matched success nor an open socket
  establishes that the UI has drawn or accepted input.

[Dispatcher](../../clonker/actions.py) _dispatch checks due time, conflict
keys and adapter readiness. _run sets due from acceptance plus wait_after_ms.
[The Dumb Queue](../../clonker/dumb_queue.py) returns continuations to the
tail. Independent actions may intervene. Keep that machinery and existing
group policy for ordering. It has no knowledge of a TV's UI or automatic
look-ahead. At future integration a known launch can trigger one bounded
adapter prepare during its wait, if authorized. Keep acceptance and the
original due time unchanged. Only the eligible step calls button after a
fresh health check. Setup running late can still delay actual dispatch,
and independent commands can change the menu. The writer is held through
cold preparation so later writes cannot pass it. Measure that cost before
enabling prefetch. A proven state dependency belongs at the relevant
adapter readiness check. No dispatcher or recipe changes here.

## Implementation and failure boundaries

[Channel contract and example](../../docs/NETWORKING_API.md#direct-websockets)
and [transport](../../clonker/net/websocket.py). Cleanup is read-only,
PENDING until the worker terminates or its outer wait expires. RETIRED and ABORTED require
wait_closed and CLOSED. The latter identifies explicit protective abort.
Peer code and closed_normally remain separate, including peer 1011 with
confirmed local retirement. No inference about the peer's resources.
Worker failure or missing closure yields UNRESOLVED even with a primary
exception. Keep 650 ms ordinary and 250 ms abort limits. In websockets
16 client.py __await_impl__, failed or cancelled HTTP handshakes issue
abort without waiting. Join that drain too and expose the allocated
channel on the error. A failed TCP/TLS dial before allocation remains
with asyncio. Recheck this dependency behavior on upgrade. No verification,
destination, frame, queue, retry or logging limits relaxed.

[Adapter](../../clonker/devices/lg_webos.py) owns a standalone session per
prepared device. One task registers (existing 8 s cap), reads and retires
the parent. The caller supplies a finite absolute session deadline, also
bounding both receives. Per-operation absolute deadlines cover admission,
discovery, upgrade, send and response. Existing eight-slot ID map includes
writer waiters. The fair writer releases for ordinary response waits.
The child task borrows the caller's writer admission for discovery.
Default drain waits on earlier tickets. Internal _overlap skips only that
wait. No editor switch. Timeouts after a completed request send retire its
ticket, late IDs are ignored. An interrupted control send fences the pair.

* prepare opens once without issuing input. One maintenance task owns
  the attempt and opaque destination within the child scope. It consumes
  bounded frames, counts unsolicited traffic and detects close. Native
  control handling replies to pings. No client heartbeat. Keep the scoped
  child helper for isolated discovery comparisons only.
* button accepts 1–64 ASCII uppercase letters, digits or underscores.
  Text is UTF-8 `type:button\nname:<BUTTON>\n\n`. Pass a fresh Transmission
  as receipt to inspect interruptions. Outcome moves from "not started"
  to "uncertain" at send entry and "local" on return. Physical action
  requires separate observation. No acknowledgement, retries or replay.
* Child loss revokes the handle, interrupts any writer, waits for its
  send to finish unwinding and closes. A later independent intent must
  discover anew after task termination. Control and unrelated responses
  survive. Parent loss fences immediately, releases tickets, interrupts
  affected operations and retires both roles. Generation checks surround
  publication. The old upgrade test now permits cancellation before the
  peer publishes an already-started HTTP upgrade.
* 063 relied on callers joining before replacement. Track operation
  completion through finally, separately from the caller's unrelated
  lifetime. Shield owner joins through repeated cancellation. Allow
  2 s for operation and subordinate shutdown including transport drain,
  followed by parent cleanup. A non-cooperative owner or uncertain
  cleanup latches a strong reference. Adapter.unresolved gives fixed
  role names and cleanup reports role outcomes. No automatic reset.
  Block replacement even after later release until reviewed. An abandoned
  trust-builder thread can finish constructing a context but cannot dial
  or publish. Future application ownership must preserve the adapter
  barrier across configuration changes, pairing and [shutdown](046_APPLICATION_LIFECYCLE.md).
  Creating a different adapter is no recovery procedure.

## Engineering review follow-up

Reviewed PR #69 at `843b811247f643510a533ec073e829446cf85c37`.
David approved D10–D15. Remove independent discovery drain **after**
physical coexistence qualification (D10). Investigate preparation during
recipe waits without changing eligibility, ordering or minimum settling
times (D11). Approve read-only Channel.cleanup (D12). Provisionally retain
two seconds for operations and subordinate shutdown (D13). Retain healthy
connections without arbitrary idle expiry or client heartbeat (D14).
Require separate authorization for discovery, connection and overlap
(D15). No physical port or drain change. No recipe integration.

### Cancellation and ownership findings

**A — confirmed direct wait gap.** Before correction, an injected child
held after discovery swallowed cancellation. In a separate case a worker
paused after real close during a failed button send. The caller was still
waiting after 500 and 400 ms respectively with test join budgets of 80
and 60 ms. Releasing the injection allowed progress. The previous gather
loop kept shielding across cancellation. Neither the original operation
timeout nor stop's separate event wait could terminate it. The same
unbounded pattern existed on parent exit and around the protected close
worker. No evidence of a production TV hang from these tests.

**Correction.** One internal wait in [websocket.py](../../clonker/net/websocket.py)
uses asyncio.wait with remaining absolute loop time. It forwards no
cancellation, never extends the deadline and returns interruption to the
owner. Account for pending tasks synchronously before propagating caller
cancellation. Preserve primary failures when cleanup alone fails. The
caller can spend extra time in cleanup after its operation deadline.
A timed-out prepare now raises TimeoutError even with a stubborn child.

* Failed preparation and interrupted transmission share _stop_child.
  Two seconds maximum per direct join. On shutdown, operation completion
  and child join **share** one two-second deadline. The parent session
  joins its owner with at most three seconds for that work plus sequential
  parent retirement. Concurrent paths may finish earlier. These are
  event-loop wait limits, not real-time guarantees or thread termination.
* Normal close and protective abort retain 650 and 250 ms. An independent
  one-second outer limit covers both and scheduling margin if a worker
  swallows cancellation. A survivor stays attached to its channel with
  UNRESOLVED and a result collector. Late completion never clears the
  latch. This also applies to the failed-upgrade drain. No retry, security
  or destination changes.

**B — concurrency.** No successful stale replacement was demonstrated
before the fix. A preparation that ignored cancellation could, however,
continue after its caller stopped wanting it. Revoke the readiness future
before joining. Check it before dialing and before publishing. An abandoned
registration cannot hand off a session. Revoke a warm handle immediately
on interruption or parent invalidation. Cancel its receiver even if another
operation blocks shutdown. The sender signals completion before joining
the receiver, which in turn must finish its send barrier before closing.
A child that outlives its join may still have borrowed writer admission.
Fence the parent before releasing the lock. Waiting writers recheck the
generation. Never admit a successor on the strength of a timeout.

Parent loss interrupts operations and resolves pending tickets. A cancelled
operation barrier retains the session, a missed task join retains the task,
and unconfirmed channel cleanup retains the channel. Adapter.unresolved
reports the affected roles. A clean descriptor sample cannot override
those references. Sessions with confirmed retirement still permit a fresh
independent intent. No replay. Directly awaited code that never yields
cannot be preempted by asyncio. A task that deliberately ignores cancellation
can outlive a bound and require operator review or process shutdown.

**C — confirmed collection gap.** Injecting RuntimeError into an established
child receiver and then replacing it produced “Task exception was never
retrieved” on the reviewed head. Waiting for completion alone did not
consume the exception. Register collectors on creation for parent and
maintenance tasks, including late failures. The session's bounded-storage
maintenance_failures counter records exceptional task exits without
retaining error text. The initial requester can still observe its setup
exception. Cleanup disposition remains independent.

**D — deterministic coverage.** Six added lifecycle cases cover stalled
preparation with cancellation or parent loss, actual operation expiry,
repeated cancellation during blocked child cleanup, maintenance failure
before reuse, stalled parent exit and a late close-worker exception.
Shortened test limits keep survivors observable until explicit release.
The close-worker injections finished real socket closure first. They
reproduce reporting and wait failures, not descriptor leaks. Existing
cases retain loss during a held send on both roles, repeated cancellation
at session exit, stale IDs and generations, unresolved replacement refusal
and confirmed protective-abort reuse.

## aiowebostv comparative investigation

Read-only review of [home-assistant-libs/aiowebostv](https://github.com/home-assistant-libs/aiowebostv/tree/0a31e797641370a5f19b9d9c2f30450847d2e57b)
at `0a31e797641370a5f19b9d9c2f30450847d2e57b`.
Reviewed the [README](https://github.com/home-assistant-libs/aiowebostv/blob/0a31e797641370a5f19b9d9c2f30450847d2e57b/README.md),
[client](https://github.com/home-assistant-libs/aiowebostv/blob/0a31e797641370a5f19b9d9c2f30450847d2e57b/aiowebostv/webos_client.py),
[tests](https://github.com/home-assistant-libs/aiowebostv/blob/0a31e797641370a5f19b9d9c2f30450847d2e57b/tests/test_webos_client.py)
and selected history. Line ranges below refer to that client. No upstream
code installed, executed or adopted. Upstream comments and commit reports
are leads, not observations on David's sets.

### Protocol and compatibility

* Lines 288–299 and 364–484 send hello and fetch system information before
  registration because some newer firmware reportedly requires that
  ordering for metadata. Registration first tries a signed manifest,
  then merges permissions and tries unsigned on error. A PROMPT gets
  a separate 130 s wait. A registered frame can omit a replacement key.
  Handshake parsing checks text, object and type and normalizes absent
  or null payload. See [webOS 26 fix](https://github.com/home-assistant-libs/aiowebostv/commit/2eff739),
  tests 205–527 including both manifests, null payload and denial.
  Clonker's fixed manifests, explicit pairing, bounded prompt and stored
  key checks remain appropriate. Do not generalize permissive responses
  or initiate another registration.
* [Boot report #798](https://github.com/home-assistant-libs/aiowebostv/commit/c23ef3e)
  describes a 400 registration refusal during startup with a valid key.
  Upstream distinguishes that from prompt rejection so its host can
  reconnect. [#783](https://github.com/home-assistant-libs/aiowebostv/commit/1a2dc81)
  reports TCP acceptance on 3000 without a completed upgrade after power-on.
  These are useful additional diagnostic hypotheses beyond the historical
  send stall, stack and TLS allocation signatures. Neither identifies
  the cause of a Clonker failure or justifies clearing its key latch.
* Lines 719–783 and 1078–1105 ignore malformed JSON, nonobjects and
  unsuitable IDs, distinguish an explicit 404 service error and accept
  returnValue, subscribed or subscription as success indicators.
  Current-channel updates can themselves carry failure when a broadcast
  ends (947–971). Clonker fences corrupt streams, rejects ambiguous
  objects and accepts a correlated discovery without returnValue for
  historical compatibility. Upstream's [fake TV](https://github.com/home-assistant-libs/aiowebostv/blob/0a31e797641370a5f19b9d9c2f30450847d2e57b/tests/conftest.py#L239)
  returns true. That fixture cannot settle which forms physical sets send.

### Ownership, discovery and delivery

| Area | Upstream evidence | Clonker assessment |
|---|---|---|
| Receive and ordering | Lines 646–783, 1019–1076. A sole control reader resolves ID futures and fans subscriptions to callback queues. Reserve before send, delete in finally. A 20 s response timer starts after send. Initial subscriptions overlap. No equivalent eight-ticket admission or fair cross-role writer found. | Equivalent basic correlation. Keep eight and absolute admission-through-response deadlines. No callback queues needed. |
| Preparation | Lines 485–531, 646–674. Start main reader, publish main handle, request INPUT_SOCKET through ordinary correlation, open returned socketPath, then collect initial state and subscriptions before reporting connected. [#423](https://github.com/home-assistant-libs/aiowebostv/commit/7af2bea) extracted the input helper. | No explicit pending drain. Normal startup implicitly sequences discovery ahead of the initial workload. No reviewed test or history isolated discovery or child open against an outstanding launch, competing status or menu focus. No evidence either way of physical interference. |
| Input | Lines 773–783, 1201–1221. Warm second socket, receive loop for liveness, send_str with identical button text and blank terminator. | Equivalent framing and lack of acknowledgement. Keep validation and local/uncertain receipts. Upstream maps send errors to exceptions without a comparable delivery record. No automatic button replay found. |
| Lifetime | Lines 177–253, 546–692. Shared connect result survives waiter cancellation. After setup FIRST_COMPLETED on either reader retires both. Pending requests fail on main loss. Disconnect cancellation leaves cleanup running. | Clonker owns a session explicitly and preserves healthy control on child loss. Dropping both simplifies recovery but disrupts outstanding work and adds registration latency. |
| Shutdown | [#806](https://github.com/home-assistant-libs/aiowebostv/commit/c3a163d) closes before cancelling reads due to aiohttp behavior. [#811](https://github.com/home-assistant-libs/aiowebostv/commit/0c1a61b) limits close waits to 1 s and task closeout to 5 s, cancels survivors. Tests 1343–1378 cover slow callbacks. [#819](https://github.com/home-assistant-libs/aiowebostv/commit/6b83d5b) distinguishes caller cancellation. | Waiting on a task separately from its result is simple. A timeout plus cancel alone cannot meet D8. No equivalent sticky retirement evidence found. Keep transport-specific shutdown ordering. |
| TLS and routing | Lines 301–362 and 485–494. aiohttp ssl=False, WSS first with remembered scheme and alternate-scheme fallback, direct use of returned URL. Debug logging includes URIs and messages. | No verified SSG service identity or equivalent configured-host and reviewed-port binding. Reject fallback, raw logs and unchecked URLs. Distinguish setup retries from command replay. No perpetual reconnect loop found in this client. |

### Recommendations for review

* **Useful protocol knowledge / potential reliability improvement.**
  Add boot phase versus settled-TV context to future authorized observations
  if registration fails. Low effort, could avoid mistaking a transient
  refusal for a revoked key. Require independent evidence before any
  error classification change. Keep explicit operator control.
* **Potential simplification / already equivalent.** One correlated
  discovery request and a separate input reader suffice. Keep the existing
  split. No new machinery or cost. A dedicated subscription system or
  sharing startup between unrelated callers adds ownership complexity
  without a current consumer.
* **Uncertain, requires qualification.** Measure preparation during a
  real wait under D11 after D15 gates. Modest experiment cost. Potential
  latency benefit without advancing eligibility. Compare cold and warm
  controls, and include an intervening independent action. No current
  reason to add hello, system metadata or a manifest negotiation path.
* **Inappropriate for this remote.** Always-on state tracking and eager
  dual open suit a continuously subscribed automation host. Clonker would
  pay setup, battery and traffic costs even for control-only use.
  [#834](https://github.com/home-assistant-libs/aiowebostv/commit/85ebd5b)
  reports PONG delays over three seconds during launch or playback,
  prompting an increase from 5 to 10 s heartbeat. This concerns liveness,
  not discovery interference. Retain passive receive and native pong.
  Investigate silent loss only if measured. No upstream-derived behavior
  change is requested or implemented here.

## Controlled evidence

[Lifecycle suite](../probes/test_lifecycle.py) reuses the simulated LG
manual replies, child frame queue, path and registration history,
temporary issuers and Linux socket/task identity snapshots. Both modes
saw one registration and discovery for three exact warm frames with a
status ticket outstanding. Unsolicited input and ping/pong did not settle
that ticket. Five successive child losses per mode used changed paths
on one parent. Parent loss with active input and pending control joined
both roles, rejected stale use and ignored the old reply on replacement.
Checked A/B/C order, cancellation during discovery, HTTP upgrade, send
and retirement, and both roles failing during a held send after one peer
frame. No duplicate. Faults after real close or abort injected worker
failure to exercise unresolved reporting, **no actual socket leak
reproduced**. A separate caller suppressed cancellation until released.
The shortened join budget blocked replacement. A stalled normal close
exercised real protective abort and permitted later independent ownership.

| Loopback | Cold prepare ms | Warm to peer ms after 0 / 50 / 250 ms | Ten independent TCP exchanges with 200 ms waits and reuse |
|---|---:|---:|---:|
| WS | 7.03 | 0.55 / 1.30 / 1.35 | 2.114 s |
| WSS | 12.82 | 0.60 / 2.03 / 2.38 | 2.087 s |

Cold starts after registration. Warm includes peer observation. Single
debug-loop samples. Last application use and each role's message activity
remained unchanged through the separate TCP interval. Control frames are
handled below those timestamps. Health is a snapshot, silent path loss
may surface only on later I/O. Track operation ownership and ticket
deadlines independently. Keep healthy pairs through ordinary room and
CONFIG changes when integrated, subject to explicit quiescence. No 10/25 s
timer or periodic polling. Measure longer idle, half-open paths, battery
and memory under actual workloads before choosing any expiry.

On the original PR head all 15 lifecycle and 13 discovery cases restored seven descriptors, the
same two sockets and zero background tasks. Short-term restoration only.
Keep [055 plateau evidence](055_TRANSPORT_CLOSEOUT.md) and investigate the
105.47 ms Pi gap independently. One cloud qualify_025 connect callback
took 120 ms. No common cause established.

### Cloud reproduction

All non-interactive, no tokens. Bash from repository root with loopback
allowed. Linux x86-64, Python 3.13.5, OpenSSL 3.5.7. Initial sandbox
socket denial required loopback permission. Initial Python 3.12 probe
runs lacked get_unverified_chain and failed version checks. Repeated
on the required interpreter. Expected peer resets and negative diagnostics,
no ResourceWarning observed.

```bash
uv venv --python /usr/bin/python3.13 /tmp/lg064
uv pip install --python /tmp/lg064/bin/python -r requirements.txt cryptography==50.0.0
for suite in test_lifecycle test_pointer test_lg test_tls_identity test_tls_identity.Cases.test_sequence test_den_native test_registration
do
  timeout -k 5 60 /tmp/lg064/bin/python -B -W error::ResourceWarning -m unittest -v "engineering.probes.$suite" || break
done
```

Original PR head passed 15, 13, 16, 7, 1, 8, 26 respectively (86 executions including
fresh replay) in 6.453, 0.851, 1.838, 2.367, 0.282, 1.909 and 3.589 s.
Also ran the supported bounded_send example on local WS.

Non-interactive application checks on Python 3.12.14, port 9090 free.
Full regression during development 390/390 in 202.763 s, Chromium
156.0.8078.79 exited 0, final application replay 93/93 in 22.513 s.

```bash
PYTHONPATH=.:engineering/probes timeout -k 5 480 python -B -W error::ResourceWarning -m unittest -v qualify_{010,011,014,015,022,023,025,028,030,031,033,034,035,036,037,038,039,040,041,042} engineering.probes.qualify_{046,047,048,049}
timeout -k 5 120 python -sB -m engineering.probes.browser_048
PYTHONPATH=.:engineering/probes timeout -k 5 180 python -B -W error::ResourceWarning -m unittest -v engineering.probes.qualify_{046,047,048,049}
```

### Follow-up cloud results

Same isolated environment and commands above. Replayed affected application
suites 046–049 and Chromium. The 390-case figure above belongs to the
initial implementation.

| Non-interactive process | Passes | Seconds |
|---|---:|---:|
| Lifecycle including six new cases | 21/21 | 7.266 |
| Discovery | 13/13 | 0.802 |
| LG simulation | 16/16 | 2.033 |
| TLS identity | 7/7 | 2.741 |
| Fresh-process TLS replay | 1/1 | 0.357 |
| Native TLS/WSS | 8/8 | 1.969 |
| Registration and pairing | 26/26 | 4.158 |
| Affected application suites | 93/93 | 21.274 |

Seven LG/transport suites passed 92/92 executions including the replay.
Chromium 156.0.8078.79 exited 0. All 21 lifecycle, 13 discovery and 16
displayed registration drains returned to seven descriptors, two socket
identities and zero background tasks. Expected negative diagnostics only
on corrected runs. No ResourceWarning or uncollected task diagnostic.
Drain 57.35 ms versus overlap 3.79 ms with 19 ticks each. Ten TCP
exchanges and reuse took 2.083 s WS and 2.094 s WSS. No endurance
or physical inference. The historical Pi scheduling gap remains open.

## Isolated Pi qualification procedure

Executed by David as recorded in [closeout](#owner-pi-closeout). Quiet arm64 Pi in Bash, existing private
lgqual/env060 and src060, no install or deployment. **Interactive checkout**
asks `Reviewed 40-character SHA: ` once, full lowercase reviewed PR head,
untimed. Git may require normal SSH authentication. All seven **non-interactive**
suites require no tokens, 60 s each plus 5 s kill grace. Use the same
shell for the functions below. Stop on drift, errors or unexpected processes.

```bash
Q="$HOME/clonker-20000/lgqual"
P="$Q/env060/bin/python"
read -r -p 'Reviewed 40-character SHA: ' REV
check064() {
  [[ "$REV" =~ ^[0-9a-f]{40}$ ]]
  test "$(git rev-parse HEAD)" = "$REV"
  test -z "$(git status --porcelain)"
  test "$(dpkg --print-architecture)" = arm64
  test "$(timedatectl show -p NTPSynchronized --value)" = yes
  git rev-parse HEAD
  date -u
  "$P" -I -m pip check
  "$P" -I - <<'PY'
import sys, ssl, websockets, cryptography
print(sys.version, ssl.OPENSSL_VERSION, websockets.__version__, cryptography.__version__)
assert sys.version_info[:3] == (3,13,5)
assert ssl.OPENSSL_VERSION.startswith("OpenSSL 3.5.10 ")
assert (websockets.__version__, cryptography.__version__) == ("16.0","50.0.0")
PY
  git show af023d55cfcd593fc96f1ad0b965212ec44588ed:engineering/probes/lg_ssg.pem |
    cmp - clonker/devices/lg_ssg.pem
}
(
  set -eo pipefail
  umask 077
  unset PYTHONPATH PYTHONHOME PYTHONOPTIMIZE SSLKEYLOGFILE PYTHONASYNCIODEBUG
  cd "$Q"
  [[ "$REV" =~ ^[0-9a-f]{40}$ ]]
  test ! -e src064
  git -C src060 fetch origin refs/heads/assignment-064
  test "$(git -C src060 rev-parse FETCH_HEAD)" = "$REV"
  git -C src060 worktree add --detach ../src064 "$REV"
  cd src064
  check064
  for suite in test_lifecycle test_pointer test_lg test_tls_identity test_tls_identity.Cases.test_sequence test_den_native test_registration
  do
    timeout -k 5 60 "$P" -B -W error::ResourceWarning -m unittest -v "engineering.probes.$suite"
  done
)
echo "controlled exit $?"
pgrep -af '[e]ngineering.probes.test_' || true
```

Capture versions, revision, exit 0, seven OK counts (21, 13, 16, 7, 1, 8, 26), timing, ticks,
restored identities, warnings and process check. Resolve deviations before
any other gate. No automatic physical step.

## Physical discovery proposal — superseded by [065](065_LG_PHYSICAL_DISCOVERY.md)

**Interactive, one explicit David authorization per television and attempt.**
Review [discover_lg](../probes/discover_lg.py) first. Use the same verified
checkout after controlled success. Confirm TV awake, trusted LAN, no
other controller or Clonker process, correct [056 private profile](056_PI_RUNBOOK.md)
and owner-only primary with one matching device and existing key. No
environment or credential edits. No tracing, terminal recording of private
input, pairing approval, fallback or second attempt. An unexpected TV
prompt, UI change, target mismatch, timeout, TLS/registration failure or
uncertain retirement ends the gate. Interrupt with Ctrl-C if necessary.
Never approve a TV prompt. Review even a successful return before doing
anything else. No path, query, IP, key, token or peer text in evidence.

First prompt `Absolute private v5 primary path: ` is untimed, local only.
The function definition does no networking. After START allow 15 s total
session including 8 s registration cap and 5 s discovery cap, plus protected
shutdown. Shell watchdog 100 s including timed prompts plus 5 s kill grace.
Run only the authorized invocation below.

```bash
read -r -p 'Absolute private v5 primary path: ' CFG
discover064() (
  set -eo pipefail
  umask 077
  unset PYTHONPATH PYTHONHOME PYTHONOPTIMIZE SSLKEYLOGFILE PYTHONASYNCIODEBUG
  cd "$Q/src064"
  check064
  timeout --foreground -k 5 100 "$P" -sBu -m engineering.probes.discover_lg "$1" "$CFG"
)
```

**Sunroom LG G1, WS 3000, interactive.** Exact prompts in order.
Enter the named token alone followed by Return within each limit.

1. `Enter SUNROOM-G1 within 30s`
2. `Enter DISCOVER within 30s`
3. `Enter START within 15s`

```bash
discover064 sunroom
```

**Den LG C6H, verified WSS 3001, interactive.** Separate authorization.
Exact prompts in order, same entry rule.

1. `Enter DEN-C6H within 30s`
2. `Enter DISCOVER within 30s`
3. `Enter START within 15s`

```bash
discover064 den
```

One existing-key registration, one correlated discovery and parent
retirement. Record only returned scheme, configured-host match, explicit
port, success or classified failure, elapsed and cleanup/restoration
evidence. A malformed authority stops parsing. A host or scheme mismatch
requires review. No returned authority is dialed or added to the allowlist.

## Owner decisions and further experiments

Review the bounded-join correction and the proposed physical procedures.
D10–D15 establish the direction. No equipment execution is authorized here. Keep both physical child ports
disabled pending evidence and explicit decisions. Later **interactive**
equipment comparisons are design proposals only, with no executable
command or confirmation gate yet. Require new review and authorization
per set including tokens and deadlines before issuing commands.

1. Compare sequential versus outstanding read-only status plus discovery.
   Record whether replies really overlap, errors, ordering and visible
   disruption. An already settled status cannot demonstrate overlap.
2. After port approval isolate discovery alone, then upgrade without
   input, versus a no-preparation control. Observe existing menus, focus,
   other controller behavior and continuing status replies.
3. Only after command approval compare a known launch and unchanged wait
   with preparation during the wait. Observe readiness and the first
   eligible button independently. Stop on unexpected action or ambiguity.
   Preserve specific dependencies shown by the equipment. Defer full
   Picture Cycle, application routing, mixed endurance and long idle.

## Owner Pi closeout

**Cloud and Pi qualified for controlled peers.** David ran the reviewed
`2f6339a7b2cd0d686bbbc039da93d12513ca85c6` on December 29, 2026,
Pi Zero 2 W ARM64, clean detached src064 and existing env060.
Python 3.13.5, OpenSSL 3.5.10, websockets 16.0, cryptography 50.0.0.
pip check, clock synchronization and LG anchor comparison passed.

| Suite | Passed | Seconds |
|---|---:|---:|
| Persistent lifecycle | 21/21 | 13.593 |
| Pointer discovery | 13/13 | 3.494 |
| LG simulation | 16/16 | 3.060 |
| TLS identity | 7/7 | 2.952 |
| Fresh-process TLS replay | 1/1 | 0.476 |
| Native TLS/WSS | 8/8 | 2.543 |
| Registration and pairing | 26/26 | 8.502 |
| Total (91 unique) | 92/92 | 34.620 |

Exit 0. No residual qualification processes displayed. Displayed baselines
restored, including seven descriptors, two sockets and zero background
tasks for lifecycle. All six additional lifecycle cases passed. Owner
evidence showed no unexpected failures or uncollected task exceptions.
Expected negative cases included ConnectionResetError, PermissionError,
TimeoutError, injected retirement failures, certificate verification
failures and simulated configuration backup failure.

| Simulated operation (ms) | WS | WSS |
|---|---:|---:|
| Cold preparation after parent registration | 59.06 | 80.42 |
| Warm immediate through peer observation | 7.03 | 7.48 |
| Warm after 50 ms idle through observation | 7.02 | 7.47 |
| Warm after 250 ms idle through observation | 7.11 | 7.54 |

Ten independent TCP exchanges plus reuse while retaining LG took
2.285 s WS and 2.368 s WSS. Discovery drain took 94.05 ms (12 independent
timer ticks), overlap 34.72 ms (11 ticks), saving 59.33 ms or about
63.1%. These measure simulated peers only. Keep drain. Use the
[065 procedure](065_LG_PHYSICAL_DISCOVERY.md) for any subsequent
separately authorized discovery in place of the proposal above.
