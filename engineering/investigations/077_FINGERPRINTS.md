# 077 — Fingerprinting the Gremlins

Based on [076](076_ACTION_HISTORY.md), merged as c4f4a58. See
[architecture](../../docs/ARCHITECTURE.md#transport-evidence) for counter
semantics and [the catalog](../../clonker/system/diagnostic_catalog.py)
for the permanent field order. No changes to the passive recorder.

## Implementation and review map

* `actions.py` observes configured normalized volume attempts and successful
  admissions through the router. `device_router.py` selects the existing
  receiver, binds the ticket and step, and enumerates current owners.
  `net/evidence.py` supplies task-scoped scalar correlation, numeric aliases
  and exception class/errno extraction. It has no incident policy.
* `net/tcp.py` emits 9001 operation and 9002 close failures separately.
  9003–9005 cover connect, terminal write and retirement. Reuse Operation
  timestamps, accepted/requested bytes and longest send. Save the action
  when admitting a write because cancellation may retire it during cleanup.
  `devices/denon.py` counts already parsed reports. `denon_async.py` adds
  spacing, direction, readiness and interrupted command evidence (9305).
* `net/http.py` emits 9101 failure and 9102 cancellation. The existing
  httpcore trace saves the first failed phase on Operation. Preserve the
  native possible-send flag, status, completion test and retirement updates.
  9103–9105 cover result, retirement and exchange start. `devices/roku.py`
  uses existing hold counters and records release attempt, lateness and
  result (9304). A complete HTTP exchange may have a non-2xx status.
* `net/websocket.py` uses Failure and Cleanup for 9201–9204 covering native
  fault, open, close and warnings. Aborted and unresolved closes retain
  WARNING and the original message. `devices/lg_webos.py` adds channel
  role/generation, command duration/reuse and primary failures (9301–9303)
  alongside Transmission and existing 20112–20114 router evidence.
* `main.py` extends the weak run lookup with denon, roku, http and lg
  providers. Samples expose detached owner state, native failure tuples,
  resource fences and counters. The runtime provider reads two aggregates
  from a one-second timer. No per-poll logging, packet history, Linux
  resource scans, added I/O tasks, dependencies or writes to storage.

## Rendered evidence

Selected records from one offline [controlled run](../probes/test_fingerprints.py),
rendered with diagnostics.render. Numbers and monotonic times are run-local.
The Roku and LG doubles bind explicit test tickets. Durations include test
instrumentation and carry no performance significance.

**Denon.** Two of five bytes reached local TCP. Close failed separately.
The next queued command opened a new generation. A subsequent command reused it.

```text
9001 TCP setup, service or deadline failure invocation=1 step=0 generation=7 phase=send exception=ConnectionResetError errno=104 deadline_s=617.195906937 delivery=uncertain
9004 TCP write invocation=1 step=0 generation=7 reused=False accepted=2 requested=5 outcome=failed elapsed_s=0.001863878999984081
9002 TCP close attempt failed generation=7 exception=OSError errno=5
9003 TCP connected invocation=2 step=0 owner=5 generation=8 elapsed_s=8.716800005004188e-05
9004 TCP write invocation=4 step=0 generation=8 reused=True accepted=7 requested=7 outcome=complete elapsed_s=7.76460000224688e-05
```

Four normalized attempts including one refusal produced one reversal,
three admissions, three executions, three writes, one partial, one
reconnect and two injected unsolicited reports. Default pacing stayed off.

**Roku.** Lost response to keydown. The independent compensating keyup
succeeded on a fresh generation. No replay of the uncertain down.

```text
9101 HTTP exchange failed invocation=51 step=2 owner=13 operation=1 phase=receive_response_headers exception=ConnectionResetError errno=104 delivery=uncertain
9104 HTTP retirement owner=13 operation=1 generation=1 reason=failed cleanup=closed error=None overdue=False elapsed_s=0.0011088570000765685
9105 HTTP exchange invocation=None step=None owner=13 operation=2 generation=2 reused=False deadline_s=618.232169549
9103 HTTP result invocation=None step=None owner=13 operation=2 generation=2 outcome=complete status=204 elapsed_s=0.0009950270000445016
9304 Roku release owner=13 attempt=1 late_s=0.00019928000006075308 outcome=ACCEPTED
```

**LG.** The warm pointer send failed. The native broken pipe precedes
the translated Failure and the child stop. Equipment effect remains unknown.

```text
9201 WebSocket failure invocation=52 step=3 channel=12 stage=send kind=io exception=BrokenPipeError code=32 deadline_s=624.224986783
9303 LG failure invocation=52 step=3 generation=clonker-7 stage=button send delivery=uncertain exception=Failure code=32 deadline_s=624.224986783
9302 LG command invocation=52 step=3 generation=clonker-7 reused=True pointer_reused=True delivery=uncertain elapsed_s=0.0035074370000529598
```

## Qualification and limits

CPython 3.12.14 cloud, 230/230 passed in 55.963 seconds.

Run from the repository root with Bash and loopback sockets enabled.

```sh
PYTHONPATH=.:engineering/probes python -m unittest qualify_010 \
  engineering.probes.{qualify_025,qualify_031,qualify_036,qualify_038,qualify_042,qualify_046.Lifecycle.test_application_provider,test_diagnostics,test_action_history,test_lifecycle,test_pointer,test_registration,test_lg_application,test_picture,test_fingerprints}
```

Eight focused offline tests include diagnostic sink failure, graph release,
cancellation and a failed HTTP send followed by translation and a second
close failure. The application fixture also checks correlated LG setup,
uncorrelated idle 1011 loss and a fresh action on recovery.

Two probe issues surfaced. Five LG failures reproduced on unchanged 076.
The cloud TLS contexts listed identical CA certificates in different
orders. The probe now compares sorted DER lists including duplicates.
Production trust policy is unchanged. The 042 synthetic cancelled recipe
replaced the selected room outside the dispatcher's identity map. The
fixture now replaces the corresponding snapshot entry too.

Native operation and exception notes remain available to independent
transport callers. TCP notes omit addresses and OS text. HTTP trace state,
readiness counters, LG role cleanup and adapter totals stay local for direct
inspection or provider sampling. The explicit Linux TCP snapshot still
requires a caller because it performs system calls. Wire and private parser
logging stay disabled. Operator pairing progress stays on its scoped path.
Roku abandonment still signals the loop exception handler for shutdown.
The application emits the safe loop fault and the release result.

No equipment trials or deployment. No incident pinning, persistence,
retrieval or physical input measurements. The latest owner samples cannot
recover overwritten history, and the loop timer can miss short stalls.
Defer consolidated Pi timing, resource cost and coverage to
[074](074_VISIBILITY.md#measure-before-acceptance) after combined capture
and retrieval are available.
