# Chapter 16 — The Monster Comes Home

[107 — The Monster Unplugged](investigations/107_UNPLUGGED.md) follows
[106](investigations/106_HOMECOMING.md) and merged #110. David selected
[HOLD](../docs/HARDWARE.md#dfr0969-supply). A1 inventory confirmed by owner.
A2 confirmed checkout, pins and visible USB halt cue. A3.1 confirmed button access
and HOLD. A3.2 visual inspection passed. Single intended feed identified.
HOLD pads 0.04–0.06 V off, 5.133 V on. USB 5.128 V on. OFF repeated. Retain physical disconnection.
B1 boot and SSH passed. One early Wi-Fi ARP error, no repeat through 38
minutes. B2 isolated startup and selection passed. After correcting the HTTP
responder, one fresh Down tap passed. Five-minute idle observation passed.
Handheld controls responsive. Same boot, writable root, 39.2 °C. Loaded voltage deferred to avoid moving the pack.
C1 exit 0. C2 battery halt cue matched USB. C3 physically disconnected.
C4 new boot ID, SSH and writable root confirmed. Early Wi-Fi error recurred.
Cable insertion left supply off. One press started Pi. Fresh isolated Down passed.
C6 exit 0, peer stopped, normal network restored. Gate C complete.
Gate D approved with four LEDs. Private 287adc27 found. D2 safeguards
confirmed. Live RUN confirmed on console. OLED and Denon volume confirmed. Roku taps passed. Den LG Picture Cycle passed. Diagnostic capture reported.
One brief RUN / Den while scrolling, cause unknown. No further live exercise.
D8 exit 0, D9 health passed. GPIO retries recovered. Halt and isolate. No deployment authorized.
See the [sequence](decisions/CHAPTER_ROADMAP.md#chapter-16--the-monster-comes-home).

## Chapter 15 complete — The Monster Graduates

David approved [105 closeout and live evidence](investigations/105_GRADUATES.md)
following [104](investigations/104_STRIDE.md) (#108). Qualified production
application **`6247e44fa06775024002cb5558f167fcb650726e`**, configuration
`287adc27`, activation sequence 1. Physical Pi Zero 2 W operation passed
with full diagnostics and live equipment on direct USB power, battery
board disconnected. Keep the [provisional 300 kHz bus and rollback](../docs/PLATFORM.md#oled-bus-and-rollback).
Simulation remains the default launch mode.

Keep the [physical integration decisions](decisions/APPLICATION_ARCHITECTURE.md#physical-integration-decisions)
and qualified defaults. Occasional Custom Action selection inaccuracies
remain accepted. See [prior Pi rounds](investigations/102_REFLEXES.md)
and [GPIO disposition](investigations/103_FAST_LANE.md#gpio-disposition).
The live pass is bounded. Long-term reliability and battery behavior remain open.

## Chapter 13 — Giving the Monster a Black Box

[Chapter 13 closeout](investigations/079_WEIGHING.md#owner-operational-acceptance-at-bd0f3dd)
covered simulated operation, incident retention and Safari downloads.
Keep [full diagnostics](../docs/ARCHITECTURE.md#diagnostic-capture-and-retention)
despite [measured overhead](investigations/079_WEIGHING.md#rotary-decision).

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
The USB-powered physical follow-up is recorded in 105.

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
