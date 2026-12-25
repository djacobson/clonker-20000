# 014 — Denon TCP adapter

Record the owner's December 24 LINUX-TCP-06 results in [012](../investigations/012_SUPPORTED_NATIVE_TCP_EXTENSION.md).
Review Clonker 10000 production, history, documentation and standalone tests
before transferring Denon behavior. Preserve exact mappings, matching Custom
Actions, HTTP fallback routing, input-based pacing and idle receive maintenance.
Use Session with a small optional native comparison boundary.

Qualify independently on controlled loopback. Require ordered CR bytes, timing
evidence, bounded status framing, safe replacement, expiry, cancellation, fresh
recovery, cleanup and no replay. Run both TCP regressions once. Document the
interface, evidence, open decisions and safe subsequent owner plan in the
[report](../investigations/014_DENON_TCP_ADAPTER.md) and update the checkpoint.

No application core, controls, editor, other transports, equipment contact,
Pi deployment or final native policy selection. Submit a dedicated branch
and PR against main for owner review without merging.
