# 035 — Action Dispatcher behavioral transfer

Baseline [Clonker 10000 c908b67](https://github.com/djacobson/clonker-10000/tree/c908b67/firmware).
Paths below are relative to firmware unless prefixed with /. DQ numbers refer
to tests/system/test_dumb_queue.py and tests/TRANSPORT_FAILURE_LAB.md §27.2.
Compare [002](002_APPLICATION_ARCHITECTURE.md), [020](020_APPLICATION_EXECUTION_ARCHITECTURE.md)
and the [Linux decisions](../decisions/APPLICATION_ARCHITECTURE.md#5107--dumb-queue).
Historical observations below are archive evidence. Coverage numbers are
Linux qualification responsibilities.

## Admission and command effects

- **Retain behavior with redesigned implementation.** clonker/actions.py
  dispatch and _poll_task validated IDs, delay and capacity, then queued even
  configured=false. A Fundamental ID wins over a same-named recipe. Blank
  or destination-less Fundamentals complete quietly without substitution.
  Wake-on-LAN carries its own destination even for endpoint-less power or
  recipe steps (devices/device_adapters.resolve, system/test_typed_adapters).
  Linux 033 prepares flags. 035 checks no-ops before capacity for Fidget
  Mode and captures immutable references instead of looking up current data
  again. A partially populated toggle can only be decided in order if an
  earlier effect is outstanding. Never skip to its other direction.
- **Retain.** /docs/CONFIGURATION.md §§5.3–4, actions._toggle_next,
  clear, fail_async and net/web.py changed-save path agree. Start ON for
  each room and each of power and mute. Advance only accepted Fundamental
  branches, even if both send the same native key. A raw recipe command
  matching an explicit ON/OFF path was never a Fundamental toggle. Neither
  no-op nor immediate failure advances. Neither late LG rejection nor
  manual clear rolls back. Reboot and changed activation reset, unchanged
  save and selector movement preserve (system/test_config_activation).
  035 orders rapid requests at execution and isolates targets. Keep
  activation tests for integration. Prediction is never proof.
  /docs/DEVELOPMENT_HISTORY.md:1688–1706,1738–1749 records Test Remote
  room isolation, changed-save reset and actual Denon alternation. After
  OSError(119,) the next request selected MUON again. Two blank ON presses
  both remained no-ops.
- **Superseded by an approved Linux decision.** Only the toggle branch
  wrote history, overlooking implicit unmute. [030](030_ROKU_POST.md) and
  [031](031_DENON.md) record Sunroom CEC and direct receiver observations,
  including direct MUOFF. The report supplied evidence for DE-001.
  No report is needed at runtime. Policy identifies volume commands,
  including recipe steps, before execution. Acceptance alone makes the
  next mute ON. Keep native VolumeMute distinct from explicit MUON.
  A local demand extension alone sends no volume command.
- **Retain behavior with redesigned implementation.** device_config._custom_actions,
  actions._poll_task and test_lg_custom_action.py distinguish ordered work
  from equipment readiness. One item, 1–16 nonblank steps, 0–60000 ms from
  acceptance, same identity at tail even at zero, no final delay (033 rejects
  nonzero). Picture Cycle in /recipes/david-lg-webos-starter.json includes
  750/250/250/500/750/250 ms gaps in its first sequence. Preserve configured
  timings. Their exact minima are unestablished. Historically a missing
  destination failed at that step, potentially after side effects. The
  approved configured-only admission rule rejects the whole incomplete
  recipe up front. Failure or uncertainty ends that recipe. 035 covers
  interleaving, timing, abandonment and missing destinations.

## Scheduling and recovery

- **Retain behavior with redesigned implementation.** Commits 8015940
  and 69364d2, actions.poll and devices/device_adapters.ready/owned_by_other
  show why checking only adapter names fails. Due Roku taps and holds or
  Denon HTTP and TCP must not overtake conflicting pending work. LG setup
  persisted across turns. Future work set no barrier. 034 covers DQ1–7
  storage, 035 covers busy and active barriers, independent progress and
  deadlines. Router must supply conflict groups and availability signals.
  Manufacturer-wide fences and one completion per poll are superseded.
- **Retire as an obsolete platform workaround.** 4a75228 and lab §27.2
  compare dynamic and fixed storage. DQ12–16 repetition, occupancy,
  reference disposal and safe retirement transfer to 034/035. Heap samples,
  16 permanent dictionaries, masks and field reuse do not. Lab §§24 and
  following and /docs/DEVELOPMENT_HISTORY.md report varying LG Picture
  Cycle outcomes under isolation and production loads. No attribution of
  WSS failure to queue allocation is justified. In particular GH23A
  recurred with the preallocated queue after F11.1-PQ passed.
- **Superseded by an approved Linux decision.** DQ9/10/15, actions.clear,
  fail_async and device_adapters.cancel_active attempted Roku, LG and Denon
  cleanup independently before freeing identities, preserving first cleanup
  error. Even one failure discarded unrelated work. 035 retains explicit
  global cancellation for established outages, defaults to operation/recipe
  isolation and tests group cancellation, recovery and cleanup capacity.
  No replay after uncertain sends. Keep primary evidence before teardown,
  separate secondary errors and record first attempt once per step
  (system/test_failure_diagnostics, test_flight_recorder and
  test_failure_diagnostics_integration). Radio/socket snapshots, actual
  defensive release and unresolved retirement reporting need integration.

## Controls, display and equipment

- **Defer to the appropriate future subsystem.** controls/physical.py
  dispatch_hold_button, poll_pending_holds, buttons.py and DQ8/11 require
  press-first arrows and both skips, one tap even for long presses, no
  repeat tap at release, native promotion at 250 ms, generic press only.
  Process release before promotion even on a late scan. Reject full initial
  press, retry promotion while held, retain failed release admission and
  gate same-button re-press. Synthetic tests must change rooms mid-hold and
  verify original adapter, command and device through release. 035 checks
  capture and cleanup only. Release-first switch is dormant. Commit
  bf01909 documents physical tests on all six and the accepted extra
  movement when keydown starts before automatic repetition. Keep the
  30 ms press and 10 ms release debounce for synthetic comparison.
- **Retain** local wrapping, first selection on room change and empty-list
  behavior (physical.py _run_selected_custom, selectors.py, lab G1A–C).
  No room means UNASSIGNED and no physical dispatch. 035 exposes local
  selection and admission results under saturation. **Defer** debounce,
  wake filtering and rendering to controls/display. Volume shows before
  dispatch, identical repeats touch activity. Navigation, POW! and recipe
  name/inversion follow successful admission. Scroll clears inversion,
  empty scroll shows No customs. Mute text follows acceptance (ac12e77),
  so a late result can replace newer text. display/oled.py show_text and
  poll replace pending content, suppress unchanged redraws and sleep after
  15 s inactivity. Repeat system/test_oled_rendering and measure rapid
  scroll latency under stalls, including DE-002. net/web.py Test Remote
  dispatches single IDs without physical gesture or selection feedback.
- **Defer to the appropriate future subsystem.** devices/roku.py records
  down before transmission because delivery can be uncertain. Same-direction
  volume extends locally, release precedes reversal. Keep fixed 100 ms
  demand brake. Start initial idle timing after successful down, release
  on endpoint change too and block fresh down until release resolves.
  /docs/DEVELOPMENT_HISTORY.md:2416–2481 reports fast twists extending
  locally and indirect maximum-hold restart evidence. Keep 2 s volume and 30 s button caps and independent empty-queue
  servicing. Keyup retries at 500 ms then 2 s and eventual abandonment differ
  from admission retry. Repeat test_roku_hold_recovery, test_roku_keyup_retry
  and test_roku_inertia. Adaptive braking disappointed on equipment, keep
  experimental only. See [029](029_ROKU_TRANSFER.md) for open conflict,
  release reservation and raw key policy. Roku Custom HTTP stays single.
- **Defer to routing and adapters.** devices/denon._adaptive_pacing_ns,
  test_denon_adaptive_pacing and test_typed_adapters support original input
  times for discrete detents and persistent TCP for recognized recipe GETs.
  /docs/DEVELOPMENT_HISTORY.md:2345 records excessive repeated HTTP
  cost for rotary control, motivating dedicated TCP. Linux defaults
  unpaced per 031. Test reversal physically. Keep generic
  fallback for unmatched commands, never retry uncertain writes. LG SSAP
  transmission can precede rejection, pointer setup has separate ownership
  (devices/lg_webos.py, test_lg_dispatcher_lifecycle, test_lg_failure_recovery).
  Repeat real lifecycle, timeout and mixed-load tests before claiming parity.

**Gate.** No reversal or new equipment policy required for simulated
dispatch. Remaining release, activation and transport decisions belong to
integration. No physical, display or network qualification inferred.

## Initial offline qualification

```sh
python -B -m unittest -v engineering.probes.qualify_035
PYTHONPATH=.:engineering/probes python -B -W error::ResourceWarning -m unittest -v qualify_010 qualify_011 qualify_014 qualify_015 qualify_022 qualify_023 qualify_025 qualify_028 qualify_030 qualify_031 qualify_033 qualify_034 qualify_035
PYTHONPATH=.:engineering/probes python -B -W error::ResourceWarning -m unittest -v qualify_023.Event.test_cancel_wait qualify_023.Poll.test_cancel_wait
```

- Focused **24/24 passed**. During development an idle assertion counted a legitimate completion wake (17/18). Holding that independent operation open isolated the idle interval. The revised 18/18 and intermediate 22/22 passed.
- Combined **165/166 passed twice** (91.504 s and 91.312 s). Both failures were qualify_023.Event.test_cancel_wait line 101. The peer recorded MV? without MVDOWN. POLL and all dispatcher cases passed both times. Earlier 160/160 passed with loopback enabled after sandbox restrictions caused 113 socket errors on the initial 160-test attempt.
- Isolated cancellation pair **2/2 passed**. Two additional 20-trial observations reproduced 3 and 5 failures respectively across both modes. In the second series all five missing MVDOWN entries were present after peer join. See the [diagnostic and exact reproduction](023_PI_QUALIFICATION_DENON_ASYNCIO.md#assignment-035-cloud-follow-up). No qualified transport or prior assertion changed.
- No warnings or ResourceWarnings observed. Cloud Python 3.12.14, simulation and loopback only.

## PR review qualification

The focused and combined commands above were repeated after review.
The [Denon repetition command](023_PI_QUALIFICATION_DENON_ASYNCIO.md#peer-synchronization)
uses the synchronized fixture. Added checks cover shared v5 branch targets,
native Roku volume and mute, non-volume recipes and a cleanup failure
that leaves one owner unavailable until explicit recovery and wake.

- Dispatcher 27/27 passed in 0.197 s.
- Denon cancellation 50/50 passed in 6.277 s (25 EVENT and 25 POLL).
- Combined 169/169 passed in 90.505 s. One asyncio slow-task diagnostic in `qualify_022.Qualification.test_unwind` (101 ms). No ResourceWarnings, other warnings or intermittent failures observed in these runs.
