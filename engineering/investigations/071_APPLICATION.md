# 071 — Bringing the Monster to Life

[070 owner closeout](070_PICTURE.md#owner-pi-closeout) and
[D25–D29](../decisions/APPLICATION_ARCHITECTURE.md#lg-pointer-ownership)
establish the starting point. **Controlled cloud and Pi.** Main can now send
LG commands. No deployment, household configuration, actual TV access,
pairing or credential changes in this assignment.

## Approved ownership policies

The [application contract](../../docs/ARCHITECTURE.md#device-router)
extends the single graph from [045](045_APPLICATION_ASSEMBLY.md) through
[050](050_PI_SAFARI.md). The historical [adapter](https://github.com/djacobson/clonker-10000/blob/c908b67/firmware/clonker/devices/lg_webos.py#L1809)
protected outstanding work during retention decisions. Preserve its
explicit temporary pairing and configured commands. Linux keeps healthy
owners across modes without the CircuitPython CONFIG retirement workaround.
Replace the historical actions.fail_async queue-wide cancellation with
D28. Keep [052's distinct failure signatures](052_LG_WEBOS.md), existing
numeric identifiers and the qualified native networking policy.

* Fail closed by saved IPv4 host. Blank mixed with populated
  keys blocks both. So do differing keys, invalid keys, ambiguous spelling
  or competing ports. A blank endpoint has no WebSocket identity.
  Invalid v5 documents still fail validation before publication. A
  schema-valid unusable LG destination fails at execution without a dial.
  Correct all aliases explicitly. No key borrowing, TLS fallback or
  substitution of a returned address. Standalone router probes retain
  explicit opt-in. Main always supplies it.
* Pair only the explicitly entered endpoint using the existing approval
  dialog. Exclude its host across room aliases, both toggle directions,
  queued waits, future recipe steps and Test Remote. The Dispatcher joins
  cancelled target work before the router closes that owner. Independent
  work continues. Expiry during retirement waits for cleanup and skips
  opening. A lost HTTP handler cannot cancel that join. Keep exclusion
  until take, discard, expiry or visit exit and confirmed retirement.
  After Use Client Key, allow only the previous saved
  identity until Save. A TV may invalidate it. Rejection latches on
  that owner. The browser draft never authorizes control.
* Continue [047](047_CONFIGURATION_PERSISTENCE.md) whole-graph replacement.
  Preserve all owners on unchanged Save and definite pre-publication
  write failure. On durable change, stop admissions, cancel and join the
  old dispatcher and gather all router closes before publication. Even a
  name change costs cold setup. Partial transfer would couple session
  references, history and cleanup across immutable snapshots. Persistence
  uncertainty or durable but inactive replacement requires inspection
  before restart. Unconfirmed pairing retirement triggers the same
  protective stop. An ordinary inactive session can reopen on independent
  demand only after retirement. No replay, periodic pings or idle eviction.
* David approved [D30–D35](../decisions/APPLICATION_ARCHITECTURE.md#lg-pointer-ownership).
  Retain the provisional eight-second limit. A queued HTTP response only
  confirms admission. DEBUG router records give room ID, normalized
  destination, process-local ticket, zero-based step, stage, generation,
  request ID when assigned, delivery and cleanup. See later retirement
  records for pending owners. Restrict these diagnostics to private use.
  A timeout after a write remains uncertain even for power off.

## Cloud evidence

Linux x86_64, Python 3.12.14 for application regressions, 3.13.5 with
OpenSSL 3.5.7, websockets 16.0 and cryptography 50.0.0 for LG. **408/408**
selected executions plus quick transport passed. Counts include inherited
cases and the fresh TLS replay. Use [066 environment and individual LG
commands](066_LG_PHYSICAL_CONNECTION.md#controlled-linux-results) with
/tmp/lg071 and [070 regression](070_PICTURE.md#cloud-evidence) with
`application` in place of `picture`. Run modules individually.

| Group | Passed |
|---|---:|
| 033–036 configuration, queue, dispatch, routing | 71 |
| 037–042 controls, Roku, combined activity, cancellation | 106 |
| 046–049 application, persistence, HTTP, Test Remote | 93 |
| Lifecycle, pointer, simulator | 38 + 13 + 16 |
| Identity, replay, native Den, registration and pairing | 7 + 1 + 8 + 26 |
| Published Picture Cycle and complete application | 13 + 16 |

Initial 3.12 inspection probes lacked 3.13 certificate chain APIs.
The pinned 3.13 runs passed. Updated 049's old unsupported-adapter check
to require a disabled invalid LG endpoint. Corrected fixture setup and
retained the original visit in fault tests because protective shutdown
can withdraw the site before the client resumes.

[Application tests](../probes/test_lg_application.py) run main.run,
real temporary storage and HTTP, synthetic Controls, and separate WS and
WSS loopback hosts with disposable trust and ports. They verify cold
and retained cycles through RUN and Test Remote, mode and room changes,
independent Denon/Roku traffic, conflicts, handoff, idle loss, interrupted
admission and retirement. Faults include stalled registration, discovery,
pointer and SSAP, backup and primary writes, failed publication and
unresolved ownership. Injected faults give no estimate of failure rates or TV behavior.

Consolidated check at `87b7d2caa1b5cc16ea7bbd036ae0eeafa6bb9181`
passed 13 in 9.489 s and 16 in 9.929 s, 23 s elapsed, 29 baselines
restored, no residual probes, exit 0. First internal pointer preparations
WS 1.747 ms and WSS 11.333 ms exclude registration and button transmission.

### Scheduling observation

A preliminary relative 10 ms timer saw a 104.261 ms interval during
concurrent regression. Switched the engineering probe to the original
053 absolute 20 ms ticker and 054 full observer. The isolated consolidated
run recorded 433 intervals, maximum gap 39.086 ms and maximum lateness
20.474 ms. Two additional isolated test_cycles passes outside the count
recorded maxima of 67.184 and **112.845 ms**. The latter occurred at
5.655 s in CONFIG during Sunroom execution. Maximum lateness was 94.079 ms.
Thread CPU 0.939 ms, observed run-queue delta zero, zero recorded GC time,
previous sampling cost 0.537 ms. These counters do not explain the missing
wall time. Keep the [055 Pi 105.47 ms gap](055_TRANSPORT_CLOSEOUT.md)
open. Cloud scheduling and Pi scheduling need separate evidence.

## One controlled Pi invocation

Use the quiet ARM64 Pi with env060. In a fresh private Bash TTY reuse
**only the first Bash block** of [069 setup](069_VINES.md#isolated-pi-setup),
replacing every 069 with 071, including branch, worktree and check function.
Enter the reviewed full PR tip and require setup exit 0. This verifies
detached clean source, synchronized clock, architecture, dependencies and
anchor. No TV tokens, private file input or physical trial functions.
In the same shell run once

```bash
(
  set -eo pipefail
  umask 077
  ulimit -c 0
  unset PYTHONPATH PYTHONHOME PYTHONOPTIMIZE SSLKEYLOGFILE PYTHONASYNCIODEBUG
  cd "$Q/src071"
  check071
  bash engineering/probes/check_lg.sh "$P" application
)
echo "controlled exit $?"
```

Keep the final report and private diagnostics directory. Require 13+16
passes, 29 restorations, no residuals or warnings and all exits zero.
Each suite gets 60 s plus 5 s grace. Review every gap above 100 ms in
test_lg_application.out against mode, room, CPU, run queue, GC and sample
cost. Separate timing review from functional success. Stop on unexpected
results. These suites cover dependent protocol timing, cancellation,
storage and admin lifecycle on ARM without repeating isolated transport
experiments. Escalate unexplained failures before proceeding.

## Proposed physical milestone — separate approval per set

1. After review and Pi qualification, obtain David's permission for the
   exact revision, TV, private primary and single action. Keep other
   controllers quiet. Confirm only one application instance. Use the
   trusted isolated LAN and [persistent console](../../docs/DEVELOPMENT.md#persistent-application-console).
   No editing, Save, pairing, discovery probes or deployment in this plan.
2. Privately validate the D22 primary using the reviewed v5 reader.
   Check the intended room, action ID and name, every target, command
   and wait, endpoint scheme and consistent nonblank keys locally.
   Match the active revision and confirm no backup recovery. Never paste
   the file, credentials, frames, paths or editor screenshots. Stop if
   identity, permissions or the effect of any step is unclear.
3. Start the reviewed application in CONFIG with the approved private
   config and trusted bind settings. Verify the listener, one run identity
   and current revision. Load Test Remote and explicitly select the room.
   Confirm the active recipe locally against step 2. Write down expected
   focus changes, final mode and dismissal from that private sequence.
4. Power on manually, wait for stable reviewed input and content, note
   current picture mode and expected next mode for that input, close
   overlays and ensure a predictable focus. For the published Sunroom G1
   WS sequence expect MENU, RIGHT, ENTER, RIGHT, MENU. For Den C6H WSS
   expect Quick Settings launch, DOWN twice, ENTER, RIGHT, BACK twice.
   These are references only. Stop before pressing if the private recipe
   or initial state differs from the authorized plan.
5. Press Picture Cycle once. Observe each move, exactly one expected
   mode change and dismissal. Use an independent manual readback when
   idle. Compare private delivery records with observation. On unexpected
   focus, delay, partial action, disconnect or uncertainty request immediate
   application shutdown to cancel remaining work. Already sent commands
   cannot be recalled. No retry, blind correction or second set without
   approval. Confirm listener closure, cleanup and exit. Record only
   sanitized timing, results, model and revision. Restore manually only
   as agreed with David.

## Endurance after supervised success

* Compare fresh processes and warm repeats on each set. Track activation
  to first write, acceptance, each wait, visible result and unrelated
  control latency. Review handheld responsiveness with David.
* Reproduce [052's G1D](052_LG_WEBOS.md) on **Den**. Idle 40 s, eight
  Roku DOWN taps, selection activity, HOME, then select and trigger the
  verified cycle around 50 s. Count nine Roku requests and one action.
  Omit Denon and room changes initially. Compare G2C without Roku and G2D
  at two seconds. Preserve the [historical driver](https://github.com/djacobson/clonker-10000/blob/c908b67/firmware/tests/system/test_app_driver.py)
  as reference. Never assume the old index or GPIO edge count.
* Automate simulated mixed one-hour blocks, five RUN/CONFIG trips, page
  refreshes, Test Remote, saves and replacement, stalled peers and releases.
  Include 30-minute and overnight passive idle followed by independent
  commands. Keep real navigation and volume changes supervised and separately
  approved. Compare cold and retained roles without forced expiration.
* Sample at start, steady state, one hour, after idle and after drain.
  Compare [050](050_PI_SAFARI.md#pre-lg-baseline) at 1:00:36 with
  43,028 KiB RSS/HWM, eight descriptors, two threads, zero process swap
  and 0.0% rounded lifetime CPU. Allow for actual retained sockets. Trend
  RSS, CPU, tasks, sockets, outstanding work, latency and 20 ms ticks.
  Investigate growth after drain, gaps over 100 ms, late sends and release
  delays. Stop on uncertain ownership or delivery. The Gremlin remains open.

## Owner Pi closeout

PR #76 merged at `d83622b04f13a36aec52fd2ab10ab4cf0374be57`.
David qualified `94ab6d9b95e601463a30460608ce65c5924880ca` on Pi
2026-12-29 18:54:37 UTC. Revision, environment and anchor verified.
Picture Cycle 13/13 in 10.262 s, application 16/16 in 12.365 s.
29/29 passed and restored resources in 31 s consolidated. Zero failed
or incomplete, no residual probes, setup and controlled exits 0.

Internal pointer preparation (ms, controlled peers)

* WSS 30.562, 0.034, 0.032, 0.031, 0.028, 0.027, 0.038, 0.036, 0.037, 0.037, 0.037, 0.036
* WS 7.847, 0.034, 0.035, 0.033, 0.035, 0.030, 0.034, 0.033, 0.032, 0.033

439 application ticks at 20 ms, max gap 50.157 ms, max lateness
30.528 ms, zero gaps over 100 ms. Earlier excursions remain unexplained
and nonblocking. [072](072_DANCE.md) supersedes the proposed physical plan.
