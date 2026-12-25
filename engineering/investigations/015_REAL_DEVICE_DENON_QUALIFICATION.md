# 015 — Real-device Denon qualification

[Assignment](../assignments/015_REAL_DEVICE_DENON_QUALIFICATION.md) ·
[Probe](../probes/denon_015.py) · [Controlled tests](../probes/qualify_015.py)

## Owner procedure on Pi Zero 2 W

After review and merge, use **Clonker - Deploy**, then **Clonker - App Shell**.
Record `git rev-parse --short HEAD`. Verify the powered receiver's identity,
Wi-Fi path and TCP control availability. Substitute numeric IPv4 addresses
inside the quotes. TCP uses port 23. Keep addresses and raw logs private.

### A — First command, read only

```sh
timeout -k 2 100 python3 -Bu -m engineering.probes.denon_015 '<RECEIVER_IPV4>'
```

For 015A, append `--volume-display relative` (default), `--volume-display absolute`
or `--volume-display both` to any stage. Raw reports stay visible. For
`MV455`, observations, panel checks and diagnostics use `−34.5 dB`, `45.5`
or `−34.5 dB (45.5 absolute)` respectively.

Compare the display against each MV observation. Look for one connect,
two reuses, three local completions, three candidate reports and retirement.
Silence during the 60 s idle is fine. Record any unsolicited traffic.
Each query has a two-second observation window. A PASS covers transport
and candidate observations only. Resolve discrepancies before continuing.

For subsequent tests set these shell variables once. Run **one chosen
command at a time**. The 400 s watchdog covers even the longest read
(`--idle 300 --window 10`). Each approval expires in 30 s. Ctrl-C stops.
On any unexpected effect, failure, timeout or lost terminal, check equipment
manually. Never assume a command failed to arrive or repeat an uncertain
action. Resume only after independently establishing a new safe baseline.

```sh
avr='<RECEIVER_IPV4>'
probe=engineering.probes.denon_015
```

### B — Volume

Use a quiet source with no competing controllers. Check configured limits
and choose a safe low level with room in both directions. The additional
baseline guard of −75 to −20 dB (absolute 5–60) cannot know speaker safety or a custom limit.
Type approvals individually only when the panel agrees. Never paste answers.

```sh
timeout -k 2 400 python3 -Bu -m "$probe" "$avr" --stage pair --volume-display both
```

Verify the baseline query on the panel before approving MVDOWN. Expect
exactly −0.5 dB. Compare the settled display and fresh query before
approving MVUP. Verify the original display and final query. If anything
differs, decline. There is no automatic recovery move.

Only after a successful pair here, separately approve the burst if desired.

```sh
timeout -k 2 400 python3 -Bu -m "$probe" "$avr" --stage burst
```

Three down, then only with verified −1.5 dB and separate approval, three
up. Six changes maximum. Each group uses three synthetic monotonic input
stamps 20 ms apart ending at group admission. Look for approximately
50 then 25 ms between local completions. Intermediate reports may skip
steps. A group can finish before the first report arrives. Verify both
settled levels, and note perceived lag, overshoot or missed steps.

### C — One action or read-only switching

Set `action` to exactly one of MUON, MUOFF, MSMOVIE, MSQUICK1, MSQUICK2
or MSQUICK3. Check current mute and source first. Unmuting may be loud.
Approve a preset only after verifying its stored volume, input and sound
mode. Record the actual changes before confirming. No automatic inverse.
Choose either the fundamental command or its matching Custom Action.

```sh
action=MUON
timeout -k 2 400 python3 -Bu -m "$probe" "$avr" --stage "$action"
```

For a separately approved custom trial use
`timeout -k 2 400 python3 -Bu -m "$probe" "$avr" --stage "$action" --custom`.

For switching use two distinct approved addresses. Expect three fresh
connect records with detachment between selections, one MV? per receiver
visit and no pending work carried forward. Compare both displays.

```sh
timeout -k 2 400 python3 -Bu -m "$probe" "$avr" --stage switch --second '<SECOND_IPV4>'
```

