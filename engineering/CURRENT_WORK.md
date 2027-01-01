# Chapter 16 — The Monster Comes Home

[107 — The Monster Unplugged](investigations/107_UNPLUGGED.md) completed
the supervised charger-free couch trial. David verified Denon volume,
Roku taps, LG Picture Cycle and diagnostic capture after a battery cold
restart. Final halt and physical isolation confirmed. Keep the
[HOLD operating limits](../docs/HARDWARE.md#dfr0969-supply) and manual
launch. No endurance, loaded voltage or button-only isolation claim.

One brief RUN / Den during faster turns remains unexplained. GPIO
retries recovered. An early Wi-Fi ARP error appeared once on each boot
with SSH working. Preserve private captures for correlation if needed.
[108](../docs/APPLIANCE.md) implements the [106](investigations/106_HOMECOMING.md)
appliance tooling and unit. Only assigned RUN announcements change in the
application (room above RUN).
[109 USB evidence](investigations/109_MOVES_IN.md) covers D2 on 267cd0c
and the approved upgrade to `ba36572` in draft #113. D5 independently
verified restart suppression for exit 42. D6 confirmed durable inactive
save, preserved backup and protective exit 42. E and F recorded automatic
boots, bounded crash recovery and configuration fallback. After F2,
production is inactive and disabled. Temporary boot observer still enabled.
Next is approved-scope rollback, manual recovery and observer cleanup after
operational authorization. Keep battery service work for
[110](decisions/CHAPTER_ROADMAP.md#chapter-16--the-monster-comes-home).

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
The live pass is bounded. Long-term reliability and battery endurance remain open.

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
