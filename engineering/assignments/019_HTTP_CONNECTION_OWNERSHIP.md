# Assignment 019 — HTTP connection ownership, response integrity and recovery

Chapter 7 follows merged PR #24. Review AGENTS, checkpoint, networking API, 017–018 and their probes, TCP and diagnostics, application decisions and historical HTTP, Roku and CONFIG consumers.

- Compare direct ownership, constrained pooling and Session with mature parsing. Separate lifecycle mechanisms from adapter policy. Exercise one-shot isolation, surplus and conflicting framing, parser versus kernel visibility and practical limits.
- Trace the overlapping timeout and cancellation failure through source and upstream reports. Vary cancellation phase and offset, record arrivals independently, repeat recovery and distinguish uncertain transmission from unsent work. Never replay.
- Compare synthetic endpoint switching, idle expiry and longer retention with connection, descriptor, memory and latency evidence. Consider all four execution models without a full workload comparison.
- Revisit dedicated fixed command batches under the [approved constraints](../decisions/APPLICATION_ARCHITECTURE.md#http-ownership-and-scope). Keep dependencies experimental. Only localized justified production refinements with regression coverage and applicable reference updates are authorized.
- Update guidance and continuity. Retain reproducible probes, run regressions and report settings, limitations, recommendations and owner decisions in the [investigation](../investigations/019_HTTP_CONNECTION_OWNERSHIP.md). Push and open a PR against main for review.

No production HTTP or pipelining, final selection, public API or architecture changes, adapter, room management, server, DE-001/002, Pi, equipment or merge work.
