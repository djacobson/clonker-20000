# 029 — Roku adapter engineering knowledge transfer

Reference [Clonker 10000 at c908b67f390159556c0a7476a84d5857f9ce0511](https://github.com/djacobson/clonker-10000/tree/c908b67f390159556c0a7476a84d5857f9ce0511).
Linux baseline 19c5610 (#34). Source and historical evidence only. No execution,
equipment contact or new design approval. References below use reference
paths relative to firmware/clonker unless qualified.

**Preserve the gesture and its cleanup target.** A single sustained press
can produce three POSTs. Many volume detents can produce just two. An
unsuccessful exchange may still leave equipment repeating. Measure visible
stop and reversal as well as HTTP completion.

[Application decisions](../decisions/APPLICATION_ARCHITECTURE.md) govern.
Read alongside [dispatch](002_APPLICATION_ARCHITECTURE.md),
[protocols](003_DEVICE_PROTOCOLS.md), [platform](004_PLATFORM_WORKAROUNDS.md),
[hardware](005_HARDWARE_REUSE.md), [comparison](006_COMPARATIVE_ARCHITECTURE.md)
and [HTTP history](017_HTTP_LIBRARY_INVESTIGATION.md). The inventory describes
active source behavior unless marked otherwise. PRESERVE denotes observable
requirements, ADAPT retains intent with Linux facilities. Historical evidence
is grouped by subsystem below. Treat details without reported tests as
source observations.

## From configuration to the wire

**PRESERVE — configurable commands.** device_config.py v5, devices/device_types.py,
www/index.html and www/remote.html separate editing and dispatch. Roku ECP is
enabled, port suggestion 8060, HTTP or Wake-on-LAN, no pairing or attributes.
The editor derives kinds and default port from type metadata. Keep explicit
target, method and path, toggle on/off commands and ordered Custom steps with
wait_after_ms (final zero). HTTP allows GET or POST, empty placeholder or
slash path up to 512 characters. Preserve query and case. Validate once per
revision and check runtime availability. WoL takes its own route before HTTP.
The editor's suggested port matters since raw HTTP defaults to 80.

Compare recipes/david-roku-denon-starter.json (Den navigation on Roku,
volume on Denon, Sunroom volume and both mute directions on Roku, Power on
both toggle branches, Custom Home steps) with recipes/david-lg-webos-starter.json
(alternate device commands for similar intent). Use private verified targets.
No volume strategy belongs in the schema.

**PRESERVE — recognition.** devices/device_adapters.py:79–265,287–469
checks type and kind. prepare_cache builds room/action entries and separate
hold entries, skipping disabled types and toggles. publish_cache installs them.
Resolve the selected toggle branch at execution. For Roku HTTP only, these
POST rules apply to Fundamental Actions. All paths below start /keypress/.

| Action and map in devices/roku.py | Dispatch and effect |
|---|---|
| volume-up/down, VOLUME_COMMANDS VolumeUp or VolumeDown | ROKU_VOLUME_HOLD maps path to up/down. The configured keypress normally becomes a temporary native hold. |
| nav-up/down/left/right or skip-back/forward, BUTTON_COMMANDS Up Down Left Right Rev Fwd | ROKU_BUTTON_TAP sends configured keypress. Cached ROKU_BUTTON_HOLD handles explicit physical events only. |
| TAP_COMMANDS home/Home, back/Back, select/Select, play-pause/Play, mute-toggle/VolumeMute | Exact action/path pair selects ROKU_TAP. No native hold. |
| Power, unmatched commands, GET, other HTTP devices, Roku Custom steps even with identical paths | Generic single exchange. No inferred repeats, pairing of raw down/up, or hold cleanup. |

The first two rows test membership within each family, allowing remapping.
A volume-up action mapped to VolumeDown drives **down**. An arrow mapped
to Fwd holds Fwd. Test these separately from exact Home matching. Empty
Fundamentals can be no-ops. A missing Custom destination at execution fails.
A generic raw keydown can escape all release safeguards. Never use such a
command as a substitute for a managed gesture in qualification.

**ADAPT — scheduling.** actions.py:42–115,118–284,284–651. Physical and
Test Remote share dispatch. A remote action alone carries no physical edge.
dispatch and dispatch_hold validate before bounded admission. Reference
capacity 16, reusable task identities, full admission raises. poll skips
future work and completes at most one eligible command per pass. An unfinished
request blocks later due work of its device type that pass, leaving other
types eligible. Keep the same task across advances. accepted means the
step may retire, including a local extension. One Custom task resolves each
step, waits from acceptance and moves to the tail even for zero wait.
Denon matching Custom TCP remains a separate exception. Never reserve
equipment during waits. Predict toggle direction per room/action starting
on, flip after acceptance only. Volume bypasses this bookkeeping. See
[deferred implicit unmute](../DEFERRED_ENHANCEMENTS.md).

Execution exceptions cancel adapters before recycling slots, discard pending
work globally and report failure. fail_async handles late failure without
undoing toggles. clear optionally resets them. Raised Roku maintenance
errors reach main.py's maintenance warning path independently. Linux keeps
central bounded admission, necessary ordering and progressive recovery.
**REMOVE CANDIDATE** — bytearray/free mask storage, global type barrier
and global discard as automatic Linux requirements. They neither define
Roku behavior nor establish Linux capacity or failure scope.

**PRESERVE — input semantics.** controls/buttons.py and controls/physical.py
(HOLD_BUTTONS, NAV_BUTTONS, dispatch_hold_button, retry_pending_releases,
poll_pending_holds, poll). Active-low debounce defaults to 30 ms, with
10 ms release on the six hold buttons. NAV_PRESS_FIRST=True queues one
tap immediately. Without native support use ordinary dispatch. Only after
successful admission track original room, action, device, command, adapter,
press time and promotion in _hold_rooms. Process releases before promotions.
A short release sends nothing more. Still pressed at a serviced 250 ms
threshold queues down. An initial extra move is possible. Release queues
matching up on the saved target. Failed release admission lives in
_pending_releases, retried before promotions and before accepting that
button again. This consumes no HTTP retry. **DORMANT** — release-first
classification delays short taps until release. **ADAPT** debounce to GPIO
measurements while preserving edge order and prompt response.

controls/encoders.py poll decodes quadrature, ignores unchanged samples,
drops partial motion on invalid transitions, accumulates signed progress
(default four transitions, selectable one/two/four with optional inversion).
physical.poll dispatches one selected-room volume action per reported sign
subject to sleep gating (rotation cannot wake), touches or shows directional
OLED feedback and treats encoder push as mute. Custom selection is separate.
A missed edge, admission failure, delayed service and equipment repeat are
different sources of apparent lost motion. Timestamp admission separately
from physical observation and transmission.

## Adapter inventory

[Complete module](https://github.com/djacobson/clonker-10000/blob/c908b67f390159556c0a7476a84d5857f9ce0511/firmware/clonker/devices/roku.py)
defines functions and module state, no local classes. All reference rooms
share one request slot, one volume record, one button record and one
http_transport.PersistentConnection. These limits are independent.

### Policy and ownership (lines 26–228 and 688–770)

- **PRESERVE** transport_for selects TRANSPORT_POLICY by action (all
  specialized rows persistent, power and unknown generic). HOLD_TRANSPORT
  independently selects persistent for physical holds. Either policy permits
  generic, invalid selection raises ValueError. send delegates to persistent_send
  (POST only) or http_transport.send. tap checks POST and button membership
  or exact ordinary pair, then uses _request for a task or send synchronously.
  The router supplies the additional action-family guard.
- **ADAPT** owned_by_other feeds the scheduler, excluding _VOLUME_RELEASE
  and _BUTTON_RELEASE sentinel owners. _busy also protects these from other
  callers. _request serializes even queued generic Roku HTTP. It stores
  _owner by identity and _signature (endpoint, method, path, transport).
  Begin once, advance persistent or poll _transient HTTPTransaction.
  Busy or unfinished returns None. Completion clears all three fields.
  Changed signature raises RuntimeError. Exceptions invoke _cancel_request,
  which detaches state and closes the transient or active persistent owner.
  Preserve immutable identity and exclusivity through cancellation.
- **PRESERVE** cancel_active from adapter cancellation spares ongoing
  maintenance owners, cancels ordinary work and marks both recorded holds
  pending. It does not establish release. **ADAPT** close from device
  shutdown/activate cancels even active work, attempts synchronous volume
  then button up through nested finally blocks, resets both and calls
  persistent_close. This final path can bypass pacing and lose unresolved
  state. activate logs retirement failure and still publishes. Keep old
  cleanup targets alive through Linux configuration replacement.
- **ADAPT** _persistent uses PERSIST_REUSE_MS=1000. persistent_poll delegates
  idle retirement, persistent_close retires resources, persistent_send is
  the synchronous convenience path. **REMOVE CANDIDATE** synchronous driving
  in the event loop and module singleton as the ownership boundary.

### Volume (lines 229–456)

- **PRESERVE** device_adapters.execute calls volume with endpoint, direction,
  task and enqueued_at as observed_ns (fallback monotonic now). Invalid
  direction or empty endpoint raises ValueError. _path chooses VolumeUp/Down.
  _send derives the policy action and POSTs via _request or send, wrapping
  OS/value failures with endpoint and path. held_direction reads local intent.
- VOLUME_MODE="hold", VOLUME_BRAKE="fixed" are startup switches. Before
  sending down, record _endpoint, _direction, provisional _started and
  _deadline, and seed _volume_observed_ns. Resume the same owner before
  testing expiry. On success restart both clocks at completion. Exceptions
  mark _release_pending even on resumed down. Return True for new successful
  down, None while waiting. Matching unexpired movement returns False
  (accepted extension), with no I/O. Set _deadline from current service
  time plus IDLE_RELEASE_NS (100 ms). **Immediate demand braking** means
  fixed idle release without a velocity-dependent tail. It cannot stop
  instantly at the last edge. Queued detents can extend demand late.
- At or beyond deadline or _started + MAX_HOLD_NS (2 s), on reversal,
  endpoint change or pending cleanup, invoke release before another down.
  Continued demand can restart after release. While old state remains,
  defer. Reversal can start the opposite down in the same turn after
  completed up. _reset clears target, clocks and retry state and calls
  _reset_volume_timing to forget only the previous observation.
- **DORMANT** VOLUME_MODE="keypress" sends one keypress per admitted
  detent with no hold state, True on completion. Retain as comparative
  evidence. VOLUME_BRAKE="adaptive" only affects hold extensions. Retain
  if simple and independently testable. _adaptive_idle_ns stores each
  observation even if non-increasing. Missing previous or nonpositive
  delta returns 100 ms. For positive d in ns compute floor(3d/2), subtract
  floor((80000000 − d)² / 100000000) below 80 ms then clamp to
  VOLUME_IDLE_MIN_NS and VOLUME_IDLE_MAX_NS (60–200 ms). Apply from service time.
  _volume_interval_ns, _volume_idle_ns, _volume_min_ns, _volume_max_ns
  and _volume_samples record valid intervals, chosen duration, extrema
  seeded at 100 ms and count across holds. Never feed cumulative stats
  back into control. Invalid switch strings lack strict validation.

### Buttons, maintenance and evidence (lines 459–756)

- **PRESERVE** device_adapters.execute_hold calls execute_hold. Require
  POST, recognized button path, endpoint and pressed/released. Convert
  to button_down/up, pending or detail string. _send_button rejects empty
  or slash-containing keys, builds native POST, uses hold policy and the
  same contextual error handling as volume. button_held_key reads intent.
- button_down records _button_endpoint, _button_key and _button_started
  **before** transmission. Resume the owner or wait if busy or releasing.
  Same key and endpoint is a False no-op treated as handled. Competing
  hold raises OSError. Unlike volume, failed down relies on caller
  cancellation to mark release pending or button_poll at BUTTON_MAX_HOLD_NS
  (30 s from initial start). button_up succeeds when empty, rejects mismatched
  supplied endpoint/key and marks pending even before busy checks.
  _reset_button clears all button fields.
- **PRESERVE** release (volume) and button_up use separate _release_pending,
  _next_release_attempt, _release_attempts and corresponding
  _button_release_pending, _button_next_release_attempt and
  _button_release_attempts.
  Volume release returns False if empty, busy or early. Each maintenance
  identity counts a new attempt only when taking a free slot. Pending
  exchanges return False. Success resets that record. On exception retain
  and propagate, schedule RELEASE_RETRY_DELAYS_NS of 500 ms then 2 s
  from failures. MAX_RELEASE_ATTEMPTS=3 total. Third failure resets and
  raises abandonment. Report unknown remote state. These bounded defensive
  ups are compensation, never ordinary command replay. Guards are per
  hold family. A free slot between retries is no universal safety lock.
- **ADAPT** main → device_adapters.poll → poll even without actions.
  Check due volume recovery/expiry, button_poll (pending retry or cap),
  then persistent_poll independently. Raise first exception after servicing
  all, otherwise report either release. A busy slot can delay both timers.
  IDLE_FAST_PATH=True skips only when neither hold nor idle socket exists.
  Active HTTP advances with its owner. **REMOVE CANDIDATE** Pico polling
  shortcut once Linux timers provide equivalent idle behavior.
- **ADAPT** main.py:372 registers transport_snapshot as roku_transport.
  No network or file access. Merge persistent counters, connection age, pending and timeout data with mode, brake,
  fixed duration, hold transport, held key/age, pending flags, button retry
  due, volume direction and adaptive stats. Correlate actions.status depth,
  oldest age and failure with system/diagnostic_catalog.py ACT_QUEUE_*,
  PHY_WARN_*, DEV_WARN_SESSION_RETIREMENT, SYS_WARN_ADAPTER_MAINTENANCE,
  physical PERF and http.* versus http.persist.*. Count extensions separately.
  Add bounded target aliases, release attempts, timer lateness and explicit
  abandonment to Linux evidence. Avoid payloads and private addresses.

## Why these choices survived

Historical reports below describe earlier builds. No claim that the pinned
tree passed every historical test. See reference docs/FIRMWARE_NETWORK.md
§§11–12 and qualification tables, DEVELOPMENT_HISTORY.md chapters 6, 14,
18J and idle regression, HARDWARE_DESIGN.md §8.3, DEVICE_ADAPTER_DESIGN.md
on skid, CONFIGURATION.md, DEVELOPMENT.md and ARCHITECTURE.md. Prefer
current switches and the later comparison over old adaptive descriptions.

| Evidence | Finding and consequence |
|---|---|
| Physical, chapter 6 and later two-device recovery, firmware/tests/test_roku_keepalive.py and test_http_transport_live_recovery.py, 6660d30 | Reuse worked at 0.1 and 0.5 s, variable at 3 s, failures around 4–5 s. Reported 136.7 ms fresh versus 36.2 ms reused. Keep one second provisional. No demonstrated universal server expiry. 37a1a36 broadened eligibility. |
| Physical, chapter 12, gesture history 8df4568 | Live navigation taps and holds and all six controls reported tested. Sunroom initial down, extension, reversal and idle release worked. Later down about 113–114 ms versus extension about 0.7 ms explains why initial idle starts after acknowledgement. No evidence 250 ms or the two safety caps are optimum. |
| Physical, chapter 18, 6739592, bb0f419, 700d046 | FR 47–51 reported 487/487 HTTP keypress successes yet FR 50 showed up commands draining after down input. Fixed FR 52 recorded 307 admitted physical dispatches, 154 successful persistent exchanges, zero transport failures, peak depth two and full drain. Fixed won on feel and simplicity. Owner rejected adaptive feel (003). Native remote repeated faster. Counts cannot establish displacement or a detent ratio. |
| Historical failures and source, 2c96af5, 4738e5b, 69364d2, c47811f | Stalls made unbounded cleanup hazardous. Paced abandonment and independent maintenance limit damage. Cooperative ownership replaced blocking progression. Idle bypass retained due work. Delays are safeguards without a demonstrated device retry specification. |
| Simulated, FIRMWARE_NETWORK §§11–12 and test tables | Typed physical suite reported 129 assertions including room changes, saturation and fallback. test_roku_hold_recovery.py reported 24/24 covering clocks, recovery, isolation and adaptive cases. firmware/tests/system/test_dumb_queue.py uses fake executors. These are scenario sources, not live fault evidence. |

Beware test drift. test_roku_keyup_retry.py replaces _send_button with a
three-argument fake while button_up now passes an owner. The recovery lab
patches synchronous send and maintenance functions, whereas current release
uses _request. Recheck assumptions before relying on old pass counts.
test_roku_volume.py, test_roku_inertia.py and keepalive probes can operate
equipment. Their presence alone establishes no result. No evidence here
that lost up, abandonment or accidental simultaneous holds are safe on
either current model.

## Ordinary HTTP compatibility

Compare reference net/http_transport.py (abe3f43, 3461402) with
[025](../assignments/025_ORDINARY_HTTP.md), [026 and 027 closeout,
55de6c3](026_PI_HTTP.md), [Session](../../clonker/net/http.py) and the
[API](../../docs/NETWORKING_API.md#ordinary-asynchronous-http).

- **ADAPT** reference HTTPTransaction advances connector, partial writes
  and reads cooperatively. Empty HTTP/1.1 requests carry Host, explicit
  connection policy and length zero. Generic closes after a bounded
  128-byte status line. Persistent requires consistent Content-Length,
  rejects transfer encoding and co-read surplus, drains within 4096-byte
  header and body limits, honors close and HTTP/1.0 explicit keep-alive.
  Detached idle socket reuse requires same endpoint, Wi-Fi and age 0–1000 ms.
  Failures retire. **REMOVE CANDIDATE** manual framing, radio checks,
  256-byte buffer and zero/2 ms cooperative/synchronous retry loops.
- Linux already supports empty POST and GET, one-shot and sequential
  persistent sessions, no retries, stale checks and timed idle retirement.
  Require 2xx in adapter even with discard=True. Both modes drain framed
  responses including chunked, bodyless and EOF (retire on EOF). HTTP/1.1
  only. Verify real replies against 8 KiB normalized final head and 64 KiB
  body limits. Check generic paths against already escaped ASCII bytes
  versus old UTF-8 encoding. Avoid double escaping. Verify numeric IPv4
  and explicit port before dispatch. No demonstrated need for new API.
- 500 ms legacy inactivity and 1.5 s total bounded silent and slow-progress
  peers. Linux connect/read/write each default 500 ms with 2 s total,
  separate 500 ms cleanup budget and provisional 1 s idle. A single slow
  operation can consume a volume cap. No overlapping Session requests or
  built-in release priority. Schedule monotonic due work independently,
  measure waiting before admission, reserve cleanup progress and avoid a
  backlog ahead of up. Never insert an up into an active exchange.
- Persistence is per Session. Generic one-shot traffic on the same target
  needs explicit coordination. Consider retiring a healthy persistent
  generation for a policy transition versus measured need for per-request
  selection. Avoid creating competing owners. Selection alone leaves
  healthy old endpoints to expire. Shared physical endpoints across rooms
  must share conflict handling without sharing room toggle history.
- Capture last, generation, possible_send, phase, trace, status, elapsed,
  last_failure and last_retirement before further work. Events 9101/9102
  distinguish failure and cancellation. Preserve primary and late cleanup
  errors. Cancel, await writer retirement and observe aclose. Retain owner
  while recovery_required, including interrupted cleanup. Failed close
  requires escalation. No replacement writer through a fence. Preserve
  original release debt, report missed deadlines, bound escalation.
  A socket close cannot release a key. No automatic replay of uncertain
  taps, downs, toggles or Custom steps.
- [019](019_HTTP_CONNECTION_OWNERSHIP.md) and Pi surplus fixture (403
  persistent follow-up versus 200 one-shot) show an extra final can be
  misassociated. A successful response cannot prove effect. Prefer
  ordinary sequential operation. Experimental dedicated pipelining might
  save round trips for a fixed independent read pair such as device-info
  and active-app if both results are wanted regardless of the first.
  This would defeat 028 stop-on-first-error. No compelling POST batch
  identified. Tap/promotion depends on time, reversal depends on up,
  Custom steps depend on acceptance. Ordered finals do not prevent later
  side effects after earlier failure. Keep any future experiment separate,
  count/byte bounded, one deadline, batch cancellation, completed prefix,
  uncertain versus unsent suffix, retirement and no replay.

## Proposed qualification sequence, separate authorization required

1. Complete [028](028_ROKU_HTTP.md) using its [runbook](028_ROKU_RUNBOOK.md).
   The merged [probe](../probes/roku_028.py) and [simulation](../probes/qualify_028.py)
   cover device-info, active-app and apps GETs, XML/status checks, device-info
   one-shot, burst and spaced comparisons, 250/500/750/1500/2000 ms pairs
   and 2/5/10/30 s with investigative 35 s retention. No additional query
   needed. Optional existing spaced runs at 100 ms can estimate warm jitter
   if 250 ms appears marginal. Only investigate near 1 s with paired
   measured gaps if expiry is ambiguous. GET cannot establish POST framing,
   native repeat, release or perceived skid.
2. Owner present throughout POST work. Confirm Den Ultra 4850 and Sunroom
   Ultra 4670X separately, firmware, ECP permissions, room, safe focus,
   audio route and independent physical stop/recovery control. Exclude
   purchases, destructive selections and uncontrolled audio. Start low,
   cap volume independently, verify manual recovery and a bounded cleanup
   path before down. Skip holds if these conditions cannot be met.
   Den normally uses Denon for volume. Do not assume Roku controls its sink.
3. Issue single empty POST /keypress/Home from a harmless screen, then
   isolated /keypress/Right and /keypress/Left on a known grid. Compare
   fresh and warm, then repeat a deliberate tap after client expiry.
   Owner confirms Home and one move per unobstructed tap. Separately
   exercise Back, Select and Play only with known reversible fixture.
   Record response framing, length, close tokens and actual generation.
4. For an arrow compare short keypress alone with keypress at press,
   /keydown/Right at about 250 ms if still demanded, then /keyup/Right
   after a short prebounded interval (initially 300 ms after down success).
   Observe extra move, onset, repeats if any and stop. Increase only on
   review. Compare release over a fresh connection after idle expiry only
   after short trials succeed. Repeat Rev/Fwd in disposable playback,
   recording app-specific seek behavior separately from menu movement.
5. With confirmed volume control, start /keydown/VolumeDown then
   /keyup/VolumeDown 100 ms after acknowledgement. Observe change and
   residual steps. Compare one short train of local extensions at 50 ms
   and 100 ms after acknowledgement with up 100 ms after the last.
   Only with owner clearance test opposite direction and Down down →
   Down up → Up down → Up up, awaiting each exchange and bounding the
   final hold. Expect old motion to cease before opposite repeat. Verify
   mute behavior separately at safe level with /keypress/VolumeMute,
   observing any implicit unmute. Exclude Power from routine qualification.
6. For every down record target first. On error, cancellation or interruption
   stop new trials, retain original target and attempt bounded matching up
   when safe even after uncertain down. Respect retirement fences. If
   movement persists use independent intervention immediately. Confirm stop
   visually, restore safe settings manually, close owners and record any
   unresolved effect before further tests. Never induce live network loss.
7. Record per model and sequence input, due, admission, send start,
   response completion, reuse/retirement, up lateness, observed first/last
   change, overshoot and reversal delay. Separate owner estimates from
   measured clocks. Compare median, maximum and sample count across
   approved repeats. Defer physical detent feel, saturation, selector/save
   races and mixed load until integrated. Exercise caps, lost replies and
   cleanup failure on a recording peer first.

## Migration acceptance checklist

- [ ] Replay both starter configurations and editor/Test Remote inputs.
  Verify every map row, remaps, GET, wrong type, near misses, blank
  actions, both toggle branches, WoL and literal Custom steps by wire trace.
- [ ] Verify one press-first tap per six-button short gesture, no duplicate
  on release, release before promotion at the boundary, sustained tap/down/up,
  failed initial admission, retry of promotion and release admission under
  saturation, no overtaking re-press and original release across room switch.
- [ ] Check duplicate down, competing key, mismatched up, empty up,
  simultaneous button and volume maintenance, 30 s button cap from start
  and empty-queue operation. Verify one failure cannot suppress other cleanup.
- [ ] Inject slow acknowledgement over 100 ms. Check first idle deadline
  from success, same-direction local extensions from service, expiry at
  equality, 2 s cap despite demand, restart, rapid up/down/up and endpoint
  change with old up complete before replacement. Count HTTP separately.
- [ ] If retained, adaptive intervals 20/60/80/150 ms yield 60/86/120/200 ms.
  Check duplicate/backward times, new gesture reset, delayed queue and
  cumulative samples. Fixed behavior must be unchanged with estimator absent.
- [ ] Inject failure before and after possible send, missing down reply,
  failed up and cancellation during every phase. Verify captured target,
  no command replay, no extra attempt per poll, retry after 500 ms then
  2 s, third failure visible as abandonment, no claim of physical release.
- [ ] Verify hold cleanup survives clear, changed save, shutdown and slot
  reuse. Check fenced writers, late cleanup, explicit escalation, independent
  endpoint progress and shared endpoint conflict ordering.
- [ ] Verify one-shot versus reuse around one second, peer close/stale,
  malformed, slow and non-2xx replies, no leaked tasks/descriptors, bounded
  diagnostics including queue age, timer delays and original failure.
- [ ] Verify Custom tail fairness and acceptance-relative waits, toggle
  isolation and no advancement on uncertain results. Compare real control
  stop and reversal with historical owner preference on supported routes.

## OWNER REVIEW before committing design

- Decide conflict scope for overlapping holds, release priority versus
  other traffic, and whether a new hold may start after abandonment.
  Determine cleanup responsibility across changed saves and escalation
  when a fenced endpoint cannot send up.
- Set admission capacity and failure scope from mixed traces. Decide how
  to handle obsolete queued detents under overload before changing order
  or dropping demand. Review mixed one-shot/persistent ownership if costly.
- Confirm treatment of generic raw held keys and incompatible path encodings
  while preserving configurable commands. Resolve implicit unmute history
  only after observing the actual sink and native toggle.
- Approve model-specific POST fixtures, audio limits and acceptable visible
  skid. Keep fixed 100 ms default and provisional one-second retention.
  Keep adaptive dormant only if isolated and simple.
