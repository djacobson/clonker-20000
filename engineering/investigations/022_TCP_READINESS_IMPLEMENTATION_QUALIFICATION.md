# 022 — TCP readiness implementation and qualification

See [023 owner Pi results and subsequent Denon plan](023_PI_QUALIFICATION_DENON_ASYNCIO.md) for completed regression and readiness comparisons. The plan below records the earlier handoff.

[Work order](../assignments/022_TCP_READINESS_IMPLEMENTATION_QUALIFICATION.md) · [API and tested example](../../docs/NETWORKING_API.md#readiness) · [021 baseline](021_TCP_READINESS_ASYNCIO_INTEGRATION.md)

## Recommendation and ownership

Keep EVENT provisionally preferred on Linux with POLL available at initialization. Baseline 65215a5. The experiment's wait is now a separate roughly 110-line standard-library module including diagnostics and cleanup. Core adds only the ten-line borrowed observer. No native changes. Prior standalone and historical evidence from 010, 011, 014, 015 and 020 remains scoped to those paths.

The helper never services TCP. One owner awaits directly, rechecks intent and time, admits eligible work and makes one immediate bounded turn. Pass the earliest relevant owner deadline even on idle streams. Schedule a loop-tail continuation for already buffered work. Pending connect/write clips both modes. With no socket EVENT can wait for explicit work or time. Consume expired policy deadlines before rearming. POLL defaults of 2/50 ms are engineering starting points. Neither timers nor readiness interrupt a blocked loop.

Only explicit wake may cross the owner boundary on the same loop. Store work separately. The signal latch survives until successful resumption even if a timer wins first. A fresh future fences each wait, including reuse of the same descriptor. Invalidate before cancelling timer and removing both attempted interests, even on partial installation. Duplicate notifications cannot run service. Concurrent waits on one helper fail. Python cannot prevent a second helper or direct Session misuse. Exclusive registration matters because asyncio can replace a watcher. Reject NativeSession including its nonblocking configuration because a later override can block.

Cancellation unwinds before retirement. Preserve pending record references and use Session context exit for primary/secondary evidence. A removal error attempts remaining cleanup and propagates or annotates the primary. An actual broken selector cannot guarantee removal. Stop reuse and resolve that failure before proceeding. No exception history or routine Flight Recorder entries. Empty turns and overshoot belong in the probe where service results are visible. TCP notes 9001/9002 unchanged.

## Cloud Linux x86-64, Python 3.12.14

Local sockets required execution outside the restricted sandbox. No target, appliance or routed fault. Unchanged qualify_010/011/014/015 passed 8/8/10/16. [qualify_022](../probes/qualify_022.py) passed six cases. Guide echo_once ran in both modes. No expectation changes.

- Observer before ownership and after transfer, nonblocking descriptor identity, invalid selection, pre-arm and repeated wakes, idle admission, concurrent wait rejection, owner cancellation and join. Injected winning timer/read callbacks racing admission and write readiness racing cancellation. Injected cancellation inside writer installation, failure after installation, secondary cleanup error after removal, queued obsolete timer after retirement. Silent connect simulated EINPROGRESS and suppressed writer notification through expiry. These are deterministic interleavings, no claim of kernel races or routed timeout.
- [Adapted comparison](../probes/readiness_021.py) now uses production waits. Both modes passed actual connect/refusal, split unsolicited 5001-byte receive, FIN/reset, joint greeting and send with injected receive would-block, silent reply limit, 100 cancelled waits and unsent retirements each. Injected obsolete ticket during replacement. Adjacent numeric reuse 65/97 times EVENT/POLL. Test-only private access for ticket injection and send buffer constraints.
- Delayed reader (60 ms), constrained send buffer, 4 MB write. One partial cancellation, ten 30 ms expiries and one successful resumed write per mode. Independent listener logs matched accepted prefix length and bytes. Short unique bursts matched exactly per connection. No replay seen. Repeated x payload cannot distinguish equal-length substitutions. Local acceptance never establishes device action.
- Denon echo fixture uses select/start with captured monotonic nanoseconds, Denon.service(0), eligible and command timers, idle report consumption and close. After connect completion with no write, wake at eligibility even if already due. Three paced MVUP frames, one stream, three parsed reports per mode. The fixture checks framing and ordering of turns with identical commands. Preserve 015's validation, uncertainty stops and input timestamps when later adapting its owner. Never service the underlying Session behind Denon's back.

### Comparison

45 seconds established idle then four independent streams each run 100 sequential short echoes including the first exchange. Concurrent 2 ms synthetic timer with arithmetic during burst. Fixed order, single sample per mode. Times in ms, triples median / sample p95 / maximum.

| Measurement | EVENT | POLL 2/50 ms |
|---|---:|---:|
| Idle CPU | 0.66 | 248.59 |
| Idle callbacks = empty services | 4 | 3576 |
| Burst CPU | 39.89 | 34.08 |
| Pressure suite CPU | 51.64 | 93.85 |
| Echo | .295/.425/2.384 | 2.317/2.392/2.517 |
| Winning notification to owner | .082/.182/.249 | .096/.198/.311 |
| Tick delay (14/101 samples) | .390/.503/1.017 | .306/.384/.448 |
| Expiry overshoot | .530/.623/.749 | 1.059/1.104/1.110 |
| Cancel through retirement | .081/.122/.190 | .038/.068/.164 |

EVENT idle timers mark observation end only. Both bursts used 800 services, zero empty, 400 callbacks (read versus timer). Application callbacks exclude ticker and do not measure OS wakeups. Both settled from five threads and 19 descriptors to one and seven with unchanged live task set. RSS about 27.6 MB at idle and after. No long-term leak conclusion. Earlier 60 s run before final cleanup/counter changes saw 4/4768 idle turns and 44.31/31.28 burst CPU. Runs overlapped in part. Process CPU includes peer threads and different ticker counts. Host contention, instrumentation and sparse tails limit inference. EVENT reduced idle work and echo latency here but cost more burst CPU. No battery inference.

## Owner-run Pi plan

From repository root on Linux with Python 3.11+ and assertions enabled. **Every command below is non-interactive. No user input, confirmation tokens or input deadlines.** Only ephemeral loopback peers, no equipment behavior or device traffic. Run separately. Stop on traceback, timeout, missing results or nonzero exit. Record revision, kernel, Python, Wi-Fi state, CPU governor and thermal conditions.

1. Consolidated regression and API qualification, roughly 10–60 seconds. Expect five OK summaries (8, 8, 10, 16, 6).

```sh
for i in 010 011 014 015 022; do PYTHONPATH=. timeout 90 python3 -B engineering/probes/qualify_$i.py || break; done
```

2. Reproduce comparison, about two minutes. Expect two after lines, baseline descriptors and tasks, distributions and CPU above. Intervals None identifies EVENT. Reuse counts and timings vary. Assertion failure includes resource mismatch.

```sh
PYTHONPATH=. python3 -Bu engineering/probes/readiness_021.py --idle 45 --poll 2 50 --churn 100
```

3. Extended idle, churn and synthetic load, approximately 21–25 minutes. Same indicators. Compare RSS bytes, thread and fd counts at idle start, idle end and after. Repeat to investigate drift. For exploration reduce idle seconds, churn and commands or select a single mode. Tracing perturbs timing.

```sh
PYTHONPATH=. python3 -Bu engineering/probes/readiness_021.py --idle 600 --poll 2 50 --churn 1000 --commands 1000
```

4. Optional SparkFun USB meter, about 31 minutes per command. Same output and failure criteria as step 2, one after line each. Stabilize temperature and supply, keep display, peripherals, Wi-Fi association, background tasks and logging identical. Use a local console. Measure central 25 minutes after idle start, excluding churn and bursts. Record elapsed time, voltage and accumulated charge or energy, meter least increment and equivalent Linux idle baseline without probe. Repeat in reverse order. Extend windows if deltas approach quantization or baseline variation. Report unresolved differences honestly. No power threshold for correctness.

```sh
PYTHONPATH=. python3 -Bu engineering/probes/readiness_021.py --mode EVENT --idle 1800
PYTHONPATH=. python3 -Bu engineering/probes/readiness_021.py --mode POLL --poll 2 50 --idle 1800
```

**Later controlled network trial.** Loopback cannot validate link loss. With local console and isolated test AP plus independent logging echo host, use the guide exchange with unique payloads and a gated delayed reply. Establish baseline, interrupt only test Wi-Fi after peer records receipt, hold past two-second deadline, restore association and issue a distinct fresh exchange. Repeat both modes. Require bounded failure, preserved uncertainty, no duplicate peer bytes, successful fresh connection and resource recovery. Record link and DHCP times separately. Skip without safe isolation. No routed harness or network changes supplied.

**Equipment gate.** After Pi results and owner review, adapt 015's guarded owner loop to await Readiness between adapter turns, preserving report checks, cancellation, endpoint history, original prompts and limits. Requalify guards in simulation before issuing any equipment command. Then separately authorize read-only queries and unsolicited maintenance first, followed by controlled reuse, switch, pacing, volume and disconnect trials. No live command proposed here. Prior standalone equipment success does not qualify either new path.
