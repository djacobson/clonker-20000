# Assignment 020 — Application execution architecture

Chapter 7 follows merged PR #25. Investigate before selecting transports. Review AGENTS, checkpoint, application decisions, supported networking guide, 017–019, TCP implementations and qualification, HTTP and pipeline probes and actual Clonker 10000 consumers from controls through diagnostics.

- Record owner approval for independent ordinary HTTP and bounded-batch implementations, composed with shared definitions and mechanisms only where useful.
- Compare application asyncio, dedicated networking asyncio, cooperative turns and bounded blocking workers across application lifecycle, controls, display, dispatch, adapters, networking, CONFIG, persistence and diagnostics. Evaluate public Session integration and future TLS, WebSocket and browser serving.
- Preserve Dumb Queue admission, independent progress, device sequencing, delayed recipes, captured routes, revision safety and defensive release. Exercise adjustable focused and mixed synthetic loads with independent input and peer evidence. Measure tails, correctness, resources, shutdown and synchronous interference separately.
- Continue 019 using direct httpcore and a constrained pool. Test writer termination, repeated cancellation, supervised retirement, stalled cleanup, bounded evidence and fresh recovery without replay.
- Retain small probes, reconcile architecture and checkpoint, run regressions and report source findings, assumptions, limitations, target work and owner choices in the [investigation](../investigations/020_APPLICATION_EXECUTION_ARCHITECTURE.md). Push and open a PR against main for review.

Investigation only. Keep dependencies experimental. Only justified localized production refinements with regression tests are authorized. No final selections, public API changes, broad refactoring, production execution, transport, device or server implementation, deferred enhancements, deployment, equipment access or merge.
