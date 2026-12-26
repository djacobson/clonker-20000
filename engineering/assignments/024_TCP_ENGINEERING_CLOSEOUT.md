# 024 — TCP engineering closeout

**Complete for the current transport scope.** Reconcile the [owner qualification](../investigations/023_PI_QUALIFICATION_DENON_ASYNCIO.md) with the probes and record the [approved architecture](../decisions/APPLICATION_ARCHITECTURE.md). Documentation only. No runtime, probe, dependency or interface changes.

Use EVENT by default for the future Linux application and retain POLL for troubleshooting. Keep one nonblocking Session implementation and independent standalone operation. Preserve efficient, bounded failure evidence so engineering review can progressively replace severe recovery actions with proven local repairs.

Physical GPIO and rotary encoders, production concurrency, battery consumption and runtime, production Flight Recorder integration, full recovery escalation and systemd restart policy remain unqualified. HTTP, TLS, WS and WSS implementations require independent qualification. None blocks TCP closeout.

Resume [ordinary HTTP engineering](../CURRENT_WORK.md) separately. No HTTP implementation in this assignment.
