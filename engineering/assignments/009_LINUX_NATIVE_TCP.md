# 009 — Linux native TCP and persistent transport engineering

Investigate reusable persistent TCP in isolation before choosing production interfaces. Review approved architecture, 008 and Clonker 10000 production code, labs and measured history. Establish incremental historical review as standing policy in AGENTS.md.

Compare native blocking, timeout and non-blocking sockets, readiness and asyncio streams. Exercise single ownership, transfer, reuse, independent receive, partial progress, cancellation, absolute deadlines, replacement, retirement and recovery without replay. Evaluate useful diagnostics, overhead and process versus kernel resource behavior with controlled local peers.

Retain executable probes and [record evidence, recommendations, limitations and Pi and Denon gates](../investigations/009_LINUX_NATIVE_TCP.md). Update CURRENT_WORK. Preserve 008 for HTTP and WebSocket work. Keep translation and adaptive pacing in Denon. Exclude Gremlin throttles, production architecture, dispatcher, hardware, deployment and equipment access. Submit a dedicated branch for owner review against main without merging.
