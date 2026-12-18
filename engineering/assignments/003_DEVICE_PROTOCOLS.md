# Assignment 003 — Device Adapters and Protocol Knowledge

Status: Ready for owner initiation in Codex; analysis and documentation only.

## Objective

Extract the manufacturer-specific protocol knowledge and successful device behavior of Clonker 10000 before Linux adapter development. Read AGENTS.md, engineering/CURRENT_WORK.md and the merged Assignment 002 investigation. Examine the actual original production source, recipes, relevant tests and supporting documentation. Pin the source commit (prefer the Assignment 002 snapshot dfeb9114b4d0e1e8fae5af1aeead9e4e6e39fcfb or identify and explain any later changes). Separate implemented behavior, reported equipment observations, hypotheses, and proposed Linux validation.

## Scope

- Roku ECP: requests and response handling, supported command mappings, persistent HTTP, navigation and skip holds, volume hold/braking, release safety limits, retry and abandonment semantics, endpoint/session ownership and invalidation.
- Denon: TCP command syntax and framing, connection lifecycle, readiness, command acceptance versus verified state, response parsing/draining, adaptive volume pacing (including exact baseline constants and input-time behavior), reconnect/cancellation and ambiguous send handling.
- LG webOS: SSAP registration, assisted pairing, key persistence and endpoint selection; plain WS versus WSS; authenticated control and pointer socket discovery/lifecycle; framing, replies, retention, timeouts, error handling and bounded recovery. Extract the actual Picture Cycle recipes and command sequences, timing, navigation assumptions and known model differences, without exposing private settings.
- Generic HTTP, TCP and Wake-on-LAN: supported operations, encoding/framing, dispatch rules and error boundaries. Distinguish current paths from legacy or experimental paths.
- Cross-device: routing/ownership, connection sharing, session cleanup and interaction with the queue. Reference Assignment 002 rather than duplicating generic application architecture.

For each mechanism, distinguish observed protocol requirements, verified behavior, policy/tuning choices and CircuitPython-specific constraints. Identify what to preserve, adapt, reevaluate or defer. Capture exact relevant wire formats, endpoints/ports, timing constants, lifecycle and failure semantics as supported by the source; mark uncertain manufacturer behavior or undocumented protocol assumptions explicitly. Use source paths, symbols and pinned line references. Identify documentation discrepancies. Do not assume an implementation detail is a manufacturer requirement.

## Validation planning

Propose standalone Linux experiments for plain WS and WSS on the two LG environments, including cold/warm sessions, pairing, pointer navigation, idle/reconnect, ambiguous send/failure detection and recovery. Prioritize the unresolved WSS Gremlin without asserting that Linux fixes it. Include staged tests for Roku holds/releases, Denon pacing and response handling, generic transports and eventual combined workloads. Cite original test evidence and failure signatures; detailed analysis of CircuitPython internals, heap and platform-specific workarounds belongs to Assignment 004. Do not run equipment tests or implement Linux experiments as part of this assignment.

## Deliverables

1. Create engineering/investigations/003_DEVICE_PROTOCOLS.md containing source-grounded protocol findings, behavior and timing inventory, discrepancies, boundaries of evidence, unresolved questions and proposed standalone validation scenarios.
2. Update docs/PROTOCOLS.md with concise human-readable protocol reference (first-generation evidence vs planned Linux behavior), linking to the investigation instead of duplicating it.
3. Reconcile engineering/CURRENT_WORK.md as a concise rolling checkpoint, recording analysis status and remaining work without claiming owner acceptance or merge.

## Constraints and completion

Original repository is read-only. No application code, deployment, equipment changes, Linux dependency decisions, or architectural commitments. No disclosure or copying of credentials, pairing tokens, actual IP/MAC addresses, or private configuration; use placeholders. If access is blocked or evidence is missing, report the limitation rather than guessing. Inspect relevant tests without execution; check source references and document links and report actual validation, files changed, limitations and open questions. Push a dedicated branch and open a pull request against main with summary and validation results. Do not merge; owner review is required.
