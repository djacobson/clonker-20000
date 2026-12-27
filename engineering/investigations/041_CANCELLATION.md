# 041 — Production cancellation and the first 040 stop

> Historical record. See [completed owner qualification](040_INTEGRATED.md#owner-qualification)
> for final results and the current private archive location.

**High confidence in the interruption mechanism, unresolved response boundary.**
The first [040](040_INTEGRATED.md) cancellation tested the duration of a
fresh exchange by accident. Both cancel and shutdown sleep 90 ms from
press, then call global Dispatcher.cancel before Controls.release.
Neither waits for successful tap retirement. The later 450 ms assumptions
about established holds are vulnerable too. The failure gate worked.
Ordinary release cannot cause this interruption of the tap.

## Evidence retained

Owner summary for Pi Zero 2 W, 53d8f9b, regression 279/279, first 21 live
stages reported passed. Preserve the original private ~/040-cancel-9891.json
unchanged. This analysis did not access the Pi or independently observe focus.

|ms from press|Observation|
|---:|---|
|0|Normalized Right press|
|1.31|POST /keypress/Right started, generation 1, fresh|
|94.33|Probe logs cancellation just before invoking it|
|94.52|Normalized release|
|96.36|HTTP row 200, UNCERTAIN. Dispatcher UNCERTAIN with CancelledError|
|99.27|Application closed event|

One attempt, peak outstanding one, final pending/outstanding zero.
104.6 ms total, descriptors 7→7, sockets 2→2, tasks 1→1. No reported
abandonment or cleanup error. Completed false, command_or_http true.
[Trial._request and result](../probes/qualify_040.py) log router outcomes
and latch failure. drain joins then checks it, stopping before the next
Right and Home. The result timestamp includes unwinding. It cannot date
header arrival relative to cancellation or measure an uninterrupted RTT.
Resource counts support orderly exit without proving peer state.

## Reachability at this revision

[Controls](../../clonker/controls/__init__.py) owns edge latches and
promotion timers. [Dispatcher](../../clonker/actions.py) owns operation
tasks. cancel(predicate) takes and retires matching pending items and
marks matching active work cancelled. It requests task cancellation only
before the cleaning phase. Even a completed step then loses continuation.
Global cancel additionally clears gestures and all pending Dumb Queue work
and signals all holds through the [router](../../clonker/device_router.py).
Active capacity stays charged until _finish, including cleanup. Cancelling
a timer or clearing pending work alone never interrupts I/O.

|Trigger|Can it interrupt an active HTTP tap? Current path and limits|
|---|---|
|Short press/release|No. press admits immediately. release removes gesture demand even while the tap is pending or active.|
|Long press|No. retired needs successful tap completion. _eligible and _promote respect press +250 ms and recheck identity. _stop cancels a timer or selectively cancels only an unowned down ticket. An owned down gets release_button instead.|
|Rapid presses|No. Duplicate held edges ignored, same-key release debt can block re-press. Fresh edges submit separate work.|
|Direction reversal|No implicit cancellation of opposite arrows. Roku._extend makes opposite volume debt due and waits for maintenance before new down.|
|Rotary|No. volume submits detents. Native extensions adjust braking, discrete requests serialize. No physical encoder orchestrator yet.|
|Room selection|No. select changes future routing. Existing gesture retains original room, target and ticket.|
|Custom Action|No preemption on run or selection. A caller explicitly matching its active step or cancelling globally can interrupt HTTP. Pending waits can be removed without I/O. Failed or uncertain steps stop the recipe.|
|Save/replacement|No automatic path. Unchanged saves must leave work alone. Future changed activation could close the old dispatcher. Preserve original routes through cleanup.|
|Capacity|No eviction. Admission can raise OverflowError, promotion can defer. Release debt bypasses admission.|
|Device failure|No automatic dispatcher cancel. Error or deadline can independently end the exchange, including writer cancellation on timeout. Denon reader cancellation is separate.|
|Established network outage|No implemented detector invoking global cancel. Future recovery could select affected work or reset globally. One uncertain result cannot establish an outage.|
|Shutdown/restart|Yes. Dispatcher.close closes admission, cancels globally and joins. Trial.run follows with router close, including after trial interruption. Forced process death offers no such guarantees. No production restart supervisor path here.|

The only internal selective call is Controls._stop. Dispatcher.close is
the internal global caller. Trial.sequence directly exercises the public
API. The probe timeout or live signal handler can cancel the trial, indirectly reaching close.
See [application decisions](../decisions/APPLICATION_ARCHITECTURE.md)
on configuration, Dumb Queue and progressive recovery. Application policy
for changed saves and outages remains open.

Thus the specific overlap should be exceptional in normal use. It is
quite plausible when forcibly stopping busy work or deliberately cancelling
on a clock. Slow peers, connection setup and scheduling can widen exposure.
No field rate or specific source of delay follows from one run.

## Where acceptance lives

1. [Session.request](../../clonker/net/http.py) admits one owner, retires
   stale state, chooses a generation and waits on a separate _exchange
   task with an absolute deadline. The trace marks possible_send at send
   activity, before proof of receipt. Cancelling the dispatcher task
   interrupts asyncio.wait. Session._retire detaches the connection,
   cancels an unfinished writer and runs separate join/close maintenance.
2. httpcore yields the response after parsing the status line and complete
   header block. _exchange stores status **before** checking send failure,
   _check_head, consuming framed data even in discard mode, validating
   length and exiting the stream context. A 200 therefore establishes a
   parsed head, neither successful local validation nor end of body,
   acceptance, physical execution or completed retirement.
3. The waiter checks deadline and writer.result(), chooses retention or
   retirement and sets Operation.outcome to complete before awaiting final
   _observe. DeviceRouter._request preserves that complete result even if
   observation raises. _response accepts complete 2xx and fails other
   statuses. Dispatcher feedback/history precede separate executor cleanup.
   Cancellation during **subsequent retirement** cannot erase that acceptance.
4. Earlier cancellation records cancelled (9102). For a new attempt with
   possible_send, _interrupted returns UNCERTAIN with the exception.
   Before possible send cancellation is CANCELLED. Failure without possible
   send is FAILED. The probe's HTTP outcome field repeats the router
   classification, not the raw Operation state. See the
   [API contract](../../docs/NETWORKING_API.md) and [router tests](../probes/qualify_036.py).

**Assessment.** The live evidence warrants retaining UNCERTAIN. A partial
reply requires it. There is also a reproducible implementation gap between
successful writer return and waiter resumption. The cancellation handler
can discard an already validated complete response, even though no
stream work remains. This is overly conservative against the complete
2xx intent, distinct from losing an already recorded complete outcome.
It is a candidate transport correction, unproven as the Pi cause.
The confirmed qualification defect is using elapsed time as proof of phase.

## Consequences and recovery

A Right movement may already have occurred. A tap creates no keyup debt.
Global cancellation clears promotion but retains the pressed latch until
the edge. Failed tap retirement also prevents promotion. Never replay
uncertain work. History advances on acceptance only. Dispatcher.last_failure
and feedback expose uncertainty, without making it an admission veto.
Future OLED feedback should identify original room/action and unknown
effect separately from release or cleanup trouble. Local selection remains
available. Only the trial imposes a sticky stop on subsequent inputs.

Successful retirement wakes scheduling. The next same-endpoint request
uses a fresh generation after cancelled exchange retirement. Pending or
failed retirement fences conflicting routes including aliases. A failed
close requires recovery, and queued conflicts can delay join. Independent
groups can proceed under local uncertainty. Global cancel itself discards
unrelated disposable work too. Queue idle alone never certifies release.

[Roku._down](../../clonker/devices/roku.py) registers debt before sending,
forgets an unsent failure and makes a possibly sent failed down due now.
An established hold survives queue retirement. Global cancellation requests
compensation even across rooms. _maintain owns keyup outside dispatch,
with shielded waits. A failed or uncertain up retains debt for bounded
defensive releases after 0.5 and 2 seconds. These are stop attempts,
never another tap or down. Exhaustion records unknown, reports abandonment,
blocks new native downs and surfaces at close. A fenced session can prevent
release altogether. Repetition including volume may continue, requiring
independent physical intervention.

## Offline evidence

Cloud Python 3.12, httpcore 1.0.9. 144 tests passed in 92.922 s with
ResourceWarning promoted to error. Loopback sockets required permission
outside the restricted sandbox. No equipment tests.

```bash
python -B -W error::ResourceWarning -m unittest engineering.probes.qualify_{025,035,036,038,039,040,041}
```

[041](../probes/qualify_041.py) uses the 040 fixture and real loopback HTTP.

* After successful tap drain, cancellation stopped the armed timer.
  Only Right and fresh Home were requested.
* With one of two declared body bytes consumed, global cancel produced
  200 / UNCERTAIN / CancelledError and the expected failed drain.
* Scheduling cancellation from the returning _exchange wrapper, before
  the waiter resumed, produced the same signature with a valid full reply.
  Both interruptions closed the generation, left zero outstanding and
  no gesture, then accepted independent Home on generation 2. The test
  deliberately submits directly after asserting the failed drain. It
  never resets trial failure. This characterizes current behavior, not
  a permanent requirement to discard valid replies.

Retain [038](../probes/qualify_038.py) delayed close after completion and
[039](../probes/qualify_039.py) slow tap, timer, in-down and retired hold
cases. For further deterministic coverage gate promotion at its callback
and cancel after successful retirement. Gate HTTP at pre-send, sent with
no response, status line without header terminator, parsed head awaiting
body, missing final chunk, stream exit, writer return and retirement.
Use peer barriers plus client trace acknowledgements, never peer write
alone. Assert no status before full head, no acceptance on invalid or
incomplete framing, pre-send cancellation, post-send uncertainty until
validated completion, preserved complete result through delayed/failed
close, no replay, correct fences, original-target compensation and fresh
recovery. Include complete non-2xx and deadline races as controls.

## Review and resumption

Proposals only, subject to owner approval.

* **Application.** Keep ordinary edges unchanged. Prefer local recovery.
  Stop admission at orchestration level before planned replacement, allow
  bounded drain where safe, then close dispatcher before router. Preserve
  original owners and escalate unresolved fences. Avoid automatic global
  action based solely on one uncertain command.
* **Transport.** Review preserving a demonstrably successful in-deadline
  writer result already available at cancellation. Require evidence of
  ordering, retain cancellation of continuations and independent cleanup
  reporting. Never wait for speculative success or infer it from status.
  Resolve deadline precedence and test before changing the contract.
* **Qualification.** Separate intentional in-flight interruption (offline)
  from live gesture cancellation. Add probe-only timestamps for successful
  retirement, due time and down ownership, raw outcome, phase, trace,
  possible_send, received count, writer completion and settled cleanup.
  Preserve original failure checks and distinct artifacts.

After review, rerun full Pi regression on the reviewed revision plus 041.
Reconcile private stage IDs first. The [runbook](040_RUNBOOK.md) lists
13 rows before cancel and eight paired trials later. The reported 21
passes alone cannot identify which rows remain. Preserve prior results.
Use the runbook's confirmations, deadlines, harmless menu, independent
stops, audio limits and abort procedure for each approved trial.

1. For cancel and shutdown, observe accepted Right and successful ticket
   retirement with promotion still armed and before the actual due time.
   Cancel immediately in that turn, release and drain. Require exactly
   one tap and no down/up. If the window is missed, release safely,
   reconcile any debt and stop as missed coverage. No delay tuning.
2. On a separate Right press require accepted down with matching active
   owner before global cancel. Release, verify one original-target up,
   debt cleared and physical stop. Require independent accepted Home for
   cancel. For shutdown confirm held Left before close and verify its up.
   Bound every wait by the stage safety budget. Stop on any discrepancy.
3. Require exact paths, accepted results, zero pending/outstanding,
   clean retirement and shutdown, stable resources and separate physical
   observations. Preserve failures and investigate before progressing.
   Complete outstanding Sunroom stages including sustain and unverified
   native/discrete single, slow, fast and reverse pairs. Both rooms last
   with two observers. Review evidence before closing Chapter 9.
