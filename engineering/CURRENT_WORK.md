# Chapter 12 — The Gremlin’s Natural Habitat

## 066 — Physical LG dual-socket connection review

David merged [#70](https://github.com/djacobson/clonker-20000/pull/70)
at `32d9d9adc7bc840712ac2f2ea9cddacbf2ce834d`.
[065 physical discovery](investigations/065_LG_PHYSICAL_DISCOVERY.md#owner-physical-closeout)
passed once per set on December 29, 2026. G1 returned WS 3000 and C6H WSS 3001.
[066 proposal and operator procedure](investigations/066_LG_PHYSICAL_CONNECTION.md)
limits child ports to those scheme-specific values. Controlled Linux only.
Await engineering and owner policy review, then separate David authorization
per TV for one quiet connection attempt. No physical child, button,
overlap, deployment or application work in 066.

## 064 — Retained LG parent and pointer

[Controlled lifecycle, evidence and Pi runbook](investigations/064_LG_POINTER_LIFECYCLE.md)
include the [bounded-join correction](investigations/064_LG_POINTER_LIFECYCLE.md#engineering-review-follow-up)
and [aiowebostv comparison](investigations/064_LG_POINTER_LIFECYCLE.md#aiowebostv-comparative-investigation)
for PR #69. Cloud passed 92 controlled executions and 93 affected
application regressions. [David’s Pi closeout](investigations/064_LG_POINTER_LIFECYCLE.md#owner-pi-closeout)
passed 92/92 (91 unique) at `2f6339a`. Cloud and Pi controlled qualification complete.
[063 owner closeout](investigations/063_LG_POINTER_DISCOVERY.md#owner-pi-closeout)
passed 71/71 on Pi at `1afc7ac`, merged through #68. Discovery fell
from 92.56 to 29.28 ms with overlap. Keep drain pending physical coexistence under
[D1–D15](decisions/APPLICATION_ARCHITECTURE.md#lg-pointer-ownership).
No physical child port approved. Authorize discovery, connection and overlap separately per TV.
Standalone dual sockets only. Application dispatch, recipes and integrated
endurance remain [later gates](decisions/CHAPTER_ROADMAP.md).

[061 owner Pi closeout](investigations/061_LG.md#owner-pi-closeout)
at merged `9678fbd` passed 58/58 controlled executions (57 unique).
Cloud Chromium passed. Optional Pi Chromium and iPad Safari visual
checks remain deferred. No live work or deployment in 061.

[060 qualified on Pi](investigations/060_LG.md#owner-supervised-pi-closeout)
at merged PR #65 (`af023d5`). Both Sunroom G1 WS and Den C6H WSS passed
permanent editor pairing, Save, cleanup, REGISTER and REOPEN. Keep keys private.
[059 native verification](investigations/059_NATIVE.md#owner-reviewed-pi-closeout)
and [056 results](investigations/056_LG.md#owner-reviewed-pi-results) remain references.

Retain [SSG verification](decisions/APPLICATION_ARCHITECTURE.md#lg-tls-service-identity)
and [pairing ownership](decisions/APPLICATION_ARCHITECTURE.md#5101--lg-pairing-ownership).

## 055 — Approved transport baseline

[Pi regression references, WSS investigation and equipment gates](investigations/055_TRANSPORT_CLOSEOUT.md)
reconcile the owner's 15/15 successful [054 runs](investigations/054_PI_TRANSPORT.md)
with the [053 controlled tests](investigations/053_STANDALONE_TRANSPORT.md).
The owner-supplied, ChatGPT-reviewed 055 Pi results establish an accepted
controlled plateau across 8,000 WSS connections. Keep native GC and
skip further standalone memory stress for now. Revisit the unexplained
105.47 ms event-loop gap during integrated application qualification.

Require separate authorization for actual G1 WS and C6H WSS
access, trust decisions, keys, pairing and commands. Follow [052 history](investigations/052_LG_WEBOS.md),
[pairing ownership](decisions/APPLICATION_ARCHITECTURE.md#5101--lg-pairing-ownership)
and the [roadmap](decisions/CHAPTER_ROADMAP.md). The Gremlin remains open
through equipment and integrated RUN/CONFIG testing against the
[pre-LG baseline](investigations/050_PI_SAFARI.md#pre-lg-baseline).
No LG implementation, new runtime dependency, deployment or household test in 055.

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
physical controls. Revisit aggregate Denon diagnostics with the owner
during Flight Recorder work.
