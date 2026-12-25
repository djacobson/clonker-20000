# Assignment 013 — Networking Library API Guide

Document default Session and supported optional NativeSession against main at `41a93c3`. Keep the [guide](../../docs/NETWORKING_API.md) authoritative for public usage, link it from README and architecture, and require examples in AGENTS.md even for supported capabilities without consumers. Architecture retains ownership, responsiveness and adapter policy rationale.

## Validation

Extracted each Python block verbatim and ran it from the repository root with `timeout -k 1s 10s python3 -` on Codex Linux, CPython 3.12.14. Both exited 0. Each used one ephemeral IPv4 loopback listener and one accepted socket with two-second peer timeouts.

- Session reused the connect record, completed both writes and verified echoes of `one` and `two` before explicit retirement.
- NativeSession completed three one-byte writes with a 0.2 s default, a nonblocking repeat override and the default again. The same peer received `PRU`. This checks API usage and stream continuity. It does not measure native wait behavior or qualify a device policy.

Documentation only. No true blocking stall test, deployment, Pi access or equipment contact.
