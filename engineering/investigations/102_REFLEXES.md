# 102 — Refining the Monster’s Reflexes

Fetched GitHub main at #105, `d04795c6e8bb7b2d84a78156dab399f036c921d0`,
matching the supplied deployed baseline. The initial workspace was #104.
Keep the [physical integration decisions](../decisions/APPLICATION_ARCHITECTURE.md#physical-integration-decisions)
and [installed hardware](../../docs/HARDWARE.md).

## Two completed Pi rounds

Both owner runs used the real controls and OLED with disposable
configuration and simulated equipment. All four cards acknowledged,
clean shutdown status 0 both times. Evidence below comes from owner
reports and supplied log summaries. No independent raw trace or household
equipment verification.

* [100 owner record](100_WAKES.md#owner-results) and [timings](101_TAMING.md#final-card-baseline).
  RUN, travel, CONFIG, save, protected failures and injected local and
  wide recovery exercised. Shutdown 9.81 ms, no OLED retries. Three natural
  pauses recovered. Intermediate warnings appeared during travel. A push
  slightly past Movie selected Music, then deliberate Movie succeeded.
  No stale traffic recorded. Holding Up across recovery was unconfirmed.
* Post-101 owner impressions. Both knobs responsive with perhaps one or
  two missed detents. No perceived selector flashing. Keep the installed
  Custom Action Bourns and the presentation grace. No detent accuracy claim.
* Reported second-run observations and logs. Concurrent Roku native hold
  and Denon Volume traffic, physical CONFIG authority, secret handshake
  and DAVID SENT ME, explicit-room Test Remote and replacement with held
  inputs suppressed. Incomplete actions retained the originating room.
  Cleanup failure remained distinct from success and alerts were protected.
* Deliberate acquisition injections. Local Custom Action quarantine left
  Volume and Home working. Automatic rejoin required a fresh scroll for
  execution. Wider inhibition recovered without stale command replay.
  Subsequent Music and Movie succeeded against the simulated peers.
  These injections are distinct from the spontaneous pauses below.

Latest Card 4 in ms unless indicated. Volume edge→decode median 1.070,
decode→admission median 0.636, max 0.710. Custom decode→post median 0.336.
Loop lateness median/p95/p99 0.281/0.463/1.444. CPU 1.91% of one core,
RSS 59,164 KiB including instrumentation, shutdown about 10 ms.
These describe this workload only. No changes to dispatch, Dumb Queue,
pacing, transports, diagnostics defaults or Volume decoding.

## Why a clean burst can pause input

| Time | Reported read sizes | Last check |
|---|---|---|
| 60351.98 | 6, 8, 4, 3 | queue still ready |
| 60438.12 | 3, 2, 1, 1 | snapshot race |
| 60444.785 | 5, 12, 10, 4 | queue still ready |

Each ended in `loss None pass limit` and recovered automatically. No
recorded line gap, time fault or selector activity. The bench retains
four recent nonempty reads, not a kernel queue depth or full edge trace.
Readiness after a read means more work. Readiness after get_values makes
the snapshot unsafe to commit. Even a single new edge can do either.
The old fourth failure unconditionally discarded the decoder, cancelled
ownership and incurred a 30 ms retry plus selector guards. Concurrent
arrivals and bounce fit the evidence. Neither overflow nor a specific
encoder nor the outcome of one more read can be inferred.

[Reader](../../clonker/controls/gpio.py) now spends unused event capacity
only in eligible production RUN. After four passes, reserve a full 64
within 256, require no observed selector activity (including discarded
snapshots), no rearm, intact decoder and no quiet mismatch. Yield with
sleep(0), then resume once without waiting for a fresh wake. No added
timer, polling or edge replay. The same request retains line counters,
time fences, predicted levels, dirty probes and touched buttons. No
deadline, release or rotary sample commits at the yield. A verified
sample uses final levels once. Entire cycles between samples can still
vanish. A yield can cost scheduling time and yet another arrival can
still force a pause.

The continuation cannot qualify for the redundant room shortcut or
local mismatch isolation. New selector evidence vetoes admission even
if contacts return. Gaps or invalid times still revoke authority
immediately. An unresolved mismatch, another race or unread backlog
exhausts the budget. Fourth-pass and resumed completions share the
16-in-one-second pressure limit. Invalid/reseeding readers get no
extension. Keep [098](098_NERVES.md) short retries, escalation,
quarantine, rejoin and interlock. A sustained flood can still stop
all input. No extra work for a quiet healthy turn beyond bookkeeping.

## OLED accounting and decision

Latest medians in ms, Pillow 8.527, conversion and overhead 12.753,
SMBus 146.350 (commands 7.029, data 138.915), post→output 176.320
with p95 334.129. The component medians are independent. A busy worker
and coalescing affect post latency. No evidence of an event-loop I²C wait.

Rechecked [101 driver analysis](101_TAMING.md#output-decision) against
the pinned libraries using [mock transfers](../probes/test_102.py).
Managed luma.core already calls smbus2 I2C_RDWR for a full page.
SH1106 needs explicit page and column reset. Simply extending a data
write cannot address the next page. Arbitrary write/write repeated
starts are adapter dependent. The experiment uses single writes only.

| Mode | Per page including address | Calls/frame | Ideal ms at 100 kHz |
|---|---|---:|---:|
| stock or packed | 5 command + 130 data bytes | 16 | 97.20 |
| combined | 1 address + 6 command/control + 1 data control + 128 | 8 | 98.64 |

Eight pages × nine clocks per byte including ACK, excluding START,
STOP and gaps. Stock command floor 3.60 ms, data 93.60 ms. The
49.15 ms excess includes actual clock behavior, driver, scheduling,
ioctl and bus gaps. A logic trace would be needed to separate them.
Even removing all command overhead above its floor would save only
about 3.43 ms before combined framing costs 1.44 ms. At unchanged data
cost per byte expect little transfer gain. No 32-byte fragmentation
to fix. Keep 100 kHz. [Fast-mode electrical checks](101_TAMING.md#output-decision)
and separate approval still apply.

[Probe](../probes/oled_102.py) isolates conversion first. Rotate a mode-1
image clockwise in Pillow to pack vertical bytes, stride by eight, keep
the original page order and transactions. Combined adds SH1106 Co
continuations in one 135-byte native message per page. Requires actual
module and adapter verification and uses a private luma bus handle.
In this cloud environment with no-op SMBus methods, median of seven
100-frame batches using bytes(range(256)) repeated four times took
0.701/0.102/0.066 ms per display call for stock/packed/combined.
This measures host packing and message construction only. Even eliminating
the entire Pi conversion bucket would save about 13 ms on a typical
written frame. Prefer packed alone if Pi savings justify maintenance.
Keep stock pending owner review. No change to Panel, rendering, worker,
deduplication, coalescing, idle, 100 ms governor, inversion or four-second
protection from successful presentation.

## Software verification

[Combined Linux regression](../../docs/DEVELOPMENT.md#physical-application-regression)
on CPython 3.12.14 with loopback and pinned display libraries, 342/342
passed in 52.224 s. Pipe tests cover continuing arrivals, snapshot races,
owner release, selector veto before and during continuation, gap recovery,
pressure escalation and persistent backlog. Mock tests compare blank,
full and asymmetric random pixels and stop on second-write failure.
Existing fake-worker tests exercise off-loop operation and recovery.
No deployment, Pi access, bus change or live equipment contact in 102.

## One optional comparison session after owner approval

Completed. See [103 results and disposition](103_FAST_LANE.md). Historical procedure follows.

Use [100 preflight and stop rules](100_WAKES.md#termius-after-separate-approval)
on the approved clean revision, USB wall power, battery disconnected,
exclusive panel, 100 kHz, full diagnostics, isolated loopback, RUN 1.
Only Card 1, three short starts. **For each start in order** enter
`USB-ISOLATED`, `mark`, `log`, `report`, `quit`. One line each, no
response deadline for any token. No next or finish.

After mark, tap Home and Back alternately five times each about a second
apart. Compare text, orientation, page seams, inversion and latest feedback.
Hold Down about one second while turning Volume three clicks each way,
release, scroll Custom briefly without pushing, travel briskly 1→3→1.
Expect balanced Down, signed Volume, no scroll/travel commands, settled
Den without distracting flashes. Allow output to settle before log and
report. Compare written frames, SMBus total, conversion, post tails, loop,
admission, yield counters and losses against stock. Combined data timing
includes page commands. Zero yields is inconclusive. Stop on corruption,
wrong traffic, unresolved inhibition, retries or failure. Expect Stopped
early, status 0 and dark display before restarting.

After preflight define this Bash helper. Run each invocation individually
and review the results before proceeding.

```bash
umask 077
monster102() {
  sudo unshare --net -- sh -ec '
    ip link set lo up
    exec setpriv --reuid="$1" --regid="$2" --init-groups --no-new-privs \
      env HOST_NET="$3" "$4" -B -m engineering.probes.operate_100 --ms "$5" --transfer "$6"
  ' sh "$(id -un)" "$(id -gn)" "$(readlink /proc/self/ns/net)" "$PWD/../venv/bin/python" "$1" "$2"
}
monster102 100 stock
monster102 100 packed
monster102 100 combined
```

Retain stock unless gains are repeatable and visible correctness and
fast paths hold. After review and separate live authorization, start
with one known room at safe volume, verify target, one reversible Volume
pair and one short native hold/release before expanding to room changes
and approved actions. Stop on wrong targets or missing release.
