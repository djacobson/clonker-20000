# Chapter 10 — Assembling the Monster

**046 implemented for owner and engineering review.**
[Lifecycle evidence](investigations/046_APPLICATION_LIFECYCLE.md) covers
Cloud regression, simulated administration, loopback owners and subprocess
signals. CONFIG has no listener yet. No deployment or new equipment qualification.

**045 approved and merged in [PR #51](https://github.com/djacobson/clonker-20000/pull/51).**
Follow the [assembly plan](investigations/045_APPLICATION_ASSEMBLY.md).
Persistence and replacement need separate authorization. Preserve direct
trusted-LAN access on 9090 in CONFIG for future server work. Verify the
deployed Pi (recorded CPython 3.13.5) before selecting dependencies and
measure provisional shutdown budgets there.

**044 merged in PR #50.** The [readability review](investigations/044_READABILITY.md)
records approved A1–A5 and normalized AST equivalence, no execution rerun.
Follow the [chapter roadmap and LG qualification plan](decisions/CHAPTER_ROADMAP.md).
Consult [AGENTS.md](../AGENTS.md), [architecture](../docs/ARCHITECTURE.md),
[application decisions](decisions/APPLICATION_ARCHITECTURE.md) and
[deferred enhancements](DEFERRED_ENHANCEMENTS.md).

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
