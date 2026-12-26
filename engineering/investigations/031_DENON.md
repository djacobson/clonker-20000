# 031 — Denon behavioral completeness and optional pacing

Compared [Clonker 10000](https://github.com/djacobson/clonker-10000/tree/c908b67f390159556c0a7476a84d5857f9ce0511/firmware/clonker)
at `c908b67f390159556c0a7476a84d5857f9ce0511` with
[Linux main after #36](https://github.com/djacobson/clonker-20000/tree/8e2b7ce28da0eb7f5a926c68feb351b5eddb2d08/clonker)
at `8e2b7ce28da0eb7f5a926c68feb351b5eddb2d08`. Paths below start
inside those packages unless stated otherwise.

**Finding.** All eight intentional TCP translations and the adaptive
curve were already present. Main always enforced spacing, even without
input timestamps. DE-003 changes that default. No lost receiver command
was identified. End-to-end routing and historical diagnostic detail
remain incomplete. No other behavior was restored.

## Source inventory

| Original behavior and source | Classification | Linux comparison |
|---|---|---|
| devices/device_types.py and device_config.py validate device/command choices. Denon supports HTTP (suggested 8080) and Wake-on-LAN. devices/device_adapters.py resolves WoL separately, caches ordinary fundamental selections and resolves toggle branches dynamically. | MISSING | Runtime configuration, cache, WoL dispatch and action resolution await integration. Caller must supply a validated Denon action. |
| devices/device_adapters.py resolve/execute and devices/denon.py tcp_command, TCP_COMMANDS and _TCP_PAYLOADS. Exact fundamental or custom GET under /goform/formiPhoneAppDirect.xml? for MVUP, MVDOWN and enabled extended MUON, MUOFF, MSQUICK1–3, MSMOVIE. | PRESERVED | route, _PATHS and _PAYLOADS share the whitelist. ASCII name plus CR, no arbitrary TCP. Unsupported direct sends raise. Action ID alone never selects volume. |
| DENON_EXTENDED_TCP true at module load. False would limit TCP to volume. | DORMANT / EXPERIMENTAL | Linux always includes the enabled set. No switch for the alternate map. |
| Other valid HTTP commands use generic HTTP at selection time. | MISSING | route returns None. Shared HTTP exists but no integrated fallback executor. Never convert TCP failure into an HTTP retry. |
| device_config.json and actions.py select Den volume and mute on Denon, Sunroom volume and mute on Roku, both power toggles on Roku. MUON/MUOFF are fundamental GET branches. | PRESERVED | Both explicit mute commands translate. Neither tree defines a Denon TCP power command. Sunroom CEC routing and experimental choice are owner-confirmed in [030](030_ROKU_POST.md). |
| actions.py _toggle_next starts on, flips on accepted fundamental mute/power per room and action, ignores volume. | MISSING | Dispatcher history and OLED feedback await integration. DE-001 is a future correction. No verified state follows from write success. |
| Both rooms use Roku Home, 3000 ms wait then Denon Quick Select in Movie, Music and Vinyl. Den Audio Cycle uses MSMOVIE. | PRESERVED | Matching custom steps use the same TCP path and stream as fundamentals. [003](003_DEVICE_PROTOCOLS.md#denon-avr) records owner intent and prior receiver success despite generic HTTP wording in historical configuration docs. |
| actions.py retains blocked work by device type across TCP/HTTP, passes enqueued_at, advances recipe waits after completion and handles global cancellation. | MISSING | Future Dumb Queue and dispatcher own those obligations. Denon admits one operation without backlog. |
| _adaptive_pacing_ns, _reset_volume_timing, ready, remaining_seconds and send_command use _volume_direction, _volume_observed_ns and _next_send_time. | ADAPTED | Command.name and observed_ns on _previous, spacing_ns and absolute eligible implement the same post-success rule, now selectable. |
| connect, connected_host, _host_from_endpoint, _socket, _connector, _host and _endpoint keep one persistent receiver on TCP_PORT 23 across HTTP port changes. | PRESERVED | select normalizes IPv4 and ignores HTTP port. One Session per owner. Changing TCP destination retires pending and established work. No idle expiry. |
| _socket_pool, _pool, wifi.radio check, net/tcp.py TCPConnector repeated 10 ms connect probes and errno conventions. | OBSOLETE PLATFORM WORKAROUND | Linux nonblocking connect readiness and SO_ERROR replace CircuitPython mechanics. |
| SOCKET_TIMEOUT 1 s, sendall and cooperative setup. | ADAPTED | Partial write progress and caller deadline covering setup, pacing and send. NativeSession comparisons remain separate. |
| poll_rx, _readable and _drain_rx use _poller, _next_rx_poll_ns, 50 ms RX_POLL_INTERVAL_NS, POLLIN/error flags, up to eight 256-byte _rx_buffer reads, temporary zero timeout, benign errno 11/35 and fatal EOF. | ADAPTED | Session services idle and active readiness, up to 4096 bytes per turn. _reports carries CR fragments and discards over 256 bytes through CR. Original production discarded status. Neither associates it with acceptance. |
| cancel_connect only abandons establishment. close and _retire detach, unregister and close independently, clear timing and propagate primary connect/send/receive failures. | ADAPTED | cancel retires any pending stream while retaining selection. close forgets selection. Failure retires, preserves write evidence and requires fresh explicit demand. No uncertain replay. |
| main.py PERF_FULL controls DENON_PERF_ENABLED. PERF_NAMES and _record cover connect/send/total success and failure. | DORMANT / EXPERIMENTAL | Optional historical timing hooks have no direct Linux counterpart. |
| _record_failure, _record_close_error, _connector_close_error and net/failure_diagnostics.py capture errors best effort. | ADAPTED | Command outcome, Session diagnostics and Operation timestamps, calls and accepted bytes separate local delivery from failure. No radio snapshot dependency. |
| transport_snapshot, _transport_stats, _connected_at_ns and _last_send_ns expose connection/send ages, reuse, close reasons, errors, RX activity, timing samples, detent gap and minimum spacing. | OWNER REVIEW REQUIRED | Linux lacks the complete adapter snapshot and aggregate gesture counters. Decide whether field comparisons warrant these beyond retained records and probe output. No counters added. |

## Timing and evidence

The [original implementation](https://github.com/djacobson/clonker-10000/blob/c908b67f390159556c0a7476a84d5857f9ce0511/firmware/clonker/devices/denon.py#L519-L709)
sets MIN_COMMAND_INTERVAL_NS to 50 ms, VOLUME_FAST_INTERVAL_NS to
25 ms, VOLUME_ATTACK_NS to 80 ms and VOLUME_RESET_NS to 200 ms.
For increasing same-direction volume observations less than 80 ms apart,
take k as the whole milliseconds remaining to 80 ms, capped at 60.
Subtract floor(25,000,000 × k² / 3600) ns from baseline. Thus 40 ms
gives 38,888,889 ns and 20 ms or faster gives 25 ms.

The 200 ms check is redundant for output because 80 ms already returns
baseline. The current sample seeds the next comparison even after inactivity.
Reversal, missing or non-increasing time and non-volume sends restore
baseline after that send. Nothing shortens an already scheduled interval.
Only completed writes advance timing. Retirement clears it.

[Denon](../../clonker/devices/denon.py) now skips curve evaluation and
previous-command retention by default. Choose `Denon(adaptive_pacing=True)`
at construction to reproduce historical behavior. Existing paced 014,
015/023 and 022 trials opt in explicitly. Service still clips waits to
eligibility and deadlines, drains receive data and never sleeps to pace.
One admitted demand produces at most one command. The future dispatcher
must preserve monotonic input timestamps and schedule owner wakeups.

Historical evidence from the original docs/FIRMWARE_NETWORK.md and
docs/DEVELOPMENT_HISTORY.md includes 15/15 adaptive checks, 12/12
switching checks, 5/5 receive comparisons and observed 25 ms pacing.
See firmware/tests/test_denon_adaptive_pacing.py for synthetic clock,
premature-send and failure cases. [014](014_DENON_TCP_ADAPTER.md)
covers memory/drain, switching and MV? diagnostic transfer.
[015](015_REAL_DEVICE_DENON_QUALIFICATION.md) and
[023](023_PI_QUALIFICATION_DENON_ASYNCIO.md) record prior paced Linux
equipment trials. None establishes an AVR rate limit or qualifies the
new unpaced default on equipment.

## Cloud qualification and optional Pi repeat

From repository root in the dependency-verified environment, use only
synthetic clocks and ephemeral loopback peers. Keep assertions enabled.

```bash
export PYTHONPATH=.:engineering/probes
python -B -W error::ResourceWarning -m unittest -v qualify_010 qualify_011 qualify_014 qualify_015 qualify_022 qualify_023 qualify_025 qualify_028 qualify_030 qualify_031
```

[031](../probes/qualify_031.py) checks immediate eligibility, early
service, exact boundaries, reversal, inactivity, discrete interruption,
close and uncertain prefix without replay. [014](../probes/qualify_014.py)
checks real loopback bytes, including default operation and paced bursts.
Record platform, revision, counts, duration and stderr on Pi. No deployment
or equipment contact here. Compare physical rotary feel only when actual
controls are available. Integrated ordering and mixed traffic remain open.

Cloud CPython 3.12.14, httpcore 1.0.9. Sandbox initially denied sockets.
With loopback access the existing 115 tests passed in 89.228 s. The
expanded run passed 119/120 in 90.422 s. In 023 POLL test_cancel_wait
the peer saw only MV? instead of MV? then MVDOWN. The interrupt matched
even the first down if the query still gated it. The test now distinguishes
the first down by operation identity and targets a subsequent paced down,
keeping the exact wire and cancellation assertions. No transport change.

Before fixture cleanup **120/120 passed in 89.114 s**, including both cancellation modes.
All three socket-enabled runs emitted an unraisable ResourceWarning for
an unclosed loopback socket during 010 test_churn. Descriptor samples remained
stable despite the warning.
No remaining assertion regression observed.

### Churn listener cleanup

Before editing, an isolated run of `qualify_010.Transport.test_churn`
reproduced the warning. A temporary listener trace matched the exact
loopback address and port in the warning. The parent closes its listener
after spawning and accepted peers already close individually. The spawned
[009 serve helper](../probes/qualify_009.py) left its own copy open.

The child now wraps setup and all 1,000 exchanges in `with server:`.
Timeouts, peer behavior, assertions and 250-cycle samples are unchanged.
Direct loopback checks confirmed a closed listener (file descriptor −1)
and peer EOF after both a successful exchange and a deliberately invalid
byte that raised the original assertion. The isolated churn rerun with
allocation tracing and `-W always::ResourceWarning` passed without warnings.

After cleanup the full command above passed **120/120 in 89.096 s**
on CPython 3.12.14 with `-W error::ResourceWarning`. Combined stdout
and stderr showed no warnings, ignored exceptions or failures.
