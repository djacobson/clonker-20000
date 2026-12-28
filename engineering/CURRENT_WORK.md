# Chapter 11 — The Gremlin’s Last Stand

**051 closes Chapter 10 — Assembling the Monster, pending owner review.**
[050 Pi and Safari results](investigations/050_PI_SAFARI.md) cover changed
saves, recipe import, restart recovery, live Denon/Roku control during
recipe waits, mode changes and orderly shutdown. No reported blocker to
planning. Retain the [open checks](investigations/050_PI_SAFARI.md#outstanding-evidence).
LG and Picture Cycle execution were excluded.

## 054 — Pi preparation pending owner review

[Investigation and staged Termius runbook](investigations/054_PI_TRANSPORT.md)
covers a disposable ARM64 environment, full matrices, timer controls,
cold versus warm latency, idle heartbeats and equal-block drains.
Cloud CPython 3.13.5 reproduced >100 ms gaps with and without TLS.
Runnable wait contributed to one WS excursion. WSS cause remains open.
The Linux loopback WSS median including fresh setup was 3.689 ms versus
0.090 ms for a reused matched exchange. No retention decision.
Existing regression 390/390. No Pi results, production changes,
household traffic or deployment. Review before owner execution.

## 052–053 — controlled transport

[LG history and Linux qualification plan](investigations/052_LG_WEBOS.md)
separates the Den native stalls, execution-context failures and TLS
allocation failures. The cause remains open. Keep Sunroom WS and Den WSS
evidence separate under the [roadmap](decisions/CHAPTER_ROADMAP.md).

[Standalone cloud evidence](investigations/053_STANDALONE_TRANSPORT.md)
covers raw TLS, WS and WSS with controlled peers. Deadline and cleanup
limits held with independent close deadlines and forced abort. WSS timer
gaps above 100 ms recurred with lighter sampling. Investigate responsiveness
and drained RSS growth on Pi before promotion. Regression 390/390.
No production changes, deployment or household communication. Keep SSAP correlation in LG where practical.
Trust, retention and completion contracts remain open. Preserve the
[pairing decision](decisions/APPLICATION_ARCHITECTURE.md#5101--lg-pairing-ownership)
and compare later workloads with the
[pre-LG baseline](investigations/050_PI_SAFARI.md#pre-lg-baseline).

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
