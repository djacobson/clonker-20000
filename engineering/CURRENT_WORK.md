# Chapter 11 — The Gremlin’s Last Stand

**051 closes Chapter 10 — Assembling the Monster, pending owner review.**
[050 Pi and Safari results](investigations/050_PI_SAFARI.md) cover changed
saves, recipe import, restart recovery, live Denon/Roku control during
recipe waits, mode changes and orderly shutdown. No reported blocker to
planning. Retain the [open checks](investigations/050_PI_SAFARI.md#outstanding-evidence).
LG and Picture Cycle execution were excluded.

## 060 — Registration and CONFIG pairing pending review

[059 accepted on Pi](investigations/059_NATIVE.md#owner-reviewed-pi-closeout)
includes native Den TLS and WSS gates. No registration in those gates.
[060 transfer and cloud evidence](investigations/060_LG.md) covers
production direct WebSockets, LG registration and permanent editor pairing.
[Owner procedure](investigations/060_PI.md) requires separate authorization
for each target and gate. Use normal v5 keys. Never force pairing to test.
Review follow-up restricts LG ports and requires clean pairing retirement.
Controlled suites passed 55/55 and full regression passed 390/390. Retain the earlier
Roku timing miss in the investigation. No 060 household access, real key
changes or deployment.

Keep the [SSG decision](decisions/APPLICATION_ARCHITECTURE.md#lg-tls-service-identity)
and [pairing ownership](decisions/APPLICATION_ARCHITECTURE.md#5101--lg-pairing-ownership).
Future LG dispatch must coordinate runtime and CONFIG retirement.
Commands, pointer, Picture Cycle, integrated RUN/CONFIG and endurance
remain open. Preserve [056 results](investigations/056_LG.md#owner-reviewed-pi-results).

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
