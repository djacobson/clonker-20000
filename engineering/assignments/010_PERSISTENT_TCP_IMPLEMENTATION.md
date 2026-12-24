# 010 — Persistent TCP implementation

Owner-authorized scope following [009](../investigations/009_LINUX_NATIVE_TCP.md) and the [architecture decisions](../decisions/APPLICATION_ARCHITECTURE.md).

- Review 008/009, both probes, Clonker 10000 production TCP and Denon, tests and experimental history under the permanent knowledge-transfer policy. Record David's December 24 Pi evidence with 009.
- Implement a reusable Linux session with explicit ordering, reuse, replacement, cancellation, independent reads and partial writes, absolute deadlines, bounded retirement, transfer and recovery without replay. Retain permanent diagnostic IDs, timing and failure precedence. Evaluate selective native snapshots.
- Compare actual native blocking, positive timeout and nonblocking paths separately from caller scheduling. Keep production bounded and avoid divergent implementations. Leave expensive alternatives in experiments.
- Exercise production with standalone controlled peers including pressure, invalid ordering, faults and repeated lifecycles. Report cloud observations, interface gaps and proposed owner Pi and scripted Denon checks in [010](../investigations/010_PERSISTENT_TCP_IMPLEMENTATION.md). Reconcile the checkpoint and architecture.
- Exclude device policy, throttling, complete diagnostics, controls and application framework. No deployment, equipment contact, scheduler selection or mandate for higher protocols. Push a dedicated branch and open a PR to main for owner review without merging.
