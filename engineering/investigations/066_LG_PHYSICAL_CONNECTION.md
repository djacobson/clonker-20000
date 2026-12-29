# 066 — Physical LG dual-socket connection qualification

Chapter 12 — The Gremlin’s Natural Habitat · **Closed by David · see owner closeout**

## Original review scope

* [Clonker 10000 history](065_LG_PHYSICAL_DISCOVERY.md#what-the-old-remote-establishes)
  includes working pointer commands and Den TLS failures. It did not
  establish explicit child ports or predict Linux reliability.
* [064](064_LG_POINTER_LIFECYCLE.md#owner-pi-closeout) qualified retained
  Linux sessions against controlled peers. Its loopback ports are fixtures.
* [065 owner results](065_LG_PHYSICAL_DISCOVERY.md#owner-physical-closeout)
  establish one matching explicit authority per set without a child dial.
  Verified main at David’s #70 merge `32d9d9adc7bc840712ac2f2ea9cddacbf2ce834d`.
* Under [D1–D15](../decisions/APPLICATION_ARCHITECTURE.md#lg-pointer-ownership),
  review the [standalone adapter](../../clonker/devices/lg_webos.py) change.
  For configured WS require ws and canonical explicit 3000. For configured
  WSS require wss and canonical explicit 3001. These fixed choices apply
  by scheme across configured LG destinations. Only the two observed
  sets support the proposal. Require the exact configured IPv4 host,
  slash path and valid ASCII path/query with complete percent escapes.
  Reject empty query markers, fragments, userinfo, alternate or inherited
  ports, redirects and scheme changes. No schema or editor change.
* **At proposal time, no Pi or TV execution.** Require engineering and David’s
  policy approval before execution and independent owner authorization
  for each attempt. A pass would establish one quiet dual connection.
  Repeated discovery, useful idle lifetime, warm commands, equipment
  effects, recovery, overlap, recipes and integrated RUN/CONFIG endurance
  remain open. Keep drain and all application boundaries unchanged.

## Measurement

[discover_lg --connect](../probes/discover_lg.py) retains the old discovery-only
mode separately. It times Adapter.session through saved-key registration,
then wraps only this session’s request to timestamp the correlated response
inside ordinary prepare. No extra discovery. The metadata parser now uses
keyword maxsplit and shares the production path/query predicate. Only the
production validator authorizes the dial. Child time includes sanitized
endpoint reporting, validation, trust setup where applicable and upgrade
through prepare return. All durations are monotonic milliseconds.

At both ends of a one-second engineering sleep require distinct WebSockets
simultaneously OPEN, separately checking the same retained child, live
maintenance task, active parent session and unchanged adapter generation.
These are local protocol observations and ownership checks. A silent
network failure may remain undetected. No heartbeat, production retention
timer, second registration, button, other command, retry or replay.
On WSS inspect both live TLS objects for the verified peer certificate,
required verification, hostname checks, production trust flags and CA
set from the dedicated anchor, and LGE TV SSG server name. This verifies
service identity only. It cannot uniquely identify the physical TV.
Stop the child via the session and check normal retirement while parent
remains OPEN, then exit the session and require normal parent closure,
released generation, no unresolved roles, original descriptor count,
socket identities and asyncio task set. Total includes shutdown.

## Controlled Linux results

Non-interactive from repository root with loopback permitted, no tokens.
Existing 064 test dependencies in isolated CPython 3.13.5, websockets
16.0 and cryptography 50.0.0. Application checks use cloud Python 3.12.14.

```bash
uv venv --python /usr/bin/python3.13 /tmp/lg066
uv pip install --python /tmp/lg066/bin/python -r requirements.txt cryptography==50.0.0
for suite in test_lifecycle test_pointer test_lg test_tls_identity test_tls_identity.Cases.test_sequence test_den_native test_registration; do
  timeout -k 5 60 /tmp/lg066/bin/python -B -W error::ResourceWarning -W error::DeprecationWarning -m unittest -v "engineering.probes.$suite" || break
done
PYTHONPATH=.:engineering/probes timeout -k 5 180 python -B -W error::ResourceWarning -m unittest -v engineering.probes.qualify_{046,047,048,049}
```

| Final run | Passed | Seconds |
|---|---:|---:|
| Lifecycle including physical gates on loopback | 29/29 | 10.068 |
| Pointer | 13/13 | 0.638 |
| LG | 16/16 | 1.596 |
| TLS identity | 7/7 | 2.177 |
| TLS sequence repeat | 1/1 | 0.261 |
| Den native | 8/8 | 1.830 |
| Registration | 26/26 | 3.363 |
| Application 046–049 | 93/93 | 18.199 |

All exit 0, 100 LG executions (99 distinct) plus 93 application checks.
Displayed baselines restored to 7 descriptors, 2 sockets, 0 background
tasks. Both new connection paths restored their in-scope baselines.
[Lifecycle tests](../probes/test_lifecycle.py) verify both schemes, single
registration and discovery, empty child traffic, child-first retirement,
loss during quiet observation, refused upgrade without retry, authority
rejections and mocked refusal before adapter construction. Existing
wrong-identity, discovery and lifecycle cases retained. Initial policy
test exposed null instead of false on a regex miss, corrected before
final replay. Expected server ConnectionResetError during pointer TLS
rejection, negative verification and simulated persistence failures.
No unexpected final diagnostics, ResourceWarning or DeprecationWarning.

## David’s Pi procedure after approvals

Use a fresh private Bash TTY on the quiet ARM64 Zero 2 W. No tracing,
recordings, installs, deployment or file edits. Keep this shell. Setup
is interactive for the **visible reviewed 40-character lowercase Git SHA**
(untimed, no TV tokens). Git authentication may prompt independently.
No TV access. Require matching SHA, detached clean src066, UTC, dependency
checks, anchor comparison and setup exit 0. Stop on any failure or drift.

```bash
set +x
Q="$HOME/clonker-20000/lgqual"
P="$Q/env060/bin/python"
read -r -p 'Reviewed 066 SHA: ' REV
check066() {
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
  test ! -e src066
  git -C src060 fetch origin refs/heads/assignment-066
  test "$(git -C src060 rev-parse FETCH_HEAD)" = "$REV"
  git -C src060 worktree add --detach ../src066 "$REV"
  cd src066
  check066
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
connect066() (
  set -eo pipefail
  umask 077
  ulimit -c 0
  unset PYTHONPATH PYTHONHOME PYTHONOPTIMIZE SSLKEYLOGFILE PYTHONASYNCIODEBUG
  cd "$Q/src066"
  check066
  timeout --foreground -k 5 100 "$P" -EsBu -m engineering.probes.discover_lg --connect "$1"
)
```

**Before each invocation** privately inspect `ps -eo pid,comm` and
`systemctl --no-pager list-units --type=service --state=running`.
Resolve any ambiguous process privately. Confirm no active Clonker or
qualification process, Clonker 10000 and competing controllers on all
hosts idle, trusted LAN, correct profile and intended awake stable TV
with no dialog. Stop if uncertain. Require separate authorization each
time. Enter tokens only after prompts with Enter, no piping or typeahead.
START permits one attempt. Session 15 s including parent setup up to
8 s and combined discovery/child preparation up to 5 s, one second quiet
and child stop within remaining budget. Allow 3 s more for session
shutdown. Watchdog after local preflight covers prompts and probe,
TERM at 100 s and KILL 5 s later.

Expect endpoint JSON with matching expected_scheme/scheme and
expected_port/port, true host_match, path_ok and policy_except_allowlist,
query_present previously false, registration_ms and discovery_ms.
Require ready and retained both_open and same_generation true,
connection child_ms and both TLS fields as below, quiet duration_ms
around 1000, child_first confirmed true, retirement child and parent
retired, restored true and elapsed_ms. Require exit 0, unchanged screen
and private process recheck for no residual probe. Record UTC, target,
sanitized events, shell status and observations only.

Interrupt with Ctrl-C on visible activity or pairing prompt. Never approve.
Stop on mismatch, changed evidence, rejection, timeout, TLS failure,
unexpected command, missing event, questionable cleanup or any nonzero
exit (including stopped/1, watchdog 124 or kill). No retry. Review before
any further gate. Never share addresses, raw targets, query values, keys,
payloads, peer reasons, exception details or private listings.

### Sunroom G1 only

Interactive, WS 3000 → ws 3000, parent_tls and child_tls null.
**SUNROOM-G1** within 30 s, **CONNECT** within 30 s, **START** within 15 s.

```bash
connect066 sunroom
echo "Sunroom exit $?"
```

### Den C6H only

Interactive, WSS 3001 → wss 3001, parent_tls and child_tls both true.
Repeat private checks and obtain independent authorization.
**DEN-C6H** within 30 s, **CONNECT** within 30 s, **START** within 15 s.

```bash
connect066 den
echo "Den exit $?"
```

## Owner closeout

December 29, 2026 · reviewed `5f818484dcbbb6fe67feecde74fd85305f184a6d`.
David merged #71 after both gates and approved D19–D23.

Zero 2 W ARM64, isolated src066, existing env060. Preparation exit 0.
Revision, clean detached worktree, dependency integrity, runtime pins,
synchronized clock and trust anchor checks passed. Controlled preflight
16:42:37 UTC.

| Suite | Passed | Seconds |
|---|---:|---:|
| Lifecycle |29/29|18.530|
| Pointer discovery |13/13|3.511|
| LG simulation |16/16|3.058|
| TLS identity |7/7|2.883|
| Fresh-process TLS replay |1/1|0.476|
| Native TLS/WSS |8/8|2.539|
| Registration |26/26|8.530|

100/100 executions, 99 unique, summed 39.527 s, exit 0. Visible resource
baselines restored, no residual controlled processes displayed. Expected
TLS rejection ConnectionResetError and intentional negative diagnostics.
No unexpected failure or deprecation warning visible.

| Loopback only | WS | WSS |
|---|---:|---:|
| Cold preparation ms |58.90|80.88|
| Immediate warm button to peer ms |7.05|7.55|
| After 50 ms idle |6.84|7.41|
| After 250 ms idle |7.00|7.58|
| Ten TCP exchanges plus LG reuse s |2.407|2.285|

Conservative discovery 93.39 ms with 12 independent timer ticks,
overlapping 34.34 ms with 11. Consistent with 064. No TV response timing.

### Physical observations

Separately authorized, first attempt each, production retained adapter
and existing saved keys. No buttons, pairing, credential replacement or
configuration changes.

| Observation | Sunroom G1 | Den C6H |
|---|---:|---:|
| UTC preflight |16:47:06|16:48:37|
| Scheme and explicit port |ws 3000|wss 3001|
| Host match / path valid / query present |true / true / false|true / true / false|
| Endpoint policy |passed|passed|
| Registration ms |91.44|114.49|
| Discovery ms |20.01|12.85|
| Child preparation ms |62.19|65.00|
| Both open / same generation at readiness |true / true|true / true|
| Parent / child TLS verified |N/A|true / true|
| Quiet ms |1002.00|1002.06|
| Both open / same generation after quiet |true / true|true / true|
| Child first |confirmed|confirmed|
| Child / parent cleanup |retired / retired|retired / retired|
| Resources restored |true|true|
| Total ms |1202.41|1232.66|
| Exit |0|0|
| Visible disturbance per David |none|none|

No separate final physical process inventory established. Dual establishment
and short quiet retention qualified. Den established simultaneous verified
TLS connections under service identity policy, exercising the GH23A scenario
without ruling out recurrence. Classic Gremlin transmission and integrated
workload qualification remain open.
