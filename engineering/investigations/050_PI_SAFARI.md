# 050 — Assembling the Monster on Pi Zero 2 W

Assignment 051 closes Chapter 10 on David's December 27–28, 2026 observations
of the production application, iPad Safari and live Denon/Roku equipment.
LG control and Picture Cycle execution were deliberately excluded.

Earlier evidence stands separately. [Chapter 9](040_INTEGRATED.md#owner-qualification)
used synthetic controls with real equipment. The [049 Cloud rerun](049_TEST_REMOTE.md)
passed 390/390 and both Chromium probes. Controlled loopback peers supplied
protocol evidence in [046](046_APPLICATION_LIFECYCLE.md),
[047](047_CONFIGURATION_PERSISTENCE.md), [048](048_ADMINISTRATIVE_HTTP.md)
and 049. Those runs do not establish Safari or household equipment behavior.

## Editor and restart

On December 27 the iPad Safari editor handled multiple changed saves and
immediate refreshes. The run reached activation sequence 11. Browse Recipes
opened the Clonker 10000 site. David downloaded his Roku/Denon starter
recipe and explicitly confirmed replacement on import. The result contained
Den (five Custom Actions), Sunroom (four) and an unconfigured third room.
Saving activated revision `6b634e7b`.

After an overnight SSH disconnect the foreground application was gone.
The termination mechanism is unknown. The Pi had not rebooted. On December
28 startup recovered `6b634e7b` with the same boot ID, a different run ID
and activation sequence 1. Safari confirmed the recovered contents. This
demonstrates application restart recovery. Physical power loss was untested.

## Integrated results on December 28

| Test | Result | Owner evidence |
|---|---|---|
| 050.15 | PASS | Five Den commands covering volume, mute and Roku Home |
| 050.16 | PASS | Nine Sunroom and alternating-room commands |
| 050.17 | PASS | Fifteen rapid discrete Denon and Roku commands |
| 050.18 | PASS | Runtime console inspection found no logged warnings or errors |
| 050.19 | PASS | Den Movie Custom Action |
| 050.20 | PASS | Sunroom volume changed during the Den Movie wait. The recipe completed in Den |
| 050.21 | PASS | Den volume down executed promptly during the Den Movie wait |
| 050.22 | PASS | Five-command mute reconciliation including implicit unmute by volume adjustment |
| 050.23 | PASS | CONFIG to RUN |
| 050.24 | PASS | RUN to CONFIG followed by two successful Den volume commands |
| 050.25 | Captured | Process and system resource baseline |
| 050.26 | Captured | Application memory baseline |
| 050.27 | PASS | Orderly SIGTERM shutdown and exit status 0 |

In 050.21 Safari showed queue depth 2 at volume-down admission while Movie
was underway. The admission reply describes Dispatcher acceptance. David
separately observed the equipment respond. Control felt consistently
responsive, with Roku slightly slower than Denon but still quick. These
observations establish neither measured latency, exact wire order nor
transport connection reuse.

### Process and listener

PID 11643 persisted throughout integrated testing. SIGUSR2 requested RUN.
The application logged actual RUN with administration unavailable, Linux
showed no listener on 9090 and Safari could not connect. SIGUSR1 requested
CONFIG. The listener returned on `192.168.50.22:9090` and Safari access and
equipment control resumed. There was no startup or new publication during
the round trip. Revision `6b634e7b` and activation sequence 1 held throughout.

SIGTERM produced orderly diagnostics with final identity matching the
original publication. The tmux console visibly returned to bash. David
confirmed status 0 and no remaining Clonker process. No separate final
listener inspection was reported. The earlier port check was in RUN.

## Pre-LG baseline

December 28, PID 11643, after approximately one hour of integrated use.
Repeat these commands with the current PID under comparable conditions
in Chapter 11. Record mode, elapsed time and workload alongside the deltas.

```sh
ps -p 11643 -o pid,etime,%cpu,%mem,rss,vsz,nlwp
free -m
ls /proc/11643/fd | wc -l
grep -E '^(VmPeak|VmHWM|VmRSS|VmSwap|Threads):' /proc/11643/status
```

| Source | Observed measurements |
|---|---|
| ps | Elapsed 1:00:36, CPU 0.0%, memory 10.1%, NLWP 2 |
| ps | RSS 43,028 KiB, VSZ 130,736 KiB |
| /proc status | VmPeak 194,740 KiB, VmHWM 43,028 KiB, VmRSS 43,028 KiB |
| /proc status | VmSwap 0 KiB, Threads 2 |
| /proc fd | 8 open file descriptors |
| free | OS-visible RAM 415 MiB, available 244 MiB |
| free | System swap capacity 414 MiB, used 18 MiB |

VSZ and VmPeak measure virtual address space. RSS and VmHWM describe
current and peak resident memory. The system used swap while the process
reported zero swap. CPU is the rounded lifetime average displayed by ps.
This snapshot cannot establish instantaneous CPU, sustained-load behavior
or freedom from leaks.

## Outstanding evidence

No reported failure blocks Chapter 11 planning. The following parts of the
[045 plan](045_APPLICATION_ASSEMBLY.md#integrated-qualification-plan),
[048 handoff](048_ADMINISTRATIVE_HTTP.md#handoff) and
[049 proposal](049_TEST_REMOTE.md) remain unconfirmed on this target.
No individual verdicts were supplied for 050.01–050.14.

- **Preflight.** Exact deployed build, current OS, venv and dependency
  inventory, isolated test copy, controlled-peer sequence, safety gates
  and final restoration. Confirm hostname access, guest and IPv6 exclusion,
  Host/Origin enforcement and log privacy before broader LAN use.
- **Safari.** Orientation, keyboard, touch and disclosure coverage, unsaved
  navigation, second starter, detailed room/action editing including disabled,
  blank, toggle and ordered wait cases, key entry, copy, cancellation,
  invalid and size feedback, private export/reimport, unchanged saves,
  two-tab conflict, stale lockout and lost-reply recovery without duplicates.
- **Integration.** RUN normalized input, refresh during a wait, replacement
  during active work, original held-key release after selection changes,
  stale Remote rejection and new routing. Selection, prediction and session
  continuity require separate evidence. One round trip leaves repeated
  transitions, bind/drain faults, SIGINT and final port inspection open.
- **Measurements.** Admission and execution timing, deadline validation,
  slow readers, matched RUN versus CONFIG idle/burst/drain costs, sockets,
  tasks, loop lateness, queue peaks and release delays remain deferred.

Keep these limits with future qualification claims. Physical controls,
power interruption and LG require separate work.
