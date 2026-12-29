# 068 — Peaceful Coexistence

**Historical 068 protocol, superseded by [069](069_VINES.md).** The [historical direct reader](062_LG_POINTER.md)
could steal another response. [Linux](../../clonker/devices/lg_webos.py)
routes by generation-scoped ID through a single parent reader. Neither
that historical hazard nor [simulated speedups](064_LG_POINTER_LIFECYCLE.md)
establishes LG equipment behavior. See owner closeout below for subsequent runs.

## Two independent comparisons

Use one ordinary, unsubscribed `ssap://audio/getVolume` per comparison.
This standard webOS audio getter needs no input, channel, app selection
or active playback and changes neither volume nor mute. Both registration
manifests request CONTROL_AUDIO. WS versus WSS changes transport only.
Require a successful correlated integer volume (flat or within volumeStatus)
on that firmware in the drained baseline before authorizing overlap. Model
support remains to be confirmed. Stop on denial or unfamiliar shape.
Never record the value or request additional permissions.

[Probe](../probes/discover_lg.py) and [instrumentation](../probes/coexist.py)
use the same production session, fair writer, eight-ticket limit, deadlines,
endpoint checks, TLS and retirement. No replacement reader or transport.

1. Fresh generation, begin getter, await local send, call prepare with
   drain. Expect status then discovery. Observe one second quiet and close.
2. Separately authorized fresh generation, repeat with only the internal
   cold drain bypassed. Accept either reply order. Validate both bodies
   and original sockets before READY. No menu launch.
