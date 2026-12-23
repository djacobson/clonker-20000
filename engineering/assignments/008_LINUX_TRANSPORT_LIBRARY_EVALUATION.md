# Assignment 008 — Linux transport library evaluation

Evaluate Linux and CPython networking for Clonker 20000 before implementing transports. Start with LG WSS and compare ordinary WS. Follow AGENTS.md and CURRENT_WORK. Apply all twelve [Chapter 5 decisions](../decisions/APPLICATION_ARCHITECTURE.md) over conflicting proposals in 006. Consult ARCHITECTURE, PROTOCOLS and investigations 002–004 and 006.

- Pin both repositories. Trace current Clonker 10000 TCP, TLS, HTTP, WebSocket and diagnostic code through consumers and standalone tests. Separate portable practice, required behavior, library capabilities, possible local responsibilities, platform remedies and open experiments.
- Distinguish classic send stalls, GH22C and GH23A across isolated, integrated and initialization experiments. Treat the owner's 11.0.1 update and resource hypothesis as preliminary.
- Compare a focused set of mature options on the established Pi environment, including dependency cost, API, trust, lifecycle, deadlines, backpressure, cancellation, hidden retries and observability. Separate readiness, coroutine and bounded synchronous mechanisms from scheduling. Prefer non-blocking production I/O. Avoid parallel implementations and speculative infrastructure.
- Preserve permanent numeric and symbolic diagnostics, first failure evidence, bounded recovery and no automatic replay after uncertain transmission. Examine Linux resource stability.
- Recommend flexible discovery with independent qualification, equivalent workloads, real LG and other device trials, mixed stress, measurable gates and a focused successor.

Small reproducible Codex probes only. Record versions, results and limits. No production implementation, deployment, live equipment changes or reference repository edits. Library, execution and boundary decisions remain with David.

Deliver the [investigation](../investigations/008_LINUX_TRANSPORT_LIBRARY_EVALUATION.md), useful probes and a concise checkpoint. Leave human reference material alone absent factual errors. Commit and push a dedicated branch, open a PR to main with findings, tests, limitations and next steps, and leave it unmerged.
