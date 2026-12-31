# Chapter 15 — Physical controls and OLED integration

## Chapter 14 closeout — The Monster Grows Fingers

* [085 transplant and USB boot](investigations/085_SURGERY.md#owner-results)
  succeeded. Retain direct USB power with the battery board disconnected.
* [094-A passed on the Pi](investigations/094_GRIP.md#owner-closeout) at
  `599c0a7`. 093-B demonstrated buttons, Up hold, Volume, selectors,
  admission and shutdown. **Custom Action rotation remains an accepted
  exception.** Retain the encoder provisionally. Two losses recovered
  on the first retry. Earlier unexpected inhibition and exhaustion remain
  unexplained. No further exploratory rotary qualification.
* [084-A software](investigations/084_OLED.md#084-a-owner-closeout) and
  [084-B physical OLED](investigations/084_OLED.md#084-b--physical-oled-pass)
  passed. Keep the independent worker, 100 ms governor and 100 kHz bus.

## Chapter 15 — It’s Alive!

[096](investigations/096_ANATOMY.md) merged in #100 at `d4f3d48`.
David and ChatGPT approved the [integration decisions](decisions/APPLICATION_ARCHITECTURE.md#physical-integration-decisions).

097 merged in #101 at `fe21c8e`. [Physical input](../docs/ARCHITECTURE.md#physical-input-boundary)
is optional. Simulation remains the default. The switch owns CONFIG.

098 [Nerves of Steel](investigations/098_NERVES.md) merged in #102 at
`ed3e6f2`. It adds production
supervision, confined quarantine and guarded automatic recovery.
[Combined regression](../docs/DEVELOPMENT.md#physical-application-regression)
passed 200 tests on pipes and loopback. No deployment, integrated Pi
or household qualification. A persistent flood can still inhibit all
physical input. Selective edge suppression awaits separate Pi approval.

099 — The Monster Speaks! Merged in #103 at `68870b6`.
[Physical OLED feedback](../docs/ARCHITECTURE.md#independent-oled) spans
graph saves. Ticket origin separates browser and promotion from physical
focus. Protected failures use terminal evidence. D42 is presentation only.
[Integration qualification](probes/qualify_099.py) uses fake panels,
pipe GPIO and loopback. The [combined regression](../docs/DEVELOPMENT.md#physical-application-regression)
passed 325 tests on Linux CPython 3.12, including 17 new cases. No
deployment or integrated hardware evidence.

100 (#104) and 101 (#105, deployed `d04795c`) completed both four-card
Pi rounds with clean shutdowns and simulated destinations. See the
[consolidated evidence and comparison plan](investigations/102_REFLEXES.md).
David reports responsive controls and no perceived selector flashing in
the second round. Three natural acquisition pauses recovered in each.

102 merged #106 and deployed clean at `6247e44`. David completed three
short 100 kHz physical comparisons with simulated destinations.
[103 — The Monster’s Fast Lane](investigations/103_FAST_LANE.md)
recommends stock OLED and closing the packing experiments. Keep 100 ms,
full diagnostics and both encoders. Retain the bounded GPIO continuation
provisionally. Physical benefit under drain pressure remains unproven.

Stay at 100 kHz. One isolated stock comparison at 400 kHz awaits module,
electrical and platform checks (recorded Trixie versus requested Bookworm)
and explicit owner approval. No boot change or physical run in 103.
Live equipment remains separately gated.

## Chapter 13 — Giving the Monster a Black Box

David accepted all seven assignments. First-parent merges on main follow.

| Assignment | PR | Merge |
|---|---|---|
| [073 Anatomy of the Black Box](investigations/073_BLACK_BOX.md) | [#78](https://github.com/djacobson/clonker-20000/pull/78) | `7678d24` |
| [074 Visibility Without Interference](investigations/074_VISIBILITY.md) | [#79](https://github.com/djacobson/clonker-20000/pull/79) | `4962220` |
| [075 Building the Black Box](investigations/075_FOUNDATION.md) | [#80](https://github.com/djacobson/clonker-20000/pull/80) | `6051212` |
| [076 Connecting the Nervous System](investigations/076_ACTION_HISTORY.md) | [#81](https://github.com/djacobson/clonker-20000/pull/81) | `c4f4a58` |
| [077 Fingerprinting the Gremlins](investigations/077_FINGERPRINTS.md) | [#82](https://github.com/djacobson/clonker-20000/pull/82) | `c58f28d` |
| [078 Opening the Black Box](investigations/078_CAPTURE.md) | [#83](https://github.com/djacobson/clonker-20000/pull/83) | `01f8355` |
| [079 Weighing the Black Box](investigations/079_WEIGHING.md) | [#84](https://github.com/djacobson/clonker-20000/pull/84) | `0b407ca` |

[D36–D47](decisions/APPLICATION_ARCHITECTURE.md#black-box-decisions)
govern the [capture policy](../docs/ARCHITECTURE.md#diagnostic-capture-and-retention)
and [CONFIG downloads](../docs/PLATFORM.md#diagnostic-downloads).

The owner completed [five Pi rounds and profiling](investigations/079_WEIGHING.md#owner-pi-evidence)
and [simulated Zero 2 W operational acceptance at `bd0f3dd`](investigations/079_WEIGHING.md#owner-operational-acceptance-at-bd0f3dd).
Safari downloads, empty-slot errors, incident persistence and correlation,
Back recovery, RUN transition and shutdown passed. Automated regression
covers terminal retention under recorder turnover.

CPU (+9.68 core percentage points) and recipe (+3.854 ms) exceeded the
investigation thresholds. Full diagnostics remain enabled. [Application-level
costs](investigations/079_WEIGHING.md#rotary-decision) under physical load
remain unverified.

## Prior qualification

Chapter 12 closed with [PR #77](https://github.com/djacobson/clonker-20000/pull/77)
at `96164752fe7c7e36d5cdfecf8ecfc9e1c21f6816`.

## 072 — The Last Dance

[071 owner Pi closeout](investigations/071_APPLICATION.md#owner-pi-closeout)
passed 29/29, merged #76. David approved [D30–D35](decisions/APPLICATION_ARCHITECTURE.md#lg-pointer-ownership).
[Owner qualification](investigations/072_DANCE.md#owner-qualification)
closed Chapter 12 on December 29, 2026. David verified all ten household
Picture Cycles visually. Accept Linux LG for this application workload.
Earlier scheduling excursions remain unexplained and nonblocking.
Final handheld production qualification remains open.

## LG references

Retain [controlled transport evidence](investigations/055_TRANSPORT_CLOSEOUT.md),
[historical signatures](investigations/052_LG_WEBOS.md),
[owner pairing results](investigations/060_LG.md#owner-supervised-pi-closeout),
[SSG verification](decisions/APPLICATION_ARCHITECTURE.md#lg-tls-service-identity)
and [pairing ownership](decisions/APPLICATION_ARCHITECTURE.md#5101--lg-pairing-ownership).
Keep keys private. Further equipment access requires separate authorization.
Optional Pi Chromium and iPad Safari visual checks remain deferred.

## Production application

[045 assembly](investigations/045_APPLICATION_ASSEMBLY.md) led to
[046 lifecycle](investigations/046_APPLICATION_LIFECYCLE.md),
[047 persistence and identity](investigations/047_CONFIGURATION_PERSISTENCE.md),
[048 administrative HTTP](investigations/048_ADMINISTRATIVE_HTTP.md) and
[049 Test Remote](investigations/049_TEST_REMOTE.md) merged through
[PR #55](https://github.com/djacobson/clonker-20000/pull/55).
Use the [persistent console](../docs/DEVELOPMENT.md#persistent-application-console)
and [trusted LAN precautions](../docs/PLATFORM.md#administrative-access).
Review [deferred enhancements](DEFERRED_ENHANCEMENTS.md), including DE-005
for imported action IDs and DE-006 for the recipe site.

## Qualified baseline

Chapter 9 closed with [David’s 043 report](investigations/040_INTEGRATED.md#owner-qualification).
All 25 Denon/Roku stages passed across revisions on Pi Zero 2 W with
synthetic controls. Final regression passed 297/297 at `fa6de6e`.
Retain the [original uncertain interruption](investigations/041_CANCELLATION.md),
[HTTP correction](investigations/042_CANCELLATION.md) and
[intermittent Denon evidence](investigations/037_SYNTHETIC_CONTROLS.md).

Preserve qualified defaults. Roku volume selection awaits equipment evaluation. Repeat gesture boundaries, room changes and saturation with
physical controls. Evaluate Denon spacing and reversals with
physical input during later qualification.
