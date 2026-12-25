# 011 — Native TCP I/O flexibility

Investigate flexibility before device adapters depend on the shared transport. Preserve the qualified 010 nonblocking default at cdebd99. Record David’s LINUX-TCP-04 results in [010](../investigations/010_PERSISTENT_TCP_IMPLEMENTATION.md). Document owner-approved extensibility, adapter policy boundaries and stable production headers in AGENTS.md and apply the convention.

Trace Clonker 10000 production, standalone tests, documents and history for native mode alternatives, especially evidence for Denon volume versus discrete Custom Actions. Separate device behavior from runtime constraints.

Prototype real nonblocking, blocking and CPython timeout calls on the shared lifecycle. Evaluate session defaults, per-operation overrides, localized functions, pending work, safe restoration and ownership. Only explicitly experimental modes may sacrifice cooperative cancellation or deadline guarantees. No implicit replay.

Use externally bounded loopback tests for persistent exchanges, bursts, discrete requests, unsolicited input, transitions, pressure, timing, cancellation, retirement, recovery and handoff. Rerun 010. Measure idle polling cost, prepare Pi commands and quantify implementation and maintenance costs. Report evidence and recommendation in [011](../investigations/011_NATIVE_TCP_IO_FLEXIBILITY.md) and refresh CURRENT_WORK.

No Pi deployment, equipment access, adapters, controls, dispatcher or editor work. Keep architecture aligned with approved decisions. Submit a dedicated branch and PR against main for owner review without merging.
