# 069 — Cutting the Vines

## One path

[062](062_LG_POINTER.md) documents the CircuitPython direct reader that
could consume another request's reply. Linux already has a generation-scoped
reader and unique tickets. [068](068_COEXISTENCE.md#owner-closeout)
supplies the missing equipment evidence for D10. Keep historical comparisons
at those revisions. No timing threshold follows from a single TV trial.

Against 49ada20, production lg_webos.py changes by +14/−18 lines.
request, child, _child, _maintain, _prepare, prepare and button lose policy
arguments or forwarding. _request loses the drain argument, conditional,
pending future tuple and asyncio.wait inside the writer. After admission
and writer acquisition discovery can install its own ticket immediately.
The reader may resolve either ticket first. Eight admissions, the absolute
deadline and the post-lock check still apply. The locked argument remains
because retained preparation lends its writer to the sole maintenance
task through upgrade. Direct scoped discovery takes the writer itself.
Later writes can still wait behind setup. No changes to fencing, uncertain
send handling, passive retention, endpoint/TLS checks or retirement.

test_order and test_coexistence now require discovery at the peer with
status outstanding, then vary reply order. test_routing retains bogus,
duplicate, error and later traffic plus timer progress. test_interruptions
blocks the writer for the pre-send case formerly blocked on drain, and
also interrupts after send. Cancellation and timeout preserve the earlier
ticket, release admission and ignore late replies. Capacity still rejects
a ninth request before transmission. Probe --coexist adds a getter to
ordinary production calls. TCP_INFO stays in engineering/probes/coexist.py.
The paused-reader negative control distinguishes pending from TCP overlap.

## Controlled cloud

Reproduce with [066 commands](066_LG_PHYSICAL_CONNECTION.md#controlled-linux-results)
substituting /tmp/lg069. Linux x86_64 loopback, CPython 3.13.5, OpenSSL
3.5.7, websockets 16.0, cryptography 50.0.0. Application Python 3.12.14.
All exit 0 on implementation e698fb3 (report counter corrected separately
during development). No equipment access or deployment.

| Suite | Passed | Seconds |
|---|---:|---:|
| Lifecycle |38|20.328|
| Pointer |13|0.506|
| LG |16|1.597|
| TLS identity |7|2.138|
| Fresh process replay |1|0.246|
| Den native |8|1.799|
| Registration |26|3.212|
| Application 046–049 |93|15.383|

109/109 LG executions plus 93/93 application. WS and WSS each passed
both orders with cold and warm TCP overlap (4/4 each overall), exact
buttons and original sockets. Discovery 2.92 ms with 22 timer ticks.
WS cold 5.07 ms, WSS cold 8.84 ms. Warm to peer 0.40–1.27 ms.
Pointer and lifecycle restored 7 descriptors, 2 sockets and 0 background
tasks after each case. Includes parent and child loss, cancellation,
uncertain sends and unresolved retirement. The expected TLS rejection
server reset can put unittest's ok on a separate line. Initial report
undercounted one pass. The corrected runner counts both forms.
Cloud rehearsal passed 51/51 in 22 s, restored 51 baselines, 4 cold
and 4 warm TCP overlaps, no matching residual probes, exit 0.

## Targeted Pi plan

Run pointer and lifecycle together (13 + 38). These cover changed
admission, ordering, preparation, failure, retirement and probe paths
including ARM scheduling and Linux TCP counters. Registration, trust,
native transport and CONFIG are unchanged and previously Pi-qualified.
Keep them in cloud regression. Expand Pi scope for unexplained failures,
architectural changes or major integration. Firmware timing, long idle
and mixed application traffic remain risks.

## Isolated Pi setup

| Input | Time | Observe | LG remote | If different |
|---|---|---|---|---|
| Reviewed 069 SHA (full lowercase hex) | Untimed | Approved branch tip | None | Stop on mismatch |

Use a fresh private Bash TTY on the quiet ARM64 Zero 2 W. No tracing,
recordings, installs, deployment or file edits. Keep this shell. Setup
is interactive for the **visible reviewed 40-character lowercase Git SHA**
(untimed, no TV tokens). Git authentication may prompt independently.
No TV access. Require matching SHA, detached clean src069, UTC, dependency
checks, anchor comparison and setup exit 0. Stop on any failure or drift.

```bash
set +x
Q="$HOME/clonker-20000/lgqual"
P="$Q/env060/bin/python"
read -r -p 'Reviewed 069 SHA: ' REV
check069() {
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
  test ! -e src069
  git -C src060 fetch origin refs/heads/assignment-069
  test "$(git -C src060 rev-parse FETCH_HEAD)" = "$REV"
  git -C src060 worktree add --detach ../src069 "$REV"
  cd src069
  check069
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
trial069() (
  set -eo pipefail
  umask 077
  ulimit -c 0
  unset PYTHONPATH PYTHONHOME PYTHONOPTIMIZE SSLKEYLOGFILE PYTHONASYNCIODEBUG
  cd "$Q/src069"
  check069
  timeout --foreground -k 5 210 "$P" -EsBu -m engineering.probes.discover_lg "$1" "$2"
)
```

### Non-interactive controlled run

No tokens, private files or TV access needed by the suites. Use the
same shell after setup. Each suite gets 60 s plus 5 s kill grace.
Require 51/51, restored count equal to suite count, cold and warm 4
each, no residual probes and exit 0. Keep the private diagnostics
directory printed at startup. Inspect errors before proceeding.

```bash
(
  set -eo pipefail
  cd "$Q/src069"
  unset PYTHONPATH PYTHONHOME PYTHONOPTIMIZE SSLKEYLOGFILE PYTHONASYNCIODEBUG
  check069
  bash engineering/probes/check_lg.sh "$P"
)
echo "controlled exit $?"
```

## Interactive physical confirmations

Only after controlled success, authorize one combined getter, cold setup
and warm sequence separately for each TV. No baseline. Use the private
configuration above. Use trusted LAN, verify address and target privately, original remote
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
(shared 5 s). Coexistence
session 115 s including observations, first getter/button pair 2 s
and dismissal 2 s, one second quiet before first confirmation.
Allow 3 s shutdown. Outer watchdog 210 s plus 5 s kill grace after
preflight. Confirm promptly before menus self-dismiss.

Keep UTC, SHA, target, sanitized events, observations and shell status.
Require expected scheme/port, host and path checks, both TLS true on
Den, same generation and both open, no extra connections or discovery,
local outcomes plus independent visible confirmations where applicable,
child_first confirmed, both retired, restored true and exit 0.
Require both correlation records with status_tx, operation_tx and
tcp_overlap true and zero parent inbound segments and bytes. A fast
response can make overlap inconclusive even on exit 0. Stop for review
without retry. See [limits](068_COEXISTENCE.md#evidence-limits).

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
trial069 --coexist sunroom
echo "sunroom COEXIST exit $?"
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
trial069 --coexist den
echo "den COEXIST exit $?"
```

## Proposed 070 boundary — execute Picture Cycle on controlled peers

Review the original catalog and both room recipes with David. Implement
the required validated SSAP launch payload and pointer command subset
together with prepared device_router routes. Exercise existing v5 recipes
through actions.Dispatcher and Dumb Queue against controlled WS/WSS peers.
Check G1 MENU then 500 ms and C6H Quick Settings launch then 750 ms
before DOWN, exact subsequent steps, minimum waits from acceptance,
interleaving, captured room ownership and stop on failure or ambiguity.
Map local delivery and correlated acceptance explicitly. Neither proves
focus. Require owner review of command set and acceptance rules.

Keep live application enablement behind a separate lifecycle review.
Wire session ownership, pairing exclusion including Test Remote, config
replacement and shutdown before separately authorized TV recipes.
Then measure repeated cycles, extended idle reuse, mixed Denon/Roku/LG
work, RUN/CONFIG changes and endurance including the historical stall.
Reconsider D11 only with measured preparation costs in that workload.

## Owner closeout

David qualified `548e2feca6212058405e673ccb5be0ed31aa28b5` on Raspberry Pi
December 29, 2026. [PR #74](https://github.com/djacobson/clonker-20000/pull/74)
merged at `262eea66bb6bbfbcec0586253dea343946024c9a`. The procedures
above are historical. Drain removal and the consolidated report are
qualified. No more isolated coexistence trials required.

Revision, environment and trust anchor passed. Setup and controlled exit
0. Pointer 13/13 in 3.180 s and lifecycle 38/38 in 32.020 s, 51/51 in
43 s runner elapsed, 51 baselines restored, no residual probes. Cold
and warm TCP overlaps each 4/4. Independent discovery 28.75 ms, 12 ticks.

| Controlled ms | WS | WSS |
|---|---:|---:|
| Cold preparation |60.06|79.27|
| Immediate warm |7.81|7.38|
| After 50 ms |6.97|7.43|
| After 250 ms |6.96|7.39|

Both separately authorized physical trials passed first attempt December 29 UTC.

| Physical ms | Sunroom WS 18:08:07 | Den WSS 18:10:06 |
|---|---:|---:|
| Registration |71.61|112.97|
| Discovery |52.82|26.46|
| Child connection |47.79|63.21|
| Cold preparation |100.61|89.67|
| First warm preparation |1.30|1.21|
| Second warm preparation |0.69|0.62|
| First local send |0.79|1.14|
| Second local send |0.86|1.22|

| Correlation ms | Status sent | Discovery sent | Status done | Operation done |
|---|---:|---:|---:|---:|
| Sunroom cold |1.582|3.463|16.042|100.575|
| Sunroom warm |1.628|—|9.220|4.599|
| Den cold |1.526|3.181|22.002|89.648|
| Den warm |2.242|—|11.097|5.544|

All four recorded status_tx, operation_tx and tcp_overlap true with
parent_rx_segments and parent_rx_bytes zero. Endpoint, host and path
checks passed, both Den channels verified TLS. MENU/MENU and DOWN/BACK
respectively matched visible expectations including dismissal. Both
retained generation without another registration, discovery or child
connection. Child retired first, both channels retired, resources restored,
exit 0. Individual observations establish no statistical performance gain.
