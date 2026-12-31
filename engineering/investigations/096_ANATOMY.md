# 096 — Anatomy of a Monster

Chapter 15 · It’s Alive! · Review only

Verified fetched main at `39acec535d63a0d5d61e570b458587c025672685` (PR #99, 095).
**Recommendation** — Give the application one physical input owner and one optional
Display across graph replacements. Keep admission synchronous on the asyncio loop.
The critical work is proving when a sampled room is safe and when a failing
line can be excluded from grouped verification. Connecting callbacks alone
would leave both unsafe startup routing and a terminal acquisition failure.

## Evidence boundary

[080](080_MAPPING.md) traced Clonker 10000 at c908b67, including
`controls/physical.py` press-first ownership, local wrapping and CONFIG sequence.
[084](084_OLED.md) reviewed the donor display and qualified Linux software and
installed SH1106 separately. Preserve the Linux boundaries in [application
decisions](../decisions/APPLICATION_ARCHITECTURE.md), especially D42, D44–45.
No unresolved donor behavior requires a new port or experiment.

093 (`8de7e0f`, [decision](092_LIGHTER_TOUCH.md#decision-for-093)) adopted
grouped sampling. [094](094_GRIP.md#owner-closeout) records 93 portable passes
on Pi, 13 buttons, Up hold observation, Volume, selectors, inhibition and exit.
Two Custom Action pass-limit losses recovered on retry one. Earlier inhibition
and exhaustion remain unexplained. A busy last pass identifies neither a culprit
nor kernel overflow. Retain the installed encoder and accept occasional selection
errors. 095 closed standalone qualification and left [persistent containment](../../docs/ARCHITECTURE.md#production-resilience)
open. No integrated hardware result is claimed here.

## Input and graph lifetime

Source paths below are relative to `clonker/`. Left column records current behavior.
Right column proposes the integration.

| Verified boundary | Proposed connection |
|---|---|
| `main._serve` initializes Requests from CLI mode and installs USR1/USR2. `run` publishes a graph then awaits `_modes`. | Explicit physical launch option, lazy hardware imports, simulation unchanged. Start physical mode in RUN with physical commands closed. Ignore mode signals explicitly (default signal actions can terminate), reject conflicting CLI mode and deny nonphysical mode changes at Requests. Retain shutdown signals. Start supervised acquisition after first publication alongside the existing mode loop. |
| `controls/gpio.Reader.seed` calls initial with raw levels, mutes held buttons, seeds both AB states and schedules room verification. `Selectors.select` suppresses unchanged rooms. `observe("enabled", …)` excludes CONFIG and missing rooms. | Add a small verified selector callback at room settlement, including unchanged startup/recovery positions and invalid contacts. Never dispatch from initial, parse monitor text or wait for a change event alone. Apply selection synchronously before enabling input, including when returning to the same position. |
| `Reader.eligible/sample` veto travel, CONFIG and missing IDs. `Selectors` retains last unique position. `Dispatcher.select` starts from a configured default and resets scroll on actual change. | Require settled unique `room-N` in current rooms and successful `Requests.control(Controls.select, key)`. Keep last selection internally during open/overlap, inhibit immediately. Show UNASSIGNED for stable missing IDs and keep that gate closed. A configured Fidget Mode room is eligible. Show local no-ops without queue, traffic or fault. Preserve explicit-room CONFIG Test Remote independently. |
| `Selectors.edge/commit` requires 50 ms stable active-low CONFIG. `Reader.sample` cancels live edges on selector activity and guards RUN return. `Requests.request_mode(RUN)` invalidates a visit immediately. | Let only verified CONFIG enter through request_mode. On deassertion, CONFIG uncertainty or global loss invalidate immediately, including during listener startup. Keep physical commands blocked through guards, visit teardown and save settlement. On reopening rebaseline held inputs even if Reader became eligible earlier. Listener startup failure cannot authorize physical RUN against low. Preserve `_enter/_leave`, generation checks, LAN restrictions and editor access. Room movement alone in verified CONFIG must still work. |
| `buttons.Buttons` debounces 30 ms, 10 ms for navigation release. `Reader.output` pairs live pins. | Static BCM mapping from pins to `config_json.ACTION_IDS`. Arrows → nav-*, skips → skip-back/forward via press/release. OK → select action via activate, also activate back, home, play-pause, power-toggle and mute-toggle (Volume push). No repeated activation on release. |
| `Dispatcher.scroll` wraps locally. `Controls.run_selected` handles absent/incomplete selections. `submit` checks Fundamentals first. | Signed Custom detents → Controls.scroll only. Push → run_selected once. Guard imported ID collisions before Run using current selection and room.actions (DE-005), show unavailable and send nothing. Keep codec/editor unchanged. |
| `Controls.volume` accepts exactly ±1 and calls activate then submit. | On each admitted physical detent call `Requests.control(Controls.volume, step)` inline. Respect full, closed and excluded responses. Drop rejected input once, never replay or treat rejection as sensor failure. |

### Cleanup is independent of admission

Use a small pin-to-(Controls instance, action ID) record for navigation.
Record before press because `Controls.press` latches even before a full-queue
exception. Consume once on release **or cancel**. Call that owner's
`Controls.release` even if admission is closed. On loss drain affected records
directly since Reader.invalidate clears live before emitting loss. Never look
up a replacement owner on release. Reader must suppress the eventual physical
up and require fresh stable travel after cancellation.

Leave observe_hold unset. Only Controls.retired → _eligible → _promote can
promote after successful tap and the 250 ms threshold, giving release priority
and deferring on capacity. Controls._stop cancels the timer, releases the
captured down through its target or selectively cancels outstanding down work.
A selector veto ends demand immediately even if no stable room change follows.
Preserve admitted taps, recipes and original cleanup. Dispatcher.cancel()
without a predicate cancels unrelated work and cancel_gestures keeps edge
latches. Neither is a substitute for a lost edge.

**Changed save.** `Requests._save` builds before closing accepting, persists,
retires and publishes. `_build` merely copies an old room if present. Reader
holds its own room_ids. At gate closure end physical demand, suppress new
input and keep following switches and releases. At publication replace
membership from candidate.config.rooms and reconcile the latest verified
position on the new graph before physical admission. Use a separate physical
gate so management can remain available. Discard buffered pre-boundary activity,
pending presses and partial travel via a fresh verified input baseline with
held-button muting and selector guards. Preserve a continuously verified CONFIG
visit through graph change (avoid manufacturing RUN/CONFIG transitions or
handshake steps). If evidence is lost, invalidate normally. Apply the same
rearm on reopening the old graph after failed write. Leave unchanged saves
alone and preserve fatal uncertain persistence handling.

**Stop.** Close gates and invalidate first, end demand, cancel and await the
source including sleeps, timers, remove_reader and request context exit before
graph disposal. Keep existing site cleanup, save settlement, dispatcher then
router retirement and reports deadline. Detach output after terminal feedback,
stop and join the worker off-loop. Check deadlines and report unresolved cleanup.
Display.__aexit__ joins without a timeout and a blocked OS transfer cannot be
killed by cancelling the await. Verify driver bounds before promising bounded exit.

## Persistent acquisition faults

**Verified.** `controls/gpio.acquire` owns all 21 active-low inputs in one
v2 request. Reader.turn drains up to four passes of up to 64 events each,
checks per-line sequence modulo 2³² and monotonic fence/time, predicts levels,
then checks grouped get_values and queue readiness. Global numbering is
irregular. A mismatch gets a second look. Even discarded snapshots can veto
selector activity. Preserve the narrow verified single redundant room report
exception. Reader.sample advances Decoder deadlines and samples paired AB
levels, not one detent per notification. Encoder.sample clears diagonal travel
and needs four signed transitions. Stable buttons get a 50 ms watch.

Reader.emit is synchronous. A gap, bad timestamp or persistent disagreement currently invalidates everything.
A quiet snapshot can seed again in the same turn. Exhaustion returns only the
last reason. listen unregisters the fd during three 30 ms retries then raises
on the fourth exhaustion. Successful turns reset that count, so recurring
immediate reseeds can also monopolize service without ever reaching that limit.

### Proposed minimum change inside Reader and its owner

1. Keep one request and the healthy algorithm. On anomaly retain offending
   offsets, mismatch set, drain/race reason and selector evidence across passes.
   A gap identifies a discontinuity on that line, **not** the extent of loss
   in a shared FIFO. Touched pins, last edge, fast rotation and diagonal AB
   alone prove no fault. A silent stuck level may be indistinguishable from
   a genuine hold or switch setting. Do not invent a hold timeout.
2. Allow local isolation only for reproducibly confined evidence (for example
   repeated settled disagreement on one input with intact other histories,
   drained request, matching unaffected snapshot and verified selectors).
   Withhold suspect samples from first doubt. Cancel that button's owner,
   remove pending button/hold deadlines, live and watch participation, mute
   until verified release. For either phase quarantine the whole pair, clear
   travel and leave its push independent. During Custom uncertainty inhibit
   Run until deliberate selection is confirmed to avoid executing a stale
   choice. Continue verifying all healthy lines and deadlines, especially
   Volume. Never infer missing motion.
3. For possible shared loss, unknown offsets, invalid timing of uncertain scope,
   unreadable request, unresolved races/backlog or ambiguous mismatch, close
   physical admission, release all physical demand and invalidate untrusted
   CONFIG immediately, even on exceptions before seed. Re-establish the
   entire baseline. A room fault blocks all physical targeting and resets
   handshake progress, but need not revoke independently proven CONFIG.
   Uncertain CONFIG blocks both management and physical commands. Require
   fresh stable switch evidence. No last-good routing during doubt.
4. A software mask handles a quiet faulty line but cannot stop fd starvation.
   **Hypothesis to verify on Pi** — for a recurrent identifiable flood, disable
   edge detection only on the suspect nonselector group with v2
   `reconfigure_lines` using complete settings preserving other lines, bias and
   polarity. Treat an exhausted stream as globally unsafe first. Reconfigure
   only as a containment trial, drain stale events and require fresh global
   verification before trusting survivors. Verify sequence continuity/reset
   behavior and absence of blind selector windows. If unsupported or uncertain,
   reopen with the group omitted and probe it separately at low rate. Never
   silence selectors to restore throughput. Avoid permanent split requests
   unless this fails qualification. Separate fds bound floods but lose shared
   ordering and require selector checks around every independent admission.
5. Preserve short retries. In production catch acquisition/open/read/exhaustion
   at the source boundary, release broken requests and retry indefinitely with
   capped delay (suggest 0.25, 0.5, 1, 2, then 5 s). Unregister before waiting.
   Count repeated losses and noisy successful turns over a bounded window,
   reset only after sustained health. Bound work and yield between turns.
   Retry quarantined groups on timers while healthy input stays live, back
   off failed probes, avoid cycling the entire request for every probe.
   Require repeated consistent quiet samples, fresh sequence baseline and
   verified neutral button or current AB with zero travel before rejoining.
   Discard guard samples. If reconfiguration affects shared trust repeat the
   global guard. Never synthesize a press, release command or detent from
   reseeding. Preserve cancellation propagation and standalone failure evidence.
6. Consume task failures explicitly. `_serve.fatal` shuts down on unhandled
   loop errors. Keep acquisition failures local, distinguish callback bugs
   from GPIO faults and preserve existing application integrity failures.
   Record bounded transition evidence (group, cause, last pass, count,
   inhibited scope, retry delay, recovery and duration) through existing
   diagnostics. Rate-limit repeats. No routine edge trace or per-event incident.

## OLED contract

Bind one non-strict `display.Display(oled.open_panel)` to application lifetime.
Retain render, worker, 100 ms start spacing, 100 kHz bus, 15 s idle blank
and wake on actual input. In `main._build` pass graph-bound observers to
Controls(feedback=…) and Dispatcher(feedback=…, terminal=…). Catch observer
and setup failures locally, disable failed output and report once. Controls._show
and Dispatcher step feedback forward escaped exceptions to the fatal loop
handler. Worker errors already latch Display.error and suppress further posts.

* **Local** — room(name) establishes fallback. show(selection.name, room.name)
  immediately, including empty/no-op equivalents. Use global mode messages.
  Replace stale room fallback on unassigned/unknown state (persistent global
  message until next valid room, no timed return to old room). Movement,
  deferred, blocked and full are not admissions. Show busy/rejected once.
* **Admission** — Controls._show(phase, room, subject, ticket) supplies the
  admitted ticket. Invert a short queued label only then. Avoid double posts
  for movement and admission. Test Remote submits directly in admin_web.py.
  Preserve browser admission feedback and physical focus. Its tickets still
  reach Dispatcher observers.
* **Execution** — feedback(op, result) occurs before cleanup. Only
  Outcome.ACCEPTED warrants normal accepted feedback, with op.direction for
  toggles and progress for recipes. No verified equipment claim. Don't treat
  a missing step callback as success.
* **Retirement** — Dispatcher._report emits Terminal even for pending removal.
  Show Done only for completed, accepted == ticket.total and clean retirement.
  For incomplete recipes use alert with original heading, e.g. “2/5 accepted”
  and “3? · 2 skipped” for interrupted index 2 with UNCERTAIN. Distinguish
  failed, cancelled/closed and never started via reason, outcome, interrupted
  (zero-based or None) and unattempted. Flag cleanup_failed even at full
  acceptance or alongside uncertainty. Keep simple failures brief. Never
  count an interrupted step as skipped.
* **Overlap** — resolve ticket.room_id and action_id against the observer's
  captured graph, respecting Fundamental precedence and one-step Custom
  Actions. Keep one foreground ticket identity (graph, invocation), replace
  on new ordinary intent and clear on room/mode/revision change. Suppress
  stale ordinary results, including delayed promotion stealing newer focus
  (only grant focus to synchronous admission inside the input call. The
  Controls callback has no promotion flag, while Operation.promotion arrives
  later). Allow late
  incomplete recipe and cleanup alerts with original labels even across
  publication. Use State's single latest protected notice above latest
  ordinary message, four seconds from presentation. New important alerts
  replace old ones. Diagnostics retain detail. Rapid stages may coalesce.
* **D42** — stable physical CONFIG changes 2→3→2→3→2→3 within ten seconds,
  independent of assignment, already emit handshake. After final room feedback
  call Display.handshake() for **DAVID SENT ME** as ordinary feedback.
  No capture, access change or reboot. D44 POST capture and GET downloads
  stay independent.

## Cost and proposed acceptance sequence

Additional Volume work should be a gate and method routing, constant-size
focus comparison and latest-frame post/condition notification. Reuse prepared
rooms, existing Controls checks, Dispatcher._admit timestamps, volume observer,
Dumb Queue and adapter policy (including DE-001). No extra per-detent task,
validation pass, progress scan, network wait or I²C on-loop. Keep full
diagnostic defaults. [079](079_WEIGHING.md) measured simulated admission
p99 delta +0.292 ms, CPU +9.68 core points and recipe +3.854 ms. These do
not measure GPIO. Reuse its admission, router, write, loop and CPU comparisons.
Add qualification-only sampled monotonic correlation from final contributing
edge through verified detent/press to existing invocation, plus post to actual
worker presentation for scrolling (count superseded frames separately).
Compare tails and losses in RUN idle, loaded and degraded, CONFIG separately.
No pacing, braking or recorder optimization.

1. **Physical binding and lifecycle, automated first.** After owner review,
   replay through real Requests and fake destinations. Extend
   `engineering/probes/qualify_039.py`, 046/047 scenarios for same-turn
   release, saturation, original target, changed/unchanged/failed saves,
   held inputs, startup without room event, CONFIG races, Fidget versus
   missing room, ambiguous Run and shutdown. Require zero wrong-target,
   held replay or scroll submissions and no leaked owners.
2. **Containment, depends on 1.** Extend test_grouped.py pipe cases in one
   deterministic matrix covering gaps, mismatches, floods, selector transients,
   read/open failure, repeated reseeds, exhaustion, recovery and stop during
   retry. Assert bounded wakeups, continued correct Volume during local faults,
   zero unsafe admissions during wider loss, one cleanup per owner and fresh
   input only after recovery.
3. **Feedback, depends on 1.** Reuse test_display.py slow/failing panel and
   terminal scenarios. Verify overlap, room/revision changes, one-step recipes,
   rejection, cancellation before execution, uncertainty plus cleanup failure,
   handshake without capture and unaffected execution with dead display.
4. **Consolidated qualification after 1–3.** Separate authorization for Pi
   deployment. Direct USB wall power, battery board disconnected. **Pi only**
   with fake destinations and no household traffic, verify physical selectors,
   holds, save while held, local scrolling under slow peers, injected faults
   alongside Volume, automatic recovery, actual OLED wording/admission/Done/
   incomplete, handshake, CONFIG diagnostic downloads, RUN isolation and
   clean exit/reopen. Check containment hypothesis and timing here first.
   **Live only with separate explicit owner approval** for named systems,
   commands and limits. Reuse [040](040_INTEGRATED.md), [071](071_APPLICATION.md)
   and [072](072_DANCE.md) evidence. Exercise physical releases across rooms,
   safe saturation, Volume reversals, concurrent commands and rotary-selected
   LG Picture Cycles on both systems. Compare transport/cleanup evidence with
   owner-observed TV behavior and confirm shutdown. No repeat standalone
   campaign. Before any interactive command publish its exact confirmation
   tokens in prompt order and each response deadline, abort on timeout or
   mismatch. No interactive run authorized here.

**Owner review requested** — confirm physical launch selection, the proposed
Custom Run interlock and alert replacement/wording. Decide what deliberate
selection suffices after recovery (suggest a fresh scroll with visible choice,
including wrap for a single recipe). Verify reconfiguration feasibility and
timing on Pi before committing to split ownership. Keep service installation,
battery work, rotary exploration, DE-003/004 tuning, DE-006 and DE-007 outside
this sequence.
