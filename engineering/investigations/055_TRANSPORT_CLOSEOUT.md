# 055 — Transport closeout and LG equipment preparation

**Proceed to isolated LG qualification tooling. Hold production promotion
for retention evidence and review.** The Pi supports the Linux transport
direction. Neither TV has been tested here. The historical Den stalls,
execution-context EINVAL and second TLS allocation failure remain open.

## Pi regression reference

Owner-supplied summary of `qual054-20261228T220600.tgz`. I did not inspect
the archive. Interpret against [054](054_PI_TRANSPORT.md) and the
[053 workload](053_STANDALONE_TRANSPORT.md#workload-and-interpretation)
at main `2fa5271`. No independent reconstruction of samples or tails.

Raspberry Pi Zero 2 W ARM64, Debian 13.8 Trixie, Linux
6.18.65+rpt-rpi-v8, Python 3.13.5, OpenSSL 3.5.10, websockets 16.0,
cryptography 50.0.0, cffi 2.1.1 and pycparser 3.12. Binary installation
succeeded and pip check found no broken requirements.

All 15 runs exited 0, including raw TLS, WS and WSS fault matrices,
full/light comparisons, both framed persistent performance runs and
three churn blocks per transport. Owner log search found no reported
excursions, long-gap alerts, warnings or tracebacks. Expected verification
errors, refused or stalled operations, malformed frames, cancellations,
injected allocation/write errors and forced cleanup exercise containment.
No spontaneous failure reported. Exit status alone cannot establish latency.

Full WSS reported 1,540 TCP connections, 1,400 upgrades, 1,300 TLS 1.3
sessions and 1,380 PONGs. TCP, upgrades and PONGs agree with 054.
[trial](../probes/qualify_053.py) counts TLS version only after client open
returns, including upgrade for WSS. Peer upgrade counts include adverse
handshakes. These are different observation points. Subtraction cannot
measure spontaneous TLS loss.

### Controlled local peer, milliseconds

| Operation | WS | WSS |
|---|---:|---:|
| TCP connection | 1.771 | 2.284 |
| Transport establishment | 1.177 | 14.291 |
| WebSocket upgrade | 2.599 | 5.952 |
| Total setup | 5.587 | 22.546 |
| Cold through first matched response | 6.837 | 24.572 |
| Warm local send | 0.175 | 0.353 |
| Warm matched response | 0.844 | 1.650 |
| Match after five minutes silent | 1.881 | 2.991 |

[Performance](../probes/qualify_054.py) reports medians over 100 fresh
connections with prepared contexts and 500 warm exchanges. Last row is
one exchange per scheme. Transport includes asyncio setup and any TLS
before upgrade. Total medians needn't sum. Warm local and matched both
start at send. The latter requires the unique echo. Even the synthetic
pointer echoes. No LAN, SSAP, real button acknowledgement or TV timing
can be inferred. WSS cold through echo cost about 15 warm exchanges.

| Scheduler | TLS | WS | WSS |
|---|---:|---:|---:|
| Observations across blocks | 89997 | 89997 | 89997 |
| Final block p99 lateness (ms) | 1.230 | 1.229 | 1.226 |
| Worst gap across blocks (ms) | 21.359 | 22.080 | 21.730 |

Each block runs 500 healthy concurrent-role pairs sequentially, then
**ten minutes of idle drain**. The 89,997 ticks fit three 29,999-sample
drains at 20 ms. Treat these as drain references pending raw row review.
Active matrix tickers print separately. Do not pool or claim an active
maximum from these numbers. Retain 054 review thresholds of p99 lateness
above 20 ms or gap above 100 ms. Pi results encourage further work
without explaining the cloud outliers.

| Ten-minute WSS idle control, no client traffic | Full | Lightweight |
|---|---:|---:|
| Tick observer seconds | 17.937 | 1.099 |
| Final sampled process CPU % | 4.58 | 1.37 |
| p99 lateness (ms) | 1.930 | 1.224 |

Full reads schedstat per tick and samples each second. Light omits
schedstat and samples every five seconds. CPU is a final interval on a
one-core scale. Observer seconds exclude some hooks. Prefer light routine
evidence and targeted full traces. Compare like modes and workloads.

| Approximate RSS (MiB) | TLS | WS | WSS |
|---|---:|---:|---:|
| Baseline | 43.09 | 43.09 | 43.08 |
| 10 min drained | 47.47 | 46.62 | 63.12 |
| 20 min drained | 47.52 | 46.60 | 66.61 |
| 30 min drained | 47.52 | 47.57 | 68.50 |
| Post-diagnostic GC | 47.52 | 47.66 | 65.91 |
| Final objects collected (count) | 0 | 2134 | 777 |

Times count cumulative drain only. All returned to seven fd entries
(including the listing fd). Process swap and uncollectable counts were
zero. About 228 MiB system memory remained available after WSS churn.
WSS tracked counts were 14 ClientConnection and 14 SSLObject before
collection and empty afterward. These counts are snapshots of selected
types, not deltas, matched pairs or a breakdown of all 777 objects.

## What can survive close?

### Source findings

- [053 run and trial](../probes/qualify_053.py) keep numeric timing
  lists and scalar counters per run. Expected exceptions become class
  names and selected codes. No exception or traceback history. Churn
  excludes injected faults. [Peer](../probes/peer_053.py) holds accepted
  tasks per trial until release and gather, aborting writers in finally.
  TaskGroup joins roles. The interrupt task is cancelled and joined.
  The run stops its ticker and sink on normal return.
- [054 Monitor](../probes/qualify_054.py) strongly keys active tasks
  until the final mark removes them. Phase history contains labels.
  The GC callback is removed in finally. Prepared contexts persist by
  design. Block and rest lists go out of scope before drained checks.
  Performance timings and heartbeat futures live in a separate run.
  inspect_growth drops the gc.get_objects list before collecting.
  No accumulating connection root found on the successful churn path.
- websockets 16.0 [Connection](https://github.com/python-websockets/websockets/blob/16.0/src/websockets/asyncio/connection.py)
  stores a LoggerAdapter whose extra websocket points back to self.
  This cycle exists even without messages being logged. connection_lost
  closes the assembler, aborts pings, cancels keepalive and resolves
  the close waiter. It leaves the logger and transport references.
  Stored receive exceptions can also retain frames until released.
- In [asyncio sslproto](https://github.com/python/cpython/blob/v3.13.5/Lib/asyncio/sslproto.py)
  the application transport references SSLProtocol, which uses
  SSLContext.wrap_bio with two MemoryBIOs. Losing the TCP connection
  clears application references on the protocol. A surviving client
  can still reach TLS state through its transport. TLS shutdown and
  eventual release of the Python wrapper and native SSL resources are
  distinct. See [CPython _ssl](https://github.com/python/cpython/blob/v3.13.5/Modules/_ssl.c)
  and [SSL_free](https://docs.openssl.org/3.5/man3/SSL_free/).
  Local inspection used installed websockets 16 and CPython 3.12.14
  sslproto. The linked target sources are references for version checks.
- Normal ownership checks cover fd, socket and unfinished task counts,
  including after drain. They cannot detect owner substitution. The
  [client](https://github.com/python-websockets/websockets/blob/16.0/src/websockets/asyncio/client.py)
  aborts failed upgrades. The harness closes remaining raw sockets,
  closes returned channels under 120 ms then aborts on expiry and awaits
  closure. Raw failures abort before writer close. **No blanket cleanup
  guarantee**. Listener/socket preparation precedes trial protection,
  post-abort waits depend on the outer watchdog, and cancellation or
  another cleanup error can skip peer release, final marks or run-level
  sink/ticker teardown. A failed task can retain its traceback. Successful
  process exits do not test every interruption. Require nested finally
  protection, explicit ownership transfer, bounded joins and secondary
  cleanup evidence under repeated cancellation before production use.

### Interpretation

A collectible client cycle is demonstrable. Ordinary allocation-triggered
cyclic GC can leave older cycles through quiet intervals. The final
collection supports this explanation without identifying each object's
path or when automatic collection would have run. A cloud x86-64
Python 3.12.14/OpenSSL 3.5.8 `qualify_054 churn wss --quick` completed
with six of each type, 408 collected and empty counters afterward.
This checks mechanism only.

WSS gained 20.04, 3.49 then 1.89 MiB and remained 22.83 MiB above start
after collection. Python arenas, native TLS buffers, context caches and
libc fragmentation or retained pages could contribute. RSS cannot
attribute bytes or exclude a native leak. Raw TLS alone grew less.
Neither a leak nor a plateau is established. A retained parent and
child should sharply reduce allocation turnover while keeping two live
stacks. Measure that steady cost and reconnect bursts separately. This
process includes both endpoints and diagnostics. No production GC,
expiry, pacing or allocator change follows.

## One targeted Pi check before promotion

Look for flattening across eight equal WSS blocks in one process.
Omit long drains already covered and sample tracked clients between
blocks. Compare within this series because sampling itself allocates.
Use 054's unchanged disposable checkout and pinned env after checking
revision and platform. If removed, repeat only [054 preparation](054_PI_TRANSPORT.md#owner-procedure-after-review)
through pip check on reviewed main. Quiet Pi, Bash in dedicated tmux,
procfs, no production environment. Allow roughly 10–45 minutes plus
setup, 60 minute cap. Non-interactive, no tokens, deadlines for owner
input or TV effects. Run once after review.

```bash
umask 077
Q="$HOME/clonker-20000/qual054"
(
  cd "$Q/src" || exit 1
  log=$(mktemp "$Q/logs/plateau055.XXXXXX") || exit 1
  echo "$log"
  git rev-parse HEAD >"$log" || exit 1
  env -u PYTHONPATH -u PYTHONHOME -u PYTHONOPTIMIZE -u SSLKEYLOGFILE \
    timeout -k 10s 60m "$Q/env/bin/python" -sBu -W always::ResourceWarning - >>"$log" 2>&1 <<'PY'
import asyncio, gc
from engineering.probes import qualify_054 as q

async def test():
    roots = q.identities("A"), q.identities("B")
    baseline = q.checkpoint("baseline")
    for i in range(1, 9):
        print("block", i)
        await q.matrix.run("wss", 0, 500, roots, pairs_only=True)
        assert q.checkpoint("closed") == baseline
        print("tracked", sum(isinstance(x, q.matrix.ClientConnection)
                             for x in gc.get_objects()))
    q.matrix.inspect_growth()
    assert q.checkpoint("diagnostic") == baseline
    print("COMPLETE")

asyncio.run(test())
PY
  rc=$?
  echo "exit=$rc" >>"$log"
  tail -8 "$log"
  exit "$rc"
)
tar -C "$Q" -czf "$Q/plateau-$(date -u +%Y%m%dT%H%M%S).tgz" logs
```

Require COMPLETE, exit 0, eight blocks each with 1,000 TCP, upgrades
and messages and 3,000 PONGs, baseline owners, no warnings, swap-in-use
by process, uncollectables or timer breaches, and empty final counters.
Proposed screening criterion after warmup, last four closed VmRSS values
within 2 MiB range and no sustained rise in RSS or tracked counts.
This band would flag continuation of the last observed ~1.9 MiB/block
over three intervals. Review borderline results and falling MemAvailable.
If growth persists hold promotion and separate Python allocation traces
from native memory accounting before prescribing changes. The shortened
two-pair per block command passed locally. Full Pi run outstanding.

Stop on pressure or error with Ctrl-C. Archive partial logs too. Verify
`pgrep -af '[q]ual054/env/bin/python'` shows no probe. Keep archive
privately outside the disposable tree before retiring it per 054.
Restart only in a fresh process after review.

## Transport recommendation for review

Retain [052 division of responsibility](052_LG_WEBOS.md#linux-alternatives-and-division-of-responsibility)
and [053 recommendations](053_STANDALONE_TRANSPORT.md#recommendation-and-next-gate)
within [application architecture](../decisions/APPLICATION_ARCHITECTURE.md).
No contract approval implied.

- Use native asyncio TCP and TLS streams with Python ssl/OpenSSL.
  Share immutable-in-use context preparation by trust and identity,
  verification evidence, deadlines and disposal conventions. Replace
  contexts on rotation. Defer a shared TLS module until repeated needs
  justify it. Pass context and expected identity directly to WSS.
  Leave handshake, BIOs, buffering and shutdown machinery to libraries.
- Prefer websockets.asyncio for upgrade, masking, fragmentation,
  control frames and close. Version 16.0 is the candidate future runtime
  dependency. Standard asyncio and ssl come with Python. cryptography,
  cffi and pycparser serve disposable qualification identities only.
  No runtime install or dependency change here.
- Shared WS responsibilities include explicit endpoint, no proxy,
  redirect or reconnect loop, compression off initially, one reader
  and serialized writes per role. Start qualification with 053 limits
  (8192-byte messages and write high water, four queued frames high
  water). Check actual LG sizes. Watermarks provide backpressure,
  not hard total memory bounds. Bound application admission too.
  Preserve absolute monotonic budgets across phases, independent close
  deadline, abort and bounded join. Propagate cancellation after cleanup.
  Retire uncertain streams. Do not recreate polling, frame caches or
  CircuitPython pacing.
- Record generation, role, phase, elapsed and overdue time, local handoff,
  fault class and sanitized code, cleanup result and unresolved owners.
  Separate pre-send failure, trust/auth refusal, protocol rejection,
  backpressure, timeout, cancellation and possible delivery. Never replay
  uncertain work. LG owns trust choices, credentials, pairing, retention,
  SSAP and recovery. Reuse healthy parent and child within one endpoint,
  credential and configuration generation. Fence old callbacks and
  close child before parent. Idle policy awaits equipment evidence.
- Keep response matching inside LG. Preserve local completion as recipe
  wait origin, distinguish prediction from confirmation and let unrelated
  work and owed releases proceed. Stop affected suffix on rejection or
  uncertainty. Review any timing contract change separately. No global
  response barrier or added Dumb Queue state.

## Equipment gates and proposed 056 scope

Follow the [chapter roadmap](../decisions/CHAPTER_ROADMAP.md) and
[10000 production and failure trace](052_LG_WEBOS.md). **056 should
build only an isolated simulated peer and credential-free inspection
runner**, test wrong targets, trust failures, redirects, cancellation
and redaction, and validate the operator procedure. Review before
authorizing either connection. Follow with separately reviewed private
registration, association and pointer experiments, then supervised
commands. Defer production integration until those results and retention
review. Preserve one LG design with two independent scorecards.

### Order and acceptance per set

1. Inspect Sunroom G1 WS 3000 first, then Den C6H WSS 3001. Verify
   intended address out of band. Test TCP and credential-free upgrade
   only where trust permits. For Den collect chain, leaf fingerprint,
   SAN/IP, validity against synchronized clock, SNI behavior, protocol,
   cipher and verification codes. Compare default verification and the
   historical LGE SSG intermediate in an isolated context, recording
   STRICT and PARTIAL_CHAIN. Unverified inspection ends at TLS.
   Require explicit owner acceptance of G1 plaintext on isolated LAN.
   Require verified chain, dates and endpoint identity on Den. On name
   failure stop for separate approval of independently authenticated
   per-endpoint pin, storage and rotation with narrow name exception.
   Check before upgrade including child. No trust on first use, automatic
   pin replacement, global bypass or downgrade.
2. Back up keys privately. Quiesce competing controllers. On a fresh
   parent use existing key, PROMPT and forcePairing false, historical
   short G1 or extended signed Den manifest. Check registered type and
   ID behavior, reject mismatch, stop on prompt or refusal, preserve key.
   Repeat after process restart. Only by separate owner choice use
   keyless forced pairing with extended manifest, exclusive session,
   one approval and nonempty returned key. Keep result private for
   explicit take and later registration. No automatic save or revocation.
3. Establish five cold registrations with first read-only audio status
   query and ten warm queries on one parent. Record TCP, TLS, upgrade,
   register, local send and correlated response separately. Install
   generation/ID waiter before send, bound outstanding work (historical
   eight), settle once. Reject error or explicit returnValue false.
   Exercise absent flag, unsolicited, duplicate, missing, wrong and late
   IDs on simulation first. Confirm reversible mute/restore visibly at
   safe volume. A matched reply alone cannot pass a screen check.
4. Drain pending requests before first matched
   `ssap://com.webos.service.networkinput/getPointerInputSocket`.
   Validate payload.socketPath against original normalized IP, scheme,
   port and slash path. Reject userinfo, fragments, redirects, alternate
   host or downgrade. Keep opaque path/query private. Open separately
   without registering again. Compare discovery and first button with
   repeated buttons on retained child while parent stays live. Send
   `type:button\nname:<BUTTON>\n\n` as UTF-8. Score local handoff and
   visible action separately. No pointer reply assumed.
5. Compare first query and safe menu open/close after 2, 10, 25, 50,
   65, 300 and 1800 s idle. Record actual generations, PING/PONG,
   remote closes and fresh setup separately. Locally disconnect parent
   before discovery and child after one navigation step in separate
   trials. Require stopped suffix, no automatic replay, invalidated
   child, bounded cleanup and successful new work after manual restore.
6. Observe three complete [historical Picture Cycles](003_DEVICE_PROTOCOLS.md#picture-cycle-is-menu-navigation)
   per set. Record input, firmware, focus, initial and final mode, step
   times and UI exit. From closed menus use G1 MENU, RIGHT, ENTER,
   RIGHT, MENU with post-send waits 500/250/250/500/0 ms. Den launches
   com.webos.app.quicksettings via ssap://system.launcher/launch,
   then DOWN, DOWN, ENTER, RIGHT, BACK, BACK with waits including launch
   750/250/250/500/750/250/0 ms. Require exactly one visible advance
   and clean exit each time. Inspect before any manual retry.
7. Later require [052 integrated gate C](052_LG_WEBOS.md#c--integrated-application)
   in an isolated application copy. Reproduce G1D timing in RUN with
   Roku and Den, then extended mixed Denon/Roku and both LG rooms,
   idle recovery, CONFIG refreshes, Test Remote, saves, replacement,
   releases and shutdown. Compare scheduler tails, CPU, RSS, tasks,
   sockets and fds through drain with [050](050_PI_SAFARI.md#pre-lg-baseline).
   Repeat with physical controls and Flight Recorder when available.
   Integration requires its own reviewed workload and runbook after
   implementation. Standalone success cannot close the Gremlin.

### Future operator contract, unavailable in 055

These are proposed exact invocations for later tooling. **Do not run
now.** Each stage requires reviewed code and separate authorization.
Use a private disposable Pi checkout at `$HOME/clonker-20000/lgqual/src`,
sibling env with 054 pins, logs directory mode 700 and owner-only sibling
private directory with reviewed target profiles, separate trust records
and keys. Inspection must work with no keys present. No production
paths, listener or environment. Use SSH Bash under tmux with TV in sight,
physical remote ready and safe audio. Record initial settings.

Every invocation is interactive. First enter `SUNROOM-G1` for sunroom
or `DEN-C6H` for den within 30 s, then the case token below within
30 s, then `START` within 15 s. Mismatch or timeout aborts before I/O.
Only pair permits TV approval within 45 s of register send. For visible
checks enter `PASS` within 60 s after each requested observation only
if correct, otherwise `STOP`. For interruption restore manually before
`PASS`. No input deadline during idle countdowns.

| Case | Second token | Allow per set | Expected observation |
|---|---|---|---|
| inspect | INSPECT | 2 min | No menu or prompt |
| register | REGISTER | 2 min | No prompt, repeat in fresh process |
| pair (optional) | PAIR | 3 min | One permission prompt, approve only intended controller |
| exchanges | CONTROL | 5 min | Status reads unchanged, mute then restore |
| pointer | CONTROL | 3 min | Menu opens and closes twice |
| idle | CONTROL | 45 min | Quiet intervals then menu checks |
| disconnect | CONTROL | 5 min | Interrupted menu sequence stops, restore then verify fresh query |
| picture-cycle | CONTROL | 5 min | Observe each of three advances |

Run one line at a time after defining the helper. Stop between gates.
Skip pair unless expressly requested and repeat register after pairing.

```bash
umask 077
run_lg_qualification() (
  cd "$HOME/clonker-20000/lgqual/src" || exit 1
  log=$(mktemp "../logs/$1-$2.XXXXXX") || exit 1
  echo "$log"
  git rev-parse HEAD >"$log" || exit 1
  set -o pipefail
  env -u PYTHONHOME -u PYTHONPATH -u PYTHONOPTIMIZE -u SSLKEYLOGFILE \
    ../env/bin/python -sBu -m engineering.probes.qualify_lg \
    --target "$1" --case "$2" 2>&1 | tee -a "$log"
)
run_lg_qualification sunroom inspect
run_lg_qualification den inspect
run_lg_qualification sunroom register
run_lg_qualification sunroom register
run_lg_qualification sunroom exchanges
run_lg_qualification sunroom pointer
run_lg_qualification sunroom idle
run_lg_qualification sunroom disconnect
run_lg_qualification sunroom picture-cycle
run_lg_qualification den register
run_lg_qualification den register
run_lg_qualification den exchanges
run_lg_qualification den pointer
run_lg_qualification den idle
run_lg_qualification den disconnect
run_lg_qualification den picture-cycle
```

Optional pairing only after separate permission. Select just the authorized set.

```bash
run_lg_qualification sunroom pair
run_lg_qualification den pair
```

On unexpected prompt, target, timing, duplicate or uncertain effect,
decline unexpected requests, Ctrl-C, verify
`pgrep -af '[e]ngineering.probes.qualify_lg'` returns no runner and
restore menus, input, picture and audio manually. No power cycling.
Preserve known keys and quarantine any new key privately. Resume only
after review with fresh connections. Require redaction before output,
including errors. Record screen observations alongside sanitized logs.
Archive only logs, inspect before sharing and retire the disposable
checkout and env after preserving required private material.

```bash
cd "$HOME/clonker-20000/lgqual" && tar -czf "lg-$(date -u +%Y%m%dT%H%M%S).tgz" logs
```
