# 067 — Physical LG pointer commands and warm reuse

**Original review scope.** See [owner closeout](#owner-closeout) for Pi results. Main at
`f46a1f3551cd85cbfb728a8e88b4aaba0c528702` includes the reviewed 066
revision via #71. [066](066_LG_PHYSICAL_CONNECTION.md#owner-closeout)
qualified establishment and short quiet retention only.

## Why the two sets need different gates

Historical source links pin Clonker 10000 at c908b67.

* [Production adapter][adapter] (`_pointer_payload`, `_ready`, `execute`)
  sends UTF-8 WebSocket text `type:button\nname:MENU\n\n` with literal LF
  delimiters and the exact case-sensitive name substituted. No request ID
  or button acknowledgment. Pairing blocks admission. Resume only matching
  in-flight work, respect setup kind, endpoint/key ownership and pending
  capacity, and drain pending requests before cold pointer setup.
  [Queue][queue] eligibility and inter-step waits are distinct from local
  transmission. The Linux probe keeps production drain and ordering.
* [Maintained recipes][recipes] give post-command waits in ms. On G1,
  closed Quick Settings → MENU 500, RIGHT 250, ENTER 250, RIGHT 500,
  MENU 0 was [verified][network]. On C6H, SSAP Quick Settings launch 750,
  DOWN 250, DOWN 250, ENTER 500, RIGHT 750, BACK 250, BACK 0 is also
  reflected in the [coexistence lab][lab]. Launch from HDMI and Home gave
  more consistent entry than MENU. [History][history] reports two successful
  Den Picture Cycles before FR124. These are sequence observations, with
  no isolated proof of a particular focus transition or universal dismissal.
* History records visually silent operations, FR124 native pointer send
  stall (5199.28 ms, TLS timeout, cycle abandoned) and FR125 pointer PONG
  stall (9997.68 ms, TLS timeout during CONFIG, no failed user command).
  Distinguish these from [GH23A][gremlin] pointer TLS wrap MemoryError.
  Neither short qualification closes classic Gremlin or integrated workload risk.

[adapter]: https://github.com/djacobson/clonker-10000/blob/c908b67f390159556c0a7476a84d5857f9ce0511/firmware/clonker/devices/lg_webos.py
[queue]: https://github.com/djacobson/clonker-10000/blob/c908b67f390159556c0a7476a84d5857f9ce0511/firmware/clonker/actions.py
[recipes]: https://github.com/djacobson/clonker-10000/blob/c908b67f390159556c0a7476a84d5857f9ce0511/docs/CONFIGURATION.md#lg-picture-cycle--generation-specific-recipes
[network]: https://github.com/djacobson/clonker-10000/blob/c908b67f390159556c0a7476a84d5857f9ce0511/docs/FIRMWARE_NETWORK.md#L2384
[lab]: https://github.com/djacobson/clonker-10000/blob/c908b67f390159556c0a7476a84d5857f9ce0511/firmware/tests/test_lg_webos_menu_wss.py
[history]: https://github.com/djacobson/clonker-10000/blob/c908b67f390159556c0a7476a84d5857f9ce0511/docs/DEVELOPMENT_HISTORY.md#L12233
[gremlin]: https://github.com/djacobson/clonker-10000/blob/c908b67f390159556c0a7476a84d5857f9ce0511/docs/TCP_GREMLIN_INVESTIGATION.md

## Owner review requested before either experiment

David must approve each exact pair and confirm the assumed UI behavior
on current firmware. Start on stable benign viewing without overlays.

* **Sunroom G1** — MENU to open Quick Settings, MENU to dismiss from
  the untouched top level. Skip navigation to avoid entering a control.
  The shorter toggle is an inference from the longer verified path.
* **Den C6H** — David manually opens Quick Settings with the original
  remote after setup. Require a stable top-level vertical list with a
  non-editing row focused and another harmless row below. DOWN should
  move highlight one row only. BACK should dismiss to original viewing.
  Single BACK at that level and the manual starting focus are assumptions.
  No programmatic launch or inferred MENU equivalence.
* If uncertain, defer. Alternatives for separate review include David
  checking the abbreviated paths manually or, if BACK cannot be trusted,
  a separately reviewed DOWN then UP focus round trip with manual dismissal.
  No alternate sequence is enabled. Never substitute EXIT or improvise.

## Evidence contract

[Probe](../probes/discover_lg.py) extends 066. One cold production session
and prepare, then two production button calls at most. Record monotonic
ms for registration, discovery, child, total cold preparation (discovery
through readiness), and each warm admission through retained prepare
including checks. Local send time runs from that return through button
completion including framing. Only a local receipt gets that duration.
No application-level acknowledgment exists. Record visible effects
independently by index and operator token, including any missing or
unexpected effect in David’s notes. Never infer delivery from a send.

Require 066 endpoint policy, host match, path validity, expected scheme
and port, both TLS checks true on Den (null on G1), both_open and
same_generation true throughout. Only query presence is reported.
Reuse flags follow from the single session, original generation,
identical parent, child and maintenance task, and open-child check inside
the writer immediately before production's synchronous reuse branch.
These are local invariants. Controlled peers independently count traffic.
Quiet measures a one-second command pause after first local completion.
Human response adds idle time. No client heartbeat or retention policy.

Require two local outcomes, intended observations, no additional registration,
discovery or child, confirmed child-first stop, both retired, restored true
(descriptors, socket identities and tasks), elapsed time and shell exit 0.
An aborted run may lack success events. Record actual retirement evidence
and any unknowns, never infer cleanup from exit alone.

## Controlled cloud

Final cloud pass, all exit 0. Lifecycle 35/35, pointer 13/13, LG 16/16,
TLS identity 7/7 plus fresh replay 1/1, native 8/8 and registration 26/26.
106 executions, 105 unique. Application 046–049 passed 93/93 on 3.12.14.

Non-interactive, no equipment or tokens. Repeat the [066 cloud commands](066_LG_PHYSICAL_CONNECTION.md#controlled-linux-results)
with /tmp/lg067 in place of /tmp/lg066. Loopback access required.
Initial sandbox blocked sockets. Cloud Python 3.12.14 failed the live TLS
object check in controlled WSS including the earlier quiet probe. Kept
verification intact and used the established 3.13.5 LG environment.
Corrected the pseudo-terminal fixture to close both descriptors before
baseline comparison.

[Lifecycle tests](../probes/test_lifecycle.py) cover exact ordered text
and no extra child traffic, single registration and discovery, one child
on WS and WSS, initial denial before adapter creation, READY refusal,
TTY typeahead discard, unexpected input, deadline, cancellation, child
loss and uncertain send without replay. Each case checks resource return.

## David’s Pi procedure after approvals

Use a fresh private Bash TTY on the quiet ARM64 Zero 2 W. No tracing,
recordings, installs, deployment or file edits. Keep this shell. Setup
is interactive for the **visible reviewed 40-character lowercase Git SHA**
(untimed, no TV tokens). Git authentication may prompt independently.
No TV access. Require matching SHA, detached clean src067, UTC, dependency
checks, anchor comparison and setup exit 0. Stop on any failure or drift.

```bash
set +x
Q="$HOME/clonker-20000/lgqual"
P="$Q/env060/bin/python"
read -r -p 'Reviewed 067 SHA: ' REV
check067() {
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
  test ! -e src067
  git -C src060 fetch origin refs/heads/assignment-067
  test "$(git -C src060 rev-parse FETCH_HEAD)" = "$REV"
  git -C src060 worktree add --detach ../src067 "$REV"
  cd src067
  check067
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
buttons067() (
  set -eo pipefail
  umask 077
  ulimit -c 0
  unset PYTHONPATH PYTHONHOME PYTHONOPTIMIZE SSLKEYLOGFILE PYTHONASYNCIODEBUG
  cd "$Q/src067"
  check067
  timeout --foreground -k 5 145 "$P" -EsBu -m engineering.probes.discover_lg --buttons "$1"
)
```

### Controlled Pi first

Non-interactive, no tokens or TV access. Require each exit 0 and restored
baselines. Each suite gets 60 s then 5 s kill grace.

```bash
(
  set -eo pipefail
  cd "$Q/src067"
  unset PYTHONPATH PYTHONHOME PYTHONOPTIMIZE SSLKEYLOGFILE PYTHONASYNCIODEBUG
  check067
  for suite in test_lifecycle test_pointer test_lg test_tls_identity test_tls_identity.Cases.test_sequence test_den_native test_registration; do
    timeout -k 5 60 "$P" -EsB -W error::ResourceWarning -W error::DeprecationWarning -m unittest -v "engineering.probes.$suite"
  done
)
echo "controlled exit $?"
```

### Separate physical authorizations

Only after engineering review, controlled pass and David’s explicit approval
of that set’s exact pair. Obtain separate authorization for each invocation.
Privately inspect `ps -eo pid,comm` and
`systemctl --no-pager list-units --type=service --state=running`
before and after each. Require no competing Clonker, probe, old remote
automation or other controllers, trusted LAN, correct profile, intended
awake stable TV, original remote available and no dialog. Stop if unsure.

Use a private canonical TTY. Enter each token with Enter only when prompted.
No piping or typeahead. START allows one cold connection. READY permits
the first command immediately. After at least one second, confirm the
first effect only if still visible and safe for immediate dismissal.
That token authorizes the second command. CLOSED records restoration only.
Each observation has 10 s within the absolute 55 s session including
registration up to 8 s, preparation up to 5 s and each independent button
call up to 2 s. No command deadline spans operator input. Shutdown allows
3 s more. Watchdog after preflight sends TERM at 145 s, KILL 5 s later.

On any unexpected activity, timeout, pairing prompt, ambiguous focus,
changed endpoint evidence, missing event, loss or refusal, enter STOP
at a prompt or Ctrl-C once and allow cleanup. Never approve pairing.
No retry, replay or recovery command. David restores manually after stop.
Any nonzero exit (including 1 or watchdog 124), uncertain outcome or
incomplete cleanup stops further gates pending review. Keep only UTC,
reviewed SHA, target, sanitized events, observed effects and exit status.
Never share private listings, addresses, paths, query data, keys, payloads
or peer errors.

### Sunroom G1 only

Interactive WS 3000. **SUNROOM-G1** 30 s → **BUTTONS** 30 s → **START**
15 s → **READY** 10 s (menu closed) → **OPEN** 10 s (MENU opened untouched
Quick Settings) → **CLOSED** 10 s (second MENU restored viewing).

```bash
buttons067 sunroom
echo "Sunroom exit $?"
```

### Den C6H only

Interactive WSS 3001. Repeat private checks and independent authorization.
**DEN-C6H** 30 s → **BUTTONS** 30 s → **START** 15 s → **READY** 10 s
(manually open and verify safe list during this prompt) → **MOVED** 10 s
(DOWN moved one row without changing a value) → **CLOSED** 10 s (BACK
restored viewing).

```bash
buttons067 den
echo "Den exit $?"
```

## Owner closeout

David reports Raspberry Pi Zero 2 W qualification on December 29, 2026
at reviewed `4f69c4b02e7f8a7e98f87f201381c76ee8711594`, merged via
[#72](https://github.com/djacobson/clonker-20000/pull/72) at
`e2ca46d19d50e7484551ade22385ca134a71cd19`. Seven controlled suites
passed 106/106 executions, exit 0.

| Successful physical runs (ms) | Sunroom WS | Den WSS |
|---|---:|---:|
| Registration | 73.45 | 114.80 |
| Discovery | 17.96 | 12.55 |
| Child connection | 53.11 | 63.05 |
| Cold preparation | 71.07 | 75.61 |
| First warm preparation | 1.51 | 1.61 |
| First local send | 0.93 | 1.02 |
| Second warm preparation | 0.63 | 0.64 |
| Second local send | 1.00 | 1.18 |

David confirmed expected visible effects for both pairs. Both sockets
stayed open in the same generation per run, with no repeat registration,
discovery or child connection. Den used TLS on both. Child-first retirement,
resource restoration and exit 0 confirmed on both successful runs.
An earlier Den attempt expired waiting for operator READY before any button.
Both connections retired and resources returned. This was an operator
timeout, with no evidence of transport failure. The subsequent authorized
run passed. David confirmed final TV state and no residual qualification processes.
