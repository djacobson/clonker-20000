# Assignment 002 — Application Architecture and Proven Behavior

Status: Authorized for analysis and documentation only.

## Objective

Extract transferable application architecture and behavior from djacobson/clonker-10000 for the Linux successor. Read AGENTS.md and engineering/CURRENT_WORK.md first. Inspect actual original production source and relevant tests and documentation. Record the original commit examined; distinguish source-confirmed behavior, documented physical observations, hypotheses and proposed Linux behavior. Do not claim Linux implementation or hardware validation.

## Scope

- Application lifecycle and initialization; module responsibilities and dependencies.
- Physical controls and logical intent, room selection, recipes and device configuration.
- Generic action dispatch, Dumb Queue, scheduling and ordering.
- Encoder acceleration, button holds, pacing, recovery and user-visible feedback.
- Custom Actions and multi-command sequences.
- Commanded versus verified equipment state.
- Configuration, diagnostics, Flight Recorder and management interfaces.
- Identify discrepancies between documentation and implementation, and important behavioral invariants and regression-test candidates.

Classify findings as Preserve, Adapt, Reevaluate or Defer, explaining rationale. Separate behavioral requirements from CircuitPython implementation details. Include source paths, symbols and line ranges or commit-pinned links for material findings. Do not assume every historical workaround is required. Detailed protocol extraction, platform workaround analysis and hardware reuse belong to subsequent assignments.

## Deliverables

1. Create engineering/investigations/002_APPLICATION_ARCHITECTURE.md with evidence, architecture inventory, behavior/invariants, classification, unresolved questions and suggested regression tests.
2. Update docs/ARCHITECTURE.md concisely only where justified, clearly labeling inherited reference behavior and planned versus implemented Linux architecture. Avoid duplicating the investigation.
3. Reconcile engineering/CURRENT_WORK.md as a concise rolling checkpoint, recording the analysis status and remaining work without claiming owner acceptance or merge.

## Constraints

Original repository is read-only. No application code, deployment, hardware changes, dependency installation for the target, or final architectural decisions. If original source access is blocked, report it rather than substituting guesses. Do not expand into other assignments.

## Completion

Check documentation links and source references and report validation actually performed, limitations, files changed and open questions. Push a dedicated implementation branch to clonker-20000 and open a pull request against main containing the summary and validation results. Do not merge. Owner review is required.
