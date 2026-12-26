# 022 — TCP readiness implementation and qualification

Chapter 7, following merged #27. Promote the bounded wait experiment in 021. Add only a borrowed Session.fileno observer to core TCP and a separate asyncio helper selected once. Provisionally prefer EVENT on Linux. Support configurable POLL as reference and fallback. Keep native behavior, operation identity, absolute deadlines, delivery uncertainty, standalone use and primary/secondary diagnostics.

Require one owner, explicit coalesced wakes, bounded turns and registration invalidation before mutation. Qualify both modes against loopback streams, independent byte records, pressure, expiry, races, injected failures, cancellation, replacement, descriptor reuse and shutdown. Regress 010, 011, 014 and 015 unchanged. Compare idle and active costs, latency, callbacks and resource settlement. Exercise Denon through adapter bookkeeping. Prepare Pi, Wi-Fi, subsequent equipment and optional SparkFun trials.

Update supported API and examples, durable decisions and checkpoint. Record [evidence and target procedure](../investigations/022_TCP_READINESS_IMPLEMENTATION_QUALIFICATION.md). Push branch and open PR against main for owner review without merging.

No live switching, settings, application scheduling, dispatcher, new production adapters, HTTP dependencies or implementations, TLS, WebSocket, recovery framework, restart policies, persistent diagnostics, deferred features, deployment or equipment access. Stop for review if ownership requires substantial additional machinery.
