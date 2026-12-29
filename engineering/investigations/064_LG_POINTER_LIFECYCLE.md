# 064 — Persistent LG dual sockets | The Gremlin’s Natural Habitat

**Engineering review.** Fetched GitHub main at
`f542a7a98ce54a74a8c568e8a7b4f32128efcecf` (merge #68).
[David’s December 29 Pi closeout](063_LG_POINTER_DISCOVERY.md#owner-pi-closeout)
at `1afc7ace37b06b812eac5fd40326328bc61248bd` passed 71/71
in 20.912 s combined, exit 0. Displayed pointer baselines returned
to 7 descriptors, 2 sockets and zero background tasks. Initial versions
and a separate process table are unconfirmed in the supplied screenshots.

[D1–D9](../decisions/APPLICATION_ARCHITECTURE.md#lg-pointer-ownership)
govern this work. David approved investigating overlap while retaining
drain temporarily (D5), eight provisional requests (D6), structured
Channel cleanup (D7), termination **and** retirement barriers (D8)
and separately authorized physical discovery only (D9). Cloud work used
loopback and synthetic credentials. No equipment, Pi execution, deployment,
new pairing or private configuration changes.

## Which dependency does the drain protect?

**Recommendation for review.** Remove the blanket drain for independent
requests once the targeted equipment comparison below confirms coexistence.
There is no remaining Linux reply-routing justification. Keep the current
default until review. Preserve actual command dependencies, including the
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
  [aiowebostv](https://github.com/home-assistant-libs/aiowebostv/blob/main/aiowebostv/webos_client.py#L486)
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
PENDING until the shielded worker terminates. RETIRED and ABORTED require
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

All 15 lifecycle and 13 discovery cases restored seven descriptors, the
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

Passed 15, 13, 16, 7, 1, 8, 26 respectively (86 executions including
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

## Proposed isolated Pi qualification

For subsequent owner review only. Quiet arm64 Pi in Bash, existing private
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

Capture versions, revision, exit 0, seven OK counts above, timing, ticks,
restored identities, warnings and process check. Resolve deviations before
any other gate. No automatic physical step.

## Physical discovery proposal — do not run without separate approval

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

Review the barrier and budgets, pending drain removal, retained-session
policy and separate discovery gates. Keep both physical child ports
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
