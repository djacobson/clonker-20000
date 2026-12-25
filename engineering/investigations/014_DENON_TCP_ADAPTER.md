# 014 — Independent Denon TCP qualification

[Work order](../assignments/014_DENON_TCP_ADAPTER.md) · [Lifecycle and protocol](../../docs/PROTOCOLS.md#linux-denon-avr) · [Probe](../probes/qualify_014.py)

## Historical transfer

Reviewed [Clonker 10000 dfeb911](https://github.com/djacobson/clonker-10000/tree/dfeb911)
and the [protocol study](003_DEVICE_PROTOCOLS.md), [transport history](009_LINUX_NATIVE_TCP.md),
[Session](010_PERSISTENT_TCP_IMPLEMENTATION.md), [native experiments](011_NATIVE_TCP_IO_FLEXIBILITY.md)
and [production regression](012_SUPPORTED_NATIVE_TCP_EXTENSION.md).

- Original firmware/clonker/devices/denon.py and device_adapters.py show
  receiver ownership by IP, HTTP port independence, cooperative establishment
  (a5fb80f), cancellation of setup and full retirement on failure. Persistent
  volume avoided repeated HTTP transactions. Expansion 51fab6f and 88cc4cc
  covers mute, three presets and movie, exactly eight names including volume.
  David verified matching Custom Actions on receivers. Generic HTTP remains
  the route for other HTTP actions. Never reinterpret failed TCP as HTTP.
- 938f25b and firmware/tests/test_denon_adaptive_pacing.py establish an
  application pacing rule, not a measured universal AVR rate limit. Successful
  send commits the next interval using input observations even with delayed
  dispatch. Reversal inherits the last interval then resets it. Preserve exact
  integer rounding, one step per detent and reset on retirement.
- docs/FIRMWARE_NETWORK.md §9.4, cd474b7, a47b011 and firmware/tests/
  test_denon_memory{,_drain}.py and test_denon_rx_maintenance.py link
  unsolicited traffic to the need for idle drains. Heavy-volume freeze did
  not recur after draining in reported trials. Cause remains uncertain.
  Reject empty reads on every iteration. DEN-17C favored readiness over
  thousands of empty exceptions. Linux can poll until the next owner wake
  instead of copying 50 ms polling and eight 256-byte reads. Production
  discarded status. test_denon_tcp.py split diagnostic MV? observations on CR.
  Linux returns bounded complete lines without storing receiver state.
- test_denon_switching.py exercised replacement and injected failures.
  Original sendall used a one-second timeout and temporarily nonblocking
  receives. docs/TCP_GREMLIN_INVESTIGATION.md describes nonblocking and
  timeout-based blocking write experiments including WSS stalls despite
  throttling. These do not justify Denon send throttles, repeated connect
  probes, guard errno 127, Wi-Fi checks or timeout flipping on Linux.
  011/012 distinguish true blocking, positive timeout and nonblocking.
  Blocking can strand the owner even after readiness.

## Linux implementation and evidence

[Denon](../../clonker/devices/denon.py) uses standard library and existing
TCP modules only. Adapter cancellation now also drops a paced or partially
sent operation and retires its stream. Idle cancellation preserves reuse.
Session handles partial writes, socket deadlines and diagnostics. The adapter
covers expiry between transport operations. The diagnostic query is explicit
and outside the routing table. No generic API changes.

Cloud Linux CPython 3.12.14 with loopback permission, assertions enabled.
Run from checkout root.

```sh
PYTHONPATH=. timeout -k 2 15 python3 -B engineering/probes/qualify_014.py
```

10/10 passed in 1.251 s. Deterministic curve cases include 79 ms yielding
49,993,056 ns and 20 ms yielding 25,000,000 ns. Peer tests check every
mapping in both contexts on one connection, input order, no early write
admission, idle and burst reports, split and combined lines, overflow recovery,
replacement including an injected MV prefix, cancellation, simulated pacing
expiry, FIN, fresh operation, native override selection and EOF cleanup.
Injected failure after all five MVUP bytes were accepted failed the command.
The next stream saw only the explicit query. Native modes exercise plumbing only.

Sample burst trace in monotonic seconds except synthetic input relative ns.
Peer time is when the harness finished reading, not packet arrival or execution.

| Input ns | Earliest | Local end | Peer read | Bytes |
|---:|---:|---:|---:|---|
| 0 | 180.152086947 | 180.152660020 | 180.152688584 | MVUP\\r |
| 20000000 | 180.202660020 | 180.203030427 | 180.203057217 | MVUP\\r |
| 40000000 | 180.228030427 | 180.228627990 | 180.228654180 | MVUP\\r |

Ran [012 regression commands](012_SUPPORTED_NATIVE_TCP_EXTENSION.md#owner-pi-regression)
once each on cloud loopback. 010 passed 8/8 in 0.773 s and 011 passed 8/8
in 0.577 s. No extended campaigns. No receiver or Pi testing here.

Dispatcher questions remain around sharing readiness waits, idle service
budgets, queue age and admission under backlog, cancellation across rooms
and whether idle FIN should affect unrelated work. Measure Wi-Fi latency,
sustained workloads and mixed responsiveness separately.

## Proposed next owner run on naked Pi Zero 2 W

Use a standalone script with explicit approved IPs, finite operation and
observation deadlines, external watchdog, timestamped service trace and
finally-close. No controls or core needed. Stop on timeout, disconnect,
ambiguous transmission, conflicting observations or unexpected behavior.
Never retry or send compensating volume changes on uncertainty.

1. Confirm receiver identity, safe low volume away from limits, quiet source
   and no competing controller. Record front-panel baseline. Send MV? twice
   with a pause, verify one connect record and compare complete numeric
   reports with the display. Service idle for a minute and log unsolicited
   traffic separately. Silence alone proves nothing.
2. With approval send one MVDOWN. Wait several seconds and confirm exactly
   one decrease independently on the panel and with a fresh query. Only then
   send one MVUP. Verify original level independently on panel and by query.
3. Only with specific approval try discrete mute or a known safe preset
   after checking stored volume and source. Verify effects independently.
   Switch approved A to B and back using queries only, checking identity,
   retirement and fresh connections.
4. Compare default Session with NativeSession using nonblocking reads and
   one write override at a time (nonblocking or short positive timeout for
   discrete then volume). Repeat only approved safe trials. Reserve true
   blocking for separately supervised isolated runs with external termination.
   Compare call durations, service gaps, observed effects and uncertainty.
   Leave final policy open.
