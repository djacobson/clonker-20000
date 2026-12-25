# Assignment 018 — Linux HTTP comparative experiments and architecture investigation

Chapter 7 continues [017](../investigations/017_HTTP_LIBRARY_INVESTIGATION.md) after PR #23. Review AGENTS, current work, networking contracts, architecture, investigations 003/008/012/014/015, TCP implementations and qualification, and historical consumers using current actions.py.

- Compare HTTPX and direct httpcore with adjustable recording peers. Count arrivals independently through lifecycle changes, transmission faults, replay races, deadlines, cancellation, framing and recovery. Record exact settings, versions and short-run descriptor, memory and scheduling evidence.
- Evaluate cooperative service, application asyncio, networking thread and blocking workers across the full application. Explore Session integration and independent optional bounded FIFO pipelining with mature framing, ordered failures and no replay.
- Review preventive versus acceptance limits and tentative budgets. Separate bounded routine evidence, automatic failure context and selective instrumentation. Justify any localized diagnostic or correctness refinement and preserve contracts with regression tests and applicable API documentation.
- Maintain AGENTS, checkpoint and deferred DE-001/002. Report evidence, uncertainties, next passes and owner choices in the [investigation](../investigations/018_HTTP_COMPARATIVE_EXPERIMENTS.md). Push a branch and open a PR against main for review.

Isolate experimental dependencies. No production HTTP, pipeline, final selection or defaults, broad refactoring, execution or API contract changes, device/server/configuration work, deferred implementation, Pi deployment, equipment access or merge. Exploration cannot qualify production behavior.
