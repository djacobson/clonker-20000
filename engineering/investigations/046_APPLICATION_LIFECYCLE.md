# 046 — Production application lifecycle

Ready for owner and engineering review. Fetched GitHub main and verified
`ba54aa1f273ae599e98a1714ee44379e39027de9` (merged #51) before branching.
The initial Cloud checkout was at `53d8f9b`. No changes to qualified
execution modules or dependencies. [clonker/main.py](../../clonker/main.py)
is the only production addition.

## Composition and admission

See [startup options](../../docs/ARCHITECTURE.md#run-and-config).
Require an explicit absolute `--config` path. Local mode and logging options
stay outside v5. No deployment location assumed. A single asyncio.run
installs Linux handlers and a sanitized loop error handler before loading.
One worker runs read_validated against primary, .bak and .bak.old. Each
candidate must yield the normalized document, canonical bytes within
the codec limit, v5 revision and detached prepared Config. Never repair
or generate destinations. Storage records path and exception type.
Keep secrets out of filenames. Restore a reviewed file offline on exhaustion.

On the loop build DeviceRouter and Dispatcher from that same Config.
Dispatcher owns the Dumb Queue and starts on the first configured room.
Connect router.wake to dispatcher.wake, then build Controls with local
phase feedback. No eager probes. Publish together and check stop before
opening ordinary input. A construction failure retires each completed
owner through the common exit path.

Trusted normalized sources call requests.control with an unbound Controls
method and arguments. Keep graph references private to composition.
SIGUSR1 requests CONFIG and SIGUSR2 requests RUN through synchronous
request_mode, also intended for GPIO. The CLI seeds the same interface.
One event wakes one transition coroutine. Desired mode tracks delivered
intent. Actual mode records settlement, with None during listener changes.
Observe achievement before dependent signals because Linux can reorder
or combine deliveries. Mode changes leave dispatch and idle expiry alone.

## Administrative boundary

Production passes no factory. CONFIG is achievable with administration
unavailable. A future factory must return a distinct inert visit per call
with async start and close, including cleanup after partial start.
A handler must verify requests.admin is its own visit at admission and
after awaits. RUN invalidates even an in-progress visit immediately.
Finish cleanup before rebinding on renewed demand. Startup failure or
timeout cancels and settles startup where needed, cleans up, then returns
to RUN unless a fresh request arrived. No automatic retries. Ordinary
execution stays open. Unverified closure is fatal and prevents rebinding.

## Retirement and limits

SIGTERM, SIGINT and fatal errors latch one shutdown deadline, fence new
commands and visits, and wake the owner. Repeated notifications cannot
cancel drain. Keep captured releases admissible. Settle the administrative
operation, then close Dispatcher to invalidate gestures, cancel pending
steps and signal holds even at zero occupancy. Join protected cleanup
before DeviceRouter closes persistent owners and services release debt.
A failed dispatch drain prohibits router close. Report errors by phase
and type without exception contents. Failures return nonzero.

Provisional seconds from [045](045_APPLICATION_ASSEMBLY.md) are 10 for
file work, 5 for administrative start, another 5 for cleanup, 10 combined
for dispatcher and router, 30 overall from stop. Timed asyncio.wait
observes retirement without cancelling writers. An overdue administrative
close stays fenced and owned while independent graph retirement proceeds.
Continue observing overdue work within the remaining monotonic stop
budget. Treat even a late completion as a failed stop. On exhaustion
report uncertainty and exit the application loop. Python runner cleanup
may cancel remaining tasks or wait on workers. Kernel I/O can outlive
these budgets. A wedged process needs an external stop and manual
equipment inspection before restart. No hard exit guarantee or supervisor.

## Automated evidence

Cloud Debian 13.7 x86_64, Linux 6.18.64, CPython 3.12.14, httpcore 1.0.9,
h11 0.16.0 and anyio 4.14.2 as installed. Run from repository root in Bash.

```sh
PYTHONPATH=.:engineering/probes timeout -k 5 420 python -B -W error::ResourceWarning -m unittest -v qualify_{010,011,014,015,022,023,025,028,030,031,033,034,035,036,037,038,039,040,041,042}
python -B -W error::ResourceWarning -m unittest -v engineering.probes.qualify_046
```

- Existing regression passed **297/297** in 180.631 s with local sockets
  enabled. The restricted sandbox initially denied socket creation
  (238 errors). No unexpected regression on rerun.
- [Focused suite](../probes/qualify_046.py) passed **20/20** in 2.482 s.
  Simulation covered startup, both backups, exhaustion, canonical overflow,
  diagnostic canaries, partial unwind, stop before admission, listener
  reversals and failures, timeout escalation and failed dispatch fencing.
  Fifty duplicate-request cycles retained graph identity after file removal,
  stable descriptor count and no residual tasks after stop.
- Controlled loopback peers and simulated controls exercised persistent
  TCP and HTTP reuse, mute prediction, selection and recipe continuation,
  blocked HTTP cancellation, a 60-second recipe wait and original-target
  keyup after changing rooms, including release during administrative drain.
  Only the test fixture redirects the Denon port.
- Two real Linux child processes entered default RUN and explicit CONFIG,
  observed achieved modes after USR signals and exited cleanly on TERM
  and INT respectively. Transition races used direct loop notifications.

No architectural departure requested. Bind settings wait for server work.
The listener double establishes no HTTP or LAN qualification. Retain direct
trusted LAN access on 9090 in CONFIG as a future requirement. Persistence,
real server lifecycle, editor, Test Remote and integrated Pi qualification
remain separate. Verify the deployed Pi environment and measure budgets
before fixing deadlines. No deployment, installation or live commands.
[Prior Pi evidence](040_INTEGRATED.md#owner-qualification) remains 297/297
at fa6de6e and 25 distinct stages across revisions with synthetic controls.
Retain [Denon observations](037_SYNTHETIC_CONTROLS.md), [uncertain
interruption](041_CANCELLATION.md) and [HTTP correction](042_CANCELLATION.md).