### D — Individual policy comparisons

Use the same receiver, stage, initial conditions and observation windows.
Compare A with `native`, then `discrete-timeout` (queries are discrete).
For separately approved B pairs compare default, native, then
`volume-timeout`. Choose one invocation at a time, for example

```sh
timeout -k 2 400 python3 -Bu -m "$probe" "$avr" --policy native
timeout -k 2 400 python3 -Bu -m "$probe" "$avr" --policy discrete-timeout
timeout -k 2 400 python3 -Bu -m "$probe" "$avr" --stage pair --policy volume-timeout
```

Session is preferred. NativeSession defaults to nonblocking throughout.
Each timeout override changes only that category's sends to 50 ms per
native call capped by remaining budget. The adapter's three-second
operation deadline includes setup and pacing. Connect and receive remain
nonblocking throughout.

Reserve true blocking for expressly approved supervised experiments.
Use the same watchdog command with `--policy discrete-blocking` for read
or `--stage pair --policy volume-blocking` for volume. Keep default
durations. The CLI also runs these trials in a separate worker with a
240 s parent watchdog and BLOCK prompt. A stalled call can prevent
cooperative deadline handling, cancellation and cleanup until it returns
or the worker is killed. Forced termination leaves execution uncertain.

## Interpretation and evidence

[Historical transfer](014_DENON_TCP_ADAPTER.md#historical-transfer) and
[Clonker 10000 dfeb911 history](https://github.com/djacobson/clonker-10000/blob/dfeb911/docs/DEVELOPMENT_HISTORY.md)
inform scope. FR142 recorded owner responsiveness without Denon telemetry.
F11 isolation completed 84 Picture Cycles and 56 Denon commands without
reproducing the intermittent fault. Retain production adaptive pacing,
matching Custom Actions and idle drains from firmware/clonker/devices/denon.py.
Follow firmware/tests/test_denon_tcp.py's CR observation caution and
test_denon_switching.py's replacement checks. Linux service and Wi-Fi
remain the questions. No CircuitPython throttling or platform guards.

MV45 means absolute 45 (−35 dB), MV455 means 45.5 (−34.5 dB) on the
standard relative display. The probe subtracts 80 and excludes special
MV99 and unknown encodings. MVMAX and unrelated lines are logged separately.
The adapter drops oversized lines beyond 256 bytes. MV has no request ID.
Only a single numeric observation completed in the post-write window is
a candidate. A delayed, fragmented or unsolicited report can still look
identical. Multiple candidates stop the test. Panel checks are independent
owner attestations. Local byte acceptance cannot verify execution.

Times are relative monotonic seconds except absolute input ns and labeled
ms. Latency starts at admission. Candidate delay ends at the receive turn
completing the line. Max send is the longest native call per write. Maximum
service start gap includes deliberate polls up to 20 ms, terminal output
and scheduling. Keep these conditions comparable. Record revision, stage,
policy, connection times and identities, calls, bytes, durations, gaps,
eligibility, observed lines, display effects and failures per trial. Keep
final policy open across multiple representative observations.

### Codex validation

Cloud Linux CPython 3.12, ephemeral IPv4 loopback and local guards only.

```sh
timeout -k 2 20 python3 -Bm engineering.probes.qualify_015
```

14/14 passed in 3.095 s. Covered report formats and fragmentation, default
read-only reuse, replacement and EOF, absent and conflicting reports,
wrong direction, declined restoration, pair and burst bytes, native override
selection, custom routing, missing terminal, blocking worker refusal,
bounds, cancellation and retirement. No deliberate blocking stall or
production changes. No Pi deployment or actual equipment access.

015A rerun passed 16/16 in 4.919 s, including the relative default,
all three display modes, raw reports, baseline, expected levels, restoration
prompts, guard limits and invalid display option rejection.

### Owner results — open

A Wi-Fi baseline, B pair and burst, C individual effects and switching,
D comparisons and any observed recovery remain pending owner execution.
