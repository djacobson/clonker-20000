# 063 — Controlled LG pointer discovery

**Cloud only, for engineering review.** GitHub main matched
`5421b57d4f9a941047381f74bda6c74a60aa3838` (PR #67).
David approved [D1–D4](../decisions/APPLICATION_ARCHITECTURE.md#lg-pointer-ownership)
from [062](062_LG_POINTER.md). Preserve the single reader and conservative
drain, configured child destination and verified identity, healthy sessions
across ordinary transitions, zero retries and separate qualification gates.
Retention is a lifecycle decision still awaiting implementation and Linux
idle evidence. No physical pairing, configuration, credential, deployment
or equipment work here. [060](060_LG.md#owner-supervised-pi-closeout)
and [061](061_LG.md#owner-pi-closeout) remain the owner evidence.

## Implementation and limits

Only [lg_webos.py](../../clonker/devices/lg_webos.py) changed in production.
Existing registered() still yields a raw channel for standalone registration.
CONFIG pair(), rejection latch and temporary key retirement are unchanged.
Adapter.session(deadline) enters registered() and hands reads to exactly
one task after successful authentication. It fences and joins that task
before leaving the parent scope. Deadlines are absolute event loop seconds.
The caller supplies the enclosing session limit, independent of the setup
cap and individual request budgets. This avoids choosing a warm idle limit.
Nest child use inside the session and join operation callers before normal
replacement. No application router integration or retained child.

* Each generation owns a pending map and fair writer lock. Admit up to
  eight including waiters, reject overflow immediately. Reserve a future
  under a fresh generation-prefixed ID before sending. Release the writer
  after local completion. Only the requesting coroutine removes its slot
  in finally. The reader resolves once and counts unmatched, unsolicited,
  duplicate and late IDs without retaining messages. It creates no tasks
  per response. Native limits remain 8192 bytes and queue high water 4.
* A matched response needs an object payload and no error indicators.
  When present, returnValue must be true. Missing returnValue is compatible
  with the historical and simulated discovery replies. A matched error
  fails that request. Corrupt streams including duplicate JSON keys fence
  the generation and wake waiters. Cancellation during send fences control
  because delivery is uncertain. Cancellation or expiry awaiting a response
  leaves unrelated tickets intact. Nothing is replayed.
* One attempt at a time calls the same request path with
  `ssap://com.webos.service.networkinput/getPointerInputSocket`.
  The matched payload.socketPath stays local to the child scope.
  Check ownership after the reply, after WSS trust preparation and before
  yielding the upgraded channel. Invalidation revokes the attempt. An
  already started upgrade can reach the peer but a stale result cannot
  be published. No second registration or button API.
* These are internal adapter mechanisms under controlled qualification.
  Supported networking and pairing contracts are unchanged. No shared API
  or dependency changes. See [worked cases](../probes/test_pointer.py).

## Destination and transport

Match a literal ws or wss prefix for the configured mode and canonical
IPv4 followed by a colon, canonical explicit decimal port 1–65535 and
slash path. Require membership in the reviewed set for that address and
scheme. The production map is empty. Tests authorize only a bound loopback
listener for the scope. No inference from the parent port. Reject userinfo,
alternate authorities, fragments, controls, non-ASCII, whitespace, backslashes,
malformed escapes and a bare empty query marker (lost by websockets 16).
Rebuild from trusted authority and unchanged path/query. A semicolon is
allowed as URI data. No path, payload or peer text in adapter diagnostics.

Reuse [direct open_channel](../../clonker/net/websocket.py) with redirects,
proxies, wire logging and retries disabled. Both WSS roles use _trust and
explicit server_hostname `LGE TV SSG`, required verification, SSG only,
STRICT/PARTIAL_CHAIN and approved CN fallback. Test fixtures substitute
the issuer and listener ports, preserving verification. See [057](057_LG_TLS_IDENTITY.md),
[058](058_TLS.md) and [059](059_NATIVE.md). Service identity cannot distinguish
another valid television at the configured IP. WS relies on the trusted LAN.

## Peer evidence

Extended [056 Peer](../probes/simulated_lg.py) with manual discovery,
target and request observations. Reused the registration port fixture,
certificate factory and Linux owner sampling. No probe Session in the
production path. Each successful WS and WSS run saw one parent registration,
one discovery, one alternate-port child upgrade with the exact escaped
path, repeated query keys, escape case and punctuation, one controlled
text frame and normal child close. Redirect received one HTTP attempt.
Wrong-name child TLS failed certificate verification before HTTP. Neither
case opened a fallback. The debug loop reported server ConnectionResetError
on intentional handshake rejection. No ResourceWarning observed.

Invalid destinations and negative, missing, malformed and ambiguous
responses produced no child. Eight outstanding requests settled in reverse
order with unique IDs. A ninth admission failed. Tests replaced the parent
both with a reply outstanding and after validation during child trust setup.
Old responses could not claim the new generation. Parent loss during
discovery failed the request. Loss while HTTP was stalled allowed the
already initiated upgrade to finish but withheld publication. Cancellation
during upgrade left control usable. A simulated blocked send after actual
peer receipt resulted in exactly one discovery and a fenced parent.

### Cold discovery comparison

The historical [pending restriction](https://github.com/djacobson/clonker-10000/blob/c908b67/firmware/clonker/devices/lg_webos.py#L1004)
kept other replies away from a separate read loop. Here the default writer
awaits a snapshot of prior tickets with asyncio.wait while the reader runs.
The internal _overlap comparison skips just that wait. No editor switch.
Both cases observed status, status, discovery, status in order, one matched
error ahead of the older success, four ignored messages and zero pending
or admitted requests at exit. Drain held later work until discovery sent.
Overlap completed the child scope with the first response still withheld.
Cancellation and deadline tests exercised the drain before send and the
overlapping reply wait after send. Late replies were ignored and the
earlier status still completed.

Three final debug-loop runs. Times are from scheduling acquisition to the
test consuming the peer's discovery observation, including test scheduling.
A 50 ms timer window holds the first reply. Ticks count independent 2 ms
timer wakes during that window. These are illustrative, not Pi thresholds.

| Run | Drain ms | Overlap ms | Drain / overlap ticks |
|---|---:|---:|---:|
| 1 | 56.40 | 5.85 | 20 / 20 |
| 2 | 55.89 | 6.92 | 20 / 21 |
| 3 | 54.65 | 6.74 | 21 / 21 |

No evidence that drain is needed for reply routing in these Linux cases.
Keep it pending review. Local send completion, a correlated reply and a
visible equipment action are different evidence. No observations here
establish launch completion, menu readiness, ordering inside either TV,
recipe timing, or elimination of the Gremlin.

## Cloud reproduction

Linux x86-64, CPython 3.13.5, OpenSSL 3.5.7, websockets 16.0,
cryptography 50.0.0. Isolated disposable environment. From repository
root in Bash with loopback sockets allowed, all non-interactive.

```bash
uv venv --python /usr/bin/python3.13 /tmp/lg063
uv pip install --python /tmp/lg063/bin/python -r requirements.txt cryptography==50.0.0
for suite in test_lg test_tls_identity test_tls_identity.Cases.test_sequence test_den_native test_registration; do
  timeout -k 5 60 /tmp/lg063/bin/python -B -W error::ResourceWarning -m unittest -v "engineering.probes.$suite"
done
for i in 1 2 3; do
  timeout -k 5 60 /tmp/lg063/bin/python -B -W error::ResourceWarning -m unittest -v engineering.probes.test_pointer
done
```

061 passed 16 + 7 + 1 + 8 + 26 (58 executions, 57 unique).
Pointer passed 13/13 three times in 0.749, 0.727 and 0.711 s.
All 39 drains restored 7 descriptors, the same 2 socket identities and
zero background tasks. Counts include loop infrastructure. No long-term
RSS, idle, power or endurance inference. Retain [055](055_TRANSPORT_CLOSEOUT.md).

Application regression on CPython 3.12.14 started during implementation.
Run Chromium 156.0.8078.79 separately with port 9090 free, then replay
affected application tests. All non-interactive.

```bash
PYTHONPATH=.:engineering/probes timeout -k 5 480 python -B -W error::ResourceWarning -m unittest -v qualify_{010,011,014,015,022,023,025,028,030,031,033,034,035,036,037,038,039,040,041,042} engineering.probes.qualify_{046,047,048,049}
timeout -k 5 120 python -sB -m engineering.probes.browser_048
PYTHONPATH=.:engineering/probes timeout -k 5 180 python -B -W error::ResourceWarning -m unittest -v engineering.probes.qualify_{046,047,048,049}
```

390/390 passed in 199.890 s. One debug callback in qualify_022.test_unwind
took 101 ms. No established relation to the 105.47 ms Pi scheduling gap.
Chromium exited 0. Final lifecycle, persistence, CONFIG and Test Remote
replay passed 93/93 in 21.008 s. No ResourceWarning observed.

## Owner Pi procedure for subsequent review only

Not run here. As in [061](061_LG.md), use the existing private env060
and src060 on a quiet Pi. No installation or deployment. **Interactive
checkout only** requires the reviewed full 40-character lowercase PR
head SHA once, untimed, before fetching. Git may require normal SSH
authentication. **All six suites are non-interactive**, no confirmation
tokens or equipment prompts. Each has 60 s plus 5 s kill grace. Use a
fresh src063 path, stop on drift or failure. Run in Bash.

```bash
(
  set -eo pipefail
  umask 077
  unset PYTHONPATH PYTHONHOME PYTHONOPTIMIZE SSLKEYLOGFILE PYTHONASYNCIODEBUG
  cd "$HOME/clonker-20000/lgqual"
  P="$PWD/env060/bin/python"
  read -r -p 'Reviewed 40-character SHA: ' REV
  [[ "$REV" =~ ^[0-9a-f]{40}$ ]]
  test ! -e src063
  git -C src060 fetch origin refs/heads/assignment-063
  test "$(git -C src060 rev-parse FETCH_HEAD)" = "$REV"
  git -C src060 worktree add --detach ../src063 "$REV"
  cd src063
  test "$(git rev-parse HEAD)" = "$REV"
  test -z "$(git status --porcelain)"
  "$P" -I -m pip check
  "$P" -I -c 'import sys,ssl,websockets,cryptography; print(sys.version,ssl.OPENSSL_VERSION,websockets.__version__,cryptography.__version__)'
  git show af023d55cfcd593fc96f1ad0b965212ec44588ed:engineering/probes/lg_ssg.pem |
    cmp - clonker/devices/lg_ssg.pem
  for suite in test_pointer test_lg test_tls_identity test_tls_identity.Cases.test_sequence test_den_native test_registration
  do
    timeout -k 5 60 "$P" -B -W error::ResourceWarning -m unittest -v "engineering.probes.$suite"
  done
)
```

Check [061 versions and anchor](061_LG.md#owner-pi-closeout), six OK
results (13, 16, 7, 1, 8, 26), restored per-test baselines, live timer
progress and no residual suite processes or resource warnings. Record
timings, exit status, any unexpected diagnostics and revision. Keep
debug peer handshake resets separate from leaks. No automatic physical step.

## Review decisions and next assignment

* Review the drain comparison before changing D1. Keep eight provisional.
* No reviewed physical pointer port exists. Separately authorize a private
  discovery-only experiment per set using existing registration. Record
  only scheme, host match and port. Stop before child connect. Review
  actual authorities before enabling any physical child.
* With a primary RuntimeError inside the child scope, the test closed the
  real socket then injected a close-worker timeout. The primary survived
  and the transport warned "WebSocket close unresolved". This checks
  reporting, not an actual descriptor leak. During primary failure the
  caller cannot distinguish clean, aborted and unresolved worker outcomes
  through a supported structured result. closed_normally only describes
  protocol evidence. Review a minimal read-only Channel cleanup outcome
  populated after the shielded join on every exit, independent of the
  primary exception. No transport change here. Do not infer permission
  to replace from a warning or an inactive generation.
* Next qualify a retained dual-socket owner with one ordered writer,
  child receive maintenance, child-local retirement, parent fencing,
  explicit join and replacement barriers, idle measurements and fault
  regressions. Preserve zero retries and uncertain-send classification.
  Review physical behavior separately. Defer command catalog, recipe
  semantics, application integration and mixed endurance to their gates.

## Owner Pi closeout

David qualified PR #68 on December 29, 2026 on Raspberry Pi Zero 2 W,
reviewed `1afc7ace37b06b812eac5fd40326328bc61248bd`, isolated env060
and fresh src063. Exit 0. Owner-supplied evidence supersedes pending status above.

| Controlled suite | Passed | Seconds |
|---|---:|---:|
| Pointer discovery | 13/13 | 3.362 |
| LG simulation | 16/16 | 3.090 |
| TLS identity | 7/7 | 2.886 |
| Fresh-process TLS replay | 1/1 | 0.475 |
| Native TLS/WSS | 8/8 | 2.566 |
| Registration and pairing | 26/26 | 8.533 |
| Combined executions | 71/71 | 20.912 |

Drain 92.56 ms, overlap 29.28 ms, reduction 63.28 ms (about 68.4%).
Both advanced the independent timer 12 times. Cloud three-run means
55.65 and approximately 6.50 ms. Displayed pointer drains restored
seven descriptors, two sockets and zero background tasks. Visible TLS
and registration baselines returned, with normal upgrades and closes.
Expected negative diagnostics did not fail the suites. Screenshots did
not independently capture initial version output or a separate process
table after testing. No physical interaction, deployment, pairing or
private configuration changes. See [064](064_LG_POINTER_LIFECYCLE.md)
for approved D5–D9 and follow-up.