3. After READY start a fresh getter, then the first warm button on local
   status send. Wait for both outcomes before the observation gate.
   The second button is an ordinary retained dismissal after confirmation.
   A failure can leave a visible effect. Never resend. Compare with
   [067](067_LG_PHYSICAL_POINTER.md#owner-closeout) for ordinary reuse.

### Evidence limits

Correlation records use locally generated IDs and generation, ticket
completion order from callbacks on the production reader's futures and
monotonic ms from each getter trial start. Require distinct IDs, correct
roles, no pending tickets and successful production endpoint validation.
Status_ms includes admission through reply. Discovery_ms on endpoint
includes the getter launch and possible drain from registration completion.
Use discovery_sent_ms to distinguish launch from response. Operation_end_ms
includes readiness or the first button call and logging. Local send excludes
the subsequent getter wait. Timing includes instrumentation.

Linux TCP_INFO (native UAPI bytes_received at 128, notsent_bytes at 144,
data_segs_in/out at 152/156) samples parent before status and immediately
after discovery send or after the warm button. Require TCP payload output
growth for each send on its own socket, clear local write buffers and zero
new parent inbound payload segments and bytes through that second sample.
This is evidence at the sending host TCP boundary, below TLS and local
reader buffering. It cannot establish NIC departure time, simultaneous TV
processing or even cross-socket arrival order. Unrelated inbound data or
a fast response can obscure overlap. **False tcp_overlap means unproven**
even with an outstanding ticket, correct results and exit 0. Record cold
and warm separately. Never stall reads to manufacture a pass. Only the
controlled peer can directly attest to receipt before replying.

## Anticipatory preparation review (D11)

[Dispatcher](../../clonker/actions.py) computes due from ACCEPTED plus
wait_after_ms before cleanup. The continuation returns to the Dumb Queue
tail even at zero wait. Other work may intervene. Acceptance proves no
focus or menu state. Keep the existing due time, ordering, room snapshot
and ordinary eligibility checks even if preparation finishes early.

* G1 Picture Cycle starts with pointer MENU. Its 500 ms wait follows
  acquisition. Subsequent steps already reuse the child. No first-use
  saving within this recipe.
* C6H historically launches Quick Settings by SSAP then waits 750 ms
  before DOWN. Discovery requires registration, and upgrade requires the
  validated endpoint. Neither consumes a launch result. Firmware focus,
  setup side effects and coexistence with a launch remain unverified.
  A getter cannot settle those questions. On 067's single cold sample,
  hiding 75.61 ms might save roughly 74 ms versus first warm preparation.
  Registration already belongs to the launch. With retained sockets
  the observed warm checks cost only 0.63–1.61 ms across both TVs.
* **Defer.** Production prepare holds the writer through upgrade and could
  delay unrelated work. Measure real cold frequency and first-button delay
  after integration. If justified and separately approved, examine one
  adapter-owned prepare during the accepted launch wait using the existing
  session and absolute budget. Never schedule a button or extend the wait
  to pay for setup. A late setup could still delay actual send. Recheck
  readiness at dispatch. Avoid duplicate acquisition. Cancel and join
  speculative work on abandonment or ownership change, preserve healthy
  shared sessions under D3/D14, fence lost generations and honor retirement
  barriers. Surface failed preparation and stop the affected sequence
  without automatic retry or replay. No new dispatcher or dependency graph.

## Controlled cloud

Linux loopback, no operator or TV. Repeat [066 cloud commands](066_LG_PHYSICAL_CONNECTION.md#controlled-linux-results)
using /tmp/lg068. Python 3.13.5, websockets 16.0, cryptography 50.0.0.
Sandbox required socket access. Lifecycle 38, pointer 13, LG 16,
TLS identity 7 plus one repeat, native 8, registration 26. All 109/109
executions passed, exit 0. Application 046–049 on 3.12.14 passed 93/93.

[Lifecycle tests](../probes/test_lifecycle.py) hold the baseline reply
for at least 40 ms and check discovery has not arrived. For each overlap
trial the peer receives both requests before replying in the indicated
order. It receives the first exact button before releasing warm status.
One registration, discovery and child per generation. Exact second button,
no extras, child first, both retired and task/socket/descriptor baselines
restored (outer 7 descriptors, 2 sockets, 0 background tasks). Malformed
status stops before READY. A separate paused reader with the response
already received and ticket unresolved correctly reports no TCP overlap.

IDs below omit the common clonker-generation prefix. S = status, D =
discovery. Times in ms from each phase start. The deliberately different
peer gates make these ordering checks unsuitable for speed comparisons.

| Link | Generation | Phase | S/D IDs | Replies | S complete | D sent or warm end | TCP overlap |
|---|---|---|---|---|---:|---:|---|
| WS | 66 | drain | 67/69 | S D | 44.615 | 45.561 | False |
| WS | 70 | overlap | 71/73 | S D | 3.45 | 1.714 | True |
| WS | 70 | warm | 74 | S | 4.521 | 2.6 | True |
| WS | 75 | overlap | 76/78 | D S | 89.442 | 2.922 | True |
| WS | 75 | warm | 79 | S | 2.637 | 1.016 | True |
| WSS | 80 | drain | 81/83 | S D | 43.822 | 44.201 | False |
| WSS | 84 | overlap | 85/87 | S D | 3.468 | 1.793 | True |
| WSS | 84 | warm | 88 | S | 2.531 | 1.293 | True |
| WSS | 89 | overlap | 90/92 | D S | 3.579 | 1.786 | True |
| WSS | 89 | warm | 93 | S | 3.042 | 1.408 | True |

## Isolated Pi setup

| Input | Time | Observe | LG remote | If different |
|---|---|---|---|---|
| Reviewed 068 SHA (full lowercase hex) | Untimed | Approved branch tip | None | Stop on mismatch |

Use a fresh private Bash TTY on the quiet ARM64 Zero 2 W. No tracing,
recordings, installs, deployment or file edits. Keep this shell. Setup
is interactive for the **visible reviewed 40-character lowercase Git SHA**
(untimed, no TV tokens). Git authentication may prompt independently.
No TV access. Require matching SHA, detached clean src068, UTC, dependency
checks, anchor comparison and setup exit 0. Stop on any failure or drift.

```bash
set +x
Q="$HOME/clonker-20000/lgqual"
P="$Q/env060/bin/python"
read -r -p 'Reviewed 068 SHA: ' REV
check068() {
  [[ "$REV" =~ ^[0-9a-f]{40}$ ]]
  test "$(git rev-parse HEAD)" = "$REV"
  test "$(git rev-parse --abbrev-ref HEAD)" = HEAD
  test -z "$(git status --porcelain)"
  test "$(dpkg --print-architecture)" = arm64
  test "$(timedatectl show -p NTPSynchronized --value)" = yes
  git rev-parse HEAD
  date -u
  "$P" -I -m pip check
  "$P" -I - <<'PY'
import ssl, sys
from importlib.metadata import version
assert sys.version_info[:3] == (3, 13, 5)
assert ssl.OPENSSL_VERSION.startswith("OpenSSL 3.5.10 ")
assert version("websockets") == "16.0" and version("cryptography") == "50.0.0"
PY
  git show af023d55cfcd593fc96f1ad0b965212ec44588ed:engineering/probes/lg_ssg.pem |
    cmp - clonker/devices/lg_ssg.pem
}
(
  set -eo pipefail
  umask 077
  cd "$Q"
  [[ "$REV" =~ ^[0-9a-f]{40}$ ]]
  test ! -e src068
  git -C src060 fetch origin refs/heads/assignment-068
  test "$(git -C src060 rev-parse FETCH_HEAD)" = "$REV"
  git -C src060 worktree add --detach ../src068 "$REV"
  cd src068
  check068
)
echo "setup exit $?"
```

Define once, non-interactive. No connection on definition. The probe uses
`$HOME/clonker-20000/lgqual/private/060/config.json` automatically.
Before prompts it requires an existing owner-only regular primary and
private target profile, rejects symlink files, checks profile directory
ownership and permissions, token, private IPv4, exactly one matching
configured LG host and port and a valid saved key. No backup fallback.
Never print the primary or credentials.

```bash
trial068() (
  set -eo pipefail
  umask 077
  ulimit -c 0
  unset PYTHONPATH PYTHONHOME PYTHONOPTIMIZE SSLKEYLOGFILE PYTHONASYNCIODEBUG
  cd "$Q/src068"
  check068
  timeout --foreground -k 5 210 "$P" -EsBu -m engineering.probes.discover_lg "$1" "$2"
)
```

### Controlled Pi first

Non-interactive, no tokens or TV access. Require each exit 0 and restored
baselines. Each suite gets 60 s then 5 s kill grace.

```bash
(
  set -eo pipefail
  cd "$Q/src068"
  unset PYTHONPATH PYTHONHOME PYTHONOPTIMIZE SSLKEYLOGFILE PYTHONASYNCIODEBUG
  check068
  for suite in test_lifecycle test_pointer test_lg test_tls_identity test_tls_identity.Cases.test_sequence test_den_native test_registration; do
    timeout -k 5 60 "$P" -EsB -W error::ResourceWarning -W error::DeprecationWarning -m unittest -v "engineering.probes.$suite"
  done
)
echo "controlled exit $?"
```


## Physical gates for David only

After controlled success obtain explicit approval for the getter and
each exact sequence. **Authorize each invocation separately** per TV and
stage. Require that TV's baseline pass before coexistence. No batch runs.
Use trusted LAN, verify address and target privately, original remote
available, stable benign viewing, no dialogs or competing controllers.
Before and after each inspect `ps -eo pid,comm` and
`systemctl --no-pager list-units --type=service --state=running` privately.
No competing automation or residual probes. Confirm final TV state.

Canonical private TTY, Enter after each fresh token, no typeahead.
Stop means STOP at a prompt or Ctrl-C once, allow retirement, never
consent to pairing. Restore manually after stop. No retry or substitute.
Stop on unexpected effects, lost focus, timeout, missing evidence,
uncertainty or nonzero exit. Record operator timeout separately from
transport failure. No further gates pending review after failure.

START permits registration (8 s budget), getter and cold prepare
(shared 5 s). Baseline session 15 s with one second quiet. Coexistence
session 115 s including observations, first getter/button pair 2 s
and dismissal 2 s, one second quiet before first confirmation.
Allow 3 s shutdown. Outer watchdog 210 s plus 5 s kill grace after
preflight. Confirm promptly before menus self-dismiss.

Keep UTC, SHA, target, sanitized events, observations and shell status.
Require expected scheme/port, host and path checks, both TLS true on
Den, same generation and both open, no extra connections or discovery,
local outcomes plus independent visible confirmations where applicable,
child_first confirmed, both retired, restored true and exit 0.
Require baseline status first with inbound data before discovery.
Score cold and warm overlap separately using the evidence limits above.
No raw URLs, addresses, contents, private listings, credentials or peer
errors. David reviews evidence from both sets before any D10 change.
D11 implementation and launch-specific experiments need separate approval.

### Sunroom G1 WS 3000 — BASELINE

| Token in order | Time | Observe or verify | LG remote | If different |
|---|---|---|---|---|
| SUNROOM-G1 | 30 s | Correct awake TV and profile | Observe only | Stop |
| BASELINE | 30 s | Approved stage, stable viewing, no overlay | Observe only | Stop |
| START | 15 s | Safe to connect, expect no visible change | Observe only | Stop |

```bash
trial068 --baseline sunroom
echo "sunroom BASELINE exit $?"
```

### Sunroom G1 WS 3000 — COEXIST

| Token in order | Time | Observe or verify | LG remote | If different |
|---|---|---|---|---|
| SUNROOM-G1 | 30 s | Correct awake TV and profile | Observe only | Stop |
| COEXIST | 30 s | Approved stage, stable viewing, no overlay | Observe only | Stop |
| START | 15 s | Safe to connect, expect no visible change | Observe only | Stop |
| READY | 30 s | Quiet setup, menu closed, allow MENU | Observe only | Stop |
| OPEN | 30 s | Quick Settings still open untouched, allow MENU | Observe only | Stop |
| CLOSED | 30 s | Original viewing restored | Observe only | Stop |

```bash
trial068 --coexist sunroom
echo "sunroom COEXIST exit $?"
```

### Den C6H WSS 3001 — BASELINE

| Token in order | Time | Observe or verify | LG remote | If different |
|---|---|---|---|---|
| DEN-C6H | 30 s | Correct awake TV and profile | Observe only | Stop |
| BASELINE | 30 s | Approved stage, stable viewing, no overlay | Observe only | Stop |
| START | 15 s | Safe to connect, expect no visible change | Observe only | Stop |

```bash
trial068 --baseline den
echo "den BASELINE exit $?"
```

### Den C6H WSS 3001 — COEXIST

| Token in order | Time | Observe or verify | LG remote | If different |
|---|---|---|---|---|
| DEN-C6H | 30 s | Correct awake TV and profile | Observe only | Stop |
| COEXIST | 30 s | Approved stage, stable viewing, no overlay | Observe only | Stop |
| START | 15 s | Safe to connect, expect no visible change | Observe only | Stop |
| READY | 30 s | After quiet setup open Quick Settings, verify top-level non-editing focus with harmless row below, allow DOWN | Use physical LG remote to open only | Stop |
| MOVED | 30 s | Focus moved one row only, list still open, allow BACK | Observe only | Stop |
| CLOSED | 30 s | Original viewing restored | Observe only | Stop |

```bash
trial068 --coexist den
echo "den COEXIST exit $?"
```

## Owner closeout

December 29, 2026, Raspberry Pi Zero 2 W. Qualified
`b5f4b9db8005875e7c0a4b7b2f5548a0c4147256`, merged via
[#73](https://github.com/djacobson/clonker-20000/pull/73) at
`49ada209dc6d4bb97b79d6b5514fb85406f8d80a`. Controlled 109/109
(108 unique plus fresh-process replay), exit 0, visible baselines restored,
no residual processes reported. Discovery drain/overlap 92.45/34.01 ms,
12 independent ticks each. WS cold 59.46 ms, warm 6.90/6.99/6.89 ms.
WSS cold 79.36 ms, warm 7.48/7.46/7.53 ms.

All four separately authorized physical trials passed first attempt.
Single observations in ms. Combined time moved in opposite directions
across models. These samples establish coexistence, with no statistical
performance conclusion.

| Cold | Sunroom baseline | Sunroom overlap | Den baseline | Den overlap |
|---|---:|---:|---:|---:|
| Registration |68.02|63.52|110.69|122.11|
| Volume sent |1.666|1.471|1.231|1.547|
| Volume complete |21.285|18.834|16.684|14.091|
| Discovery sent |22.330|3.050|17.593|3.238|
| Discovery phase |32.29|20.22|25.86|18.77|
| Child connection |50.58|52.83|58.30|72.67|
| Combined |82.833|73.018|84.146|91.409|

| Warm overlap | Sunroom | Den |
|---|---:|---:|
| Volume sent |1.622|2.127|
| Pointer complete |4.707|5.534|
| Volume complete |13.612|11.319|
| Preparation 1 |1.36|1.18|
| Local send 1 |0.83|1.21|
| Preparation 2 |0.55|0.77|
| Local send 2 |0.82|1.08|

Both undisturbed baselines reported tcp_overlap=false. Both cold and
both warm overlap observations had status_tx=true, operation_tx=true,
tcp_overlap=true, parent_rx_segments=0 and parent_rx_bytes=0. David
confirmed Sunroom MENU/MENU and Den DOWN/BACK visibly. Each retained
both generations without extra registration, discovery or child connect.
Den verified both TLS sockets. All four confirmed child-first retirement,
resource restoration and exit 0. D10 condition satisfied.
