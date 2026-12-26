# 021 — TCP readiness and asyncio integration

Chapter 7, following PR #26. Before HTTP implementation or application scheduling, investigate selectable scheduled and readiness-driven service on the approved single asyncio loop. Preserve the qualified TCP implementation, standalone use and adapter policies.

- Review Linux and historical source, supported contracts, 017–020 experiments and qualification. Compare public Session polling, external readiness and native asyncio alternatives.
- Prototype in engineering only. Use independent recording loopback peers and shared tests for idle, command bursts, concurrent work, backpressure, failures, silent deadlines, cancellation, replacement and stale registrations. Measure responsiveness, work and resources. Run qualify_010, 011, 014 and 015.
- Record owner decisions on dispatch, bounded admission, isolation, progressive recovery and diagnostic feedback. Report interface and ownership implications, tradeoffs, evidence limits and target qualification needs.
- Reserve supported API and execution changes for review. No production scheduler, transports, dependencies, adapters, configuration, recovery implementation, persistent diagnostics, restart policy, deferred items, deployment or equipment access.

[Investigation and reproduction](../investigations/021_TCP_READINESS_ASYNCIO_INTEGRATION.md). Submit for owner review against main without merging.
