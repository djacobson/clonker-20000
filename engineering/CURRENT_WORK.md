# Chapter 13 — Giving the Monster a Black Box

## 077 — Fingerprinting the Gremlins

[Transport evidence and controlled histories](investigations/077_FINGERPRINTS.md)
on `assignment-077` for ChatGPT and owner review. Based on merged
[076](investigations/076_ACTION_HISTORY.md) at `c4f4a58` (PR #81).
[D36–D47](decisions/APPLICATION_ARCHITECTURE.md#black-box-decisions)
guide the work. Transport owners capture primary failures and separate
cleanup, recovery and background work. Denon aggregates and current graph
providers are in place. Offline and loopback evidence only. No deployment,
equipment access or Pi qualification.

Next address incident retention, combined report generation and CONFIG
retrieval. Physical activation, OLED feedback and persistence remain open.
Keep the production observability gate and
[074 measurement plan](investigations/074_VISIBILITY.md#measure-before-acceptance).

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

## Qualification gate

Follow the [roadmap](decisions/CHAPTER_ROADMAP.md#production-observability-and-physical-controls).
[Production diagnostics](decisions/APPLICATION_ARCHITECTURE.md#5111--application-diagnostics-and-metrics)
must be ready before integrated Picture Cycle qualification using GPIO
and the Custom Action rotary encoder. Individual GPIO and display
bring-up can proceed independently.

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
