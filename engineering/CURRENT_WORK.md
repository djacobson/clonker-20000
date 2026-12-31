# Chapter 14 — The Monster Grows Fingers

## 089 — Listening to the Monster

[088 / PR #92](investigations/088_GPIO_LAB.md) merged at `2887829`.
David supplied a silent run and an active run ending at Volume 11
during C23. [Offline analysis and proposal](investigations/089_LISTENING.md)
await David’s approval. Grouped phase samples retained more signed travel
than either live candidate. Fast hand counts are approximate. Keep
production unchanged pending one separately authorized counted check.
No deployment or new hardware work in 089. The everyday monitor and
[085 qualification hold](investigations/085_SURGERY.md#owner-results)
remain in place. OLED operation remains untested.

## 084-A — Closed

[PR #88](https://github.com/djacobson/clonker-20000/pull/88) merged at
`8258078f64ccdd0ede89b85a19599bf41e31b8bc`. David deployed and
[passed all 22 installed Zero tests](investigations/084_OLED.md#084-a-owner-closeout).
No real I²C traffic. Unwired software qualification complete.

## 082 — Giving the Monster a Nervous System

[PR #87](https://github.com/djacobson/clonker-20000/pull/87) merged at
`de20d6a05f41389e0d8ddda99f93d60b552720a2`. David deployed via Clonker -
Deploy in Termius. Installed app/main was clean and synchronized with
origin/main. [082-A passed twice](../docs/DEVELOPMENT.md#schrödingers-switches).
Unwired and platform checks are complete. Physical edges, wired behavior,
boot safety, rotary comparisons and production integration remain open.
Production Controls retains sole promotion authority.

## 081 — Inspecting the Monster’s Nerves

PR #86 merged at `a522e74`. [David completed platform preparation and
grouped acquisition](investigations/081_NERVES.md#owner-closeout).
Physical edges, switches and boot safety remain open.

## 080 — Mapping the Nervous System (approved, #85 merged at `e85eabd`)

[Investigation and provisional transfer sheet](investigations/080_MAPPING.md)
reflect David’s review. He approved the approach and provisional map.
D42 now preserves the selector gesture for OLED amusement only. Plan the
standalone monitor first for wiring checks. Both board views confirmed.
Retain panel controls, WAGOs and SH1106. Retire SERVICE/DEVICE outright.
No implementation, wiring, deployment or equipment access authorized.
Follow the [single-transplant roadmap](decisions/CHAPTER_ROADMAP.md#chapter-14--the-monster-grows-fingers).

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
investigation thresholds. Full diagnostics remain enabled. [Rotary
optimization and physical comparisons](investigations/079_WEIGHING.md#rotary-decision)
await physical measurements. GPIO and OLED integration remain untested.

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

Preserve qualified defaults. Roku volume selection awaits physical encoder
evaluation. Repeat gesture boundaries, room changes and saturation with
physical controls. Evaluate Denon spacing and reversals with
physical input during later qualification.
