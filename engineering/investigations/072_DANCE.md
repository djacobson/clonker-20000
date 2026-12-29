# 072 — The Last Dance

**Pending David’s results.** [071](071_APPLICATION.md#owner-pi-closeout)
passed on Pi loopback. No further isolated protocols or pairing trials.
Keep this PR open for the sanitized results below.

## Owner preflight

Use a quiet, trusted single-user Pi and private, unrecorded SSH TTY.
Run **only the first Bash block** of [069 setup](069_VINES.md#isolated-pi-setup)
with every 069 replaced by 072. Enter the reviewed 40-character lowercase
PR SHA (untimed). Require exit 0, clean detached checkout, verified
environment, UTC and anchor. Keep that shell. Check running services,
`pgrep -af '[c]lonker|[e]ngineering.probes'` and `ss -ltn` privately.
Require no other controller or probe and free loopback port 18072.
No deployment, Save, key changes, approval dialogs or new pairing.

Privately review D22 (`$Q/private/060/config.json`) locally in a viewer
with no backups or recording. Match each approved TV to its existing
069 profile and actual LAN address. Check room, nonblank saved identity,
unique Picture Cycle name and ID, target of **every** step, commands,
payloads, waits and expected focus path. Never paste the file or logs.
The [probe](../probes/dance.py) validates v5, matches the saved destination,
rejects ambiguous selection, Fundamental ID collisions and commands outside
menu navigation and Quick Settings. It uses a disposable byte copy and
checks the active document. Stop on any mismatch or unsupported variation.
A permitted button can still change the wrong setting at unexpected focus.

With the original LG remote, manually establish stable already-on viewing,
fixed input and dynamic range, no overlays or impending sleep. Open Quick
Settings, inspect Picture Mode without changing it, note the current mode
and ordered successors including wrap for this source, then dismiss with
Back. Establish the known starting focus for the reviewed recipe. Record
privately M0 → M1 for each single and a fresh M0 → M1 → M2 → M3 → M4
for mixed. If the next names, focus or dismissal are uncertain, stop.
Published examples only, never substitutes for the saved sequence

* G1 WS 3000 — MENU, RIGHT, ENTER, RIGHT advances once, MENU dismisses.
* C6H WSS 3001 — launch Quick Settings, DOWN twice, ENTER, RIGHT
  advances once, BACK twice dismisses.

Watch each authorized run. Leave physical controls alone during dispatch.
Confirm the expected path, exactly one successor and return to content.
If the label was unclear, read it independently as above once drained.
Only confirm when certain and ready for the next starting state. On wrong
focus, prompts, delay, unexpected activity or doubt press Ctrl-C immediately
(or enter STOP at a prompt). Shutdown cancels outstanding work. Sent steps
cannot be recalled. No retry or compensating recipe. Check cleanup before
manual restoration with the LG remote to the agreed original mode.

## Interactive gates

Authorize each invocation separately for the reviewed revision and targets.
First one set at a time, then mixed only after both pass and David approves
both TVs again plus the exact read traffic and idle below. Fresh canonical
TTY lines with Enter, no typeahead. **Every start token gets 120 s from
its prompt, every ADVANCED gets 60 s.** Wrong or late input stops the run.
Each action has a 30 s join limit, with production D27 per operation.

| Case | Exact tokens in prompt order |
|---|---|
| sunroom | SUNROOM-G1-1 → ADVANCED |
| den | DEN-C6H-1 → ADVANCED |
| mixed start | MIX-READS |
| mixed CONFIG | SUNROOM-G1-1 → ADVANCED → DEN-C6H-1 → ADVANCED |
| mixed RUN | SUNROOM-G1-2 → ADVANCED → DEN-C6H-2 → ADVANCED |
| mixed CONFIG | SUNROOM-G1-3 → ADVANCED → DEN-C6H-3 → ADVANCED |
| mixed RUN after 30 min | SUNROOM-G1-4 → ADVANCED → DEN-C6H-4 → ADVANCED |

For mixed only, prepare a private owner-only regular file
`$Q/private/dance-hosts` outside Git with two space-separated verified
private IPv4 addresses in order, Denon then Roku. Require both awake,
quiet, network control already allowed and unchanged audio, input and
playback. No permission changes to equipment. Keep private directories
owner-only. In the setup shell define once

```bash
dance072() (
  set -eo pipefail
  umask 077
  ulimit -c 0
  unset PYTHONPATH PYTHONHOME PYTHONOPTIMIZE SSLKEYLOGFILE PYTHONASYNCIODEBUG
  cd "$Q/src072"
  check072
  "$P" -B -m engineering.probes.dance "$1"
)
```

Run **one** approved command, either `dance072 sunroom`, `dance072 den`
or `dance072 mixed`. Immediately check `echo $?`, process and listener
inventory as above and review the private `$Q/dance-*/details` for that
run before proceeding. Require exit 0 and no residual listener or process.
Never send raw diagnostics, screenshots, addresses, IDs or keys.

## Exposure and interpretation

Budget about 40 minutes for mixed with prompt responses, reserve an hour.
Four per TV in one process give cold, warm, historical third and post-idle
fourth exposure. Alternate rooms each time. CONFIG reads the active
revision and uses Test Remote HTTP on loopback. RUN uses simulated Controls.
Both use main.run, Dispatcher, Dumb Queue, DeviceRouter and saved LG owners.
No browser or physical input coverage implied. Save and replacement remain
covered by controlled 071 tests.

After MIX-READS the non-interactive portions are eight Denon TCP MV?
queries (local write only) and 40 Roku GET /query/active-app reads (2xx),
one query and one Roku read before each Sunroom turn, one query and nine
reads before each Den turn. The production Receiver and Roku adapters
run alongside the graph on its loop, separately owned to avoid adding
diagnostic actions to D22. No volume, power, navigation or input commands
to those devices. Before Den 3 wait 40 s then space reads by 500 ms and
respond promptly. This approximates G1D traffic without moving Roku focus.
Only the 30-minute idle after Den 3 needs extended absence. Return before
it ends. No unattended LG sends. A dropped owner warrants inspection even
if ordinary peer idle policy could explain it.

Accept both singles and all eight mixed cycles only with matching screen
observations, ordered accepted steps, drained queue, unchanged warm parent
and pointer, clean retirement and restored descriptor/socket/task baseline.
Review router stage, generation, step times and whole-cycle elapsed including
intentional waits. HTTP admission, SSAP acceptance and pointer transmission
alone cannot verify the screen. Investigate any failure, unexpected latency,
repeat setup or growth across comparable rounds. Compare [052](052_LG_WEBOS.md)
FR124 third-cycle 5.2 s stall and roughly 10 s TLS sends, subsequent timeouts,
GH22C EINVAL and GH23A second TLS allocation failure. Router times cannot
isolate a kernel write. Preserve uncertainty.

Compare baseline, warm, idle, resumed and drain samples with
[050](050_PI_SAFARI.md#pre-lg-baseline) at 1:00:36, RSS/HWM 43,028 KiB,
eight descriptors, two threads, zero process swap and rounded lifetime
CPU 0.0%. Allow for retained sockets, sampler and interval CPU. Review
20 ms gaps over 100 ms with phase, CPU, run queue, GC and sample cost.
The 055 and 071 excursions remain unexplained and nonblocking.

## Evidence and provisional Chapter 12 closeout

Cloud CPython 3.13.5 with [066 dependencies](066_LG_PHYSICAL_CONNECTION.md#controlled-linux-results),
non-interactive, no tokens. 20/20 passed in 12.051 s including compressed
mixed loopback, refusal, uncertain screen and unsafe selection checks.

```bash
python -B -W error::ResourceWarning -m unittest engineering.probes.test_dance engineering.probes.test_lg_application
```

David’s consolidated return for this PR only — reviewed SHA and UTC,
setup and three exits, per-set counts and visible advancement/dismissal,
cold/warm/third/post-idle times, reuse and mixed outcomes, resource trend,
tick count/max gap/max late/count over 100 ms, retirement, residuals and
any anomalies. Report partial runs explicitly. Keep detailed logs local.

Linux now carries saved LG control through verified Den TLS and Sunroom WS,
retained dual sockets, correlated SSAP, pointer commands and application
lifecycle. [065–069 evidence](../decisions/CHAPTER_ROADMAP.md#chapter-12--the-gremlins-natural-habitat)
established the physical foundations. Retired the blanket reply drain,
CONFIG teardown workaround and queue-wide recipe failure cancellation.
No CircuitPython stack tuning or speculative idle eviction. Even a clean
run establishes only the exposure observed. Keep longer normal-use sessions,
overnight idle, recovery and Flight Recorder correlation on the reliability
plan. Defer anticipatory preparation, encoder pacing and browser follow-up.
Recommend physical Clonker controls, display, enclosure and power integration
next, repeating representative room changes and held releases on real inputs.
