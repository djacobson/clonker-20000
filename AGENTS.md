# Clonker 20000 — Engineering Instructions

## Project Identity

The Clonker 20000 is a personal, experimental home theater remote control project designed by David Jacobson.

It is the Linux-based successor to the Clonker 10000:

https://github.com/djacobson/clonker-10000

The original project is a successful CircuitPython-based implementation, not a failed design.

The transition to Linux provides mature networking infrastructure, greater computing resources and room for future capabilities. It does not imply that the original application architecture was inherently too complex for a microcontroller.

**Less sleek. More CLONK. Bigger brain.**

## Engineering Philosophy

- Favor simplicity, readability, reliability and serviceability.
- Preserve the successful design principles of the Clonker 10000.
- Encapsulate manufacturer-specific protocol complexity within device adapters.
- Prefer mature standard libraries and established operating system facilities over custom infrastructure.
- Introduce abstractions only when they solve demonstrated problems.
- Avoid speculative features and premature optimization.
- Treat the controller as a replaceable brain within the physical remote.
- Preserve the project's established terminology, personality and humor.

## Engineering Collaboration

David is the project owner and final engineering decision maker.

ChatGPT is the primary collaborative environment for architectural discussions, research, experiment planning and interpretation of hardware test results.

Codex assists with repository analysis, implementation, automated testing and documentation maintenance.

David may choose to implement code manually. Do not assume that every engineering discussion constitutes authorization to modify files.

For substantial changes:

- Explain the proposed approach and affected components.
- Identify assumptions, tradeoffs and risks.
- Obtain approval before departing from established design decisions.
- Make changes reviewable and understandable.
- Do not silently expand the scope of an assignment.

## Development Strategy

Develop the system incrementally:

1. Establish and validate the Linux platform.
2. Validate individual networking mechanisms.
3. Develop and test device adapters independently.
4. Perform combined-device and transport stress tests.
5. Establish the application core.
6. Integrate simulated physical controls.
7. Integrate actual physical controls.
8. Validate production operation and battery performance.

Do not wholesale migrate the CircuitPython implementation.

Transfer proven behavior, protocol knowledge and architectural principles selectively.

Reevaluate platform-specific workarounds before introducing them into Linux.

## Architecture

Preserve the conceptual separation between:

- Physical and simulated controls.
- Generic action dispatch.
- Room and device configuration.
- Command scheduling.
- Device-specific adapters.
- Network transport mechanisms.
- Diagnostics and management interfaces.

Retain the Dumb Queue terminology where appropriate.

The controls should express intent without needing to understand device-specific protocols.

Track commanded behavior separately from verified equipment state.

## Testing and Evidence

- Distinguish verified findings, observations, hypotheses and planned work.
- Never claim physical hardware tests have passed without actual evidence.
- Preserve reproducible tests and significant failure signatures.
- Prefer controlled experiments that isolate variables.
- Test recovery behavior as well as successful operation.
- Report unexpected findings and unresolved issues.
- Do not mistake correlation for demonstrated causation.

## Documentation Policy

Documentation exists to explain the system, preserve important engineering knowledge and support efficient development.

It must not become an administrative burden.

Maintain one authoritative location for each technical subject.

- README.md: Public project identity.
- AGENTS.md: Permanent engineering instructions.
- docs/ARCHITECTURE.md: Current architecture.
- docs/PLATFORM.md: Operating system and platform.
- docs/HARDWARE.md: Physical design and components.
- docs/PROTOCOLS.md: Device-specific protocol knowledge.
- docs/DEVELOPMENT.md: Development, testing and deployment.
- docs/CURRENT_WORK.md: Concise rolling engineering checkpoint.
- docs/HISTORY.md: Significant engineering milestones.

Keep CURRENT_WORK.md approximately 100 lines or fewer when practical.

Replace superseded checkpoint information rather than accumulating narrative.

Use Git history for routine change history.

Avoid repeating the same technical explanation in multiple documents.

When authorized, perform necessary documentation updates directly and present them for review.

## Repository and Deployment

GitHub is the authoritative shared engineering record.

Working Copy on iPad is the primary manual editing and Git environment.

SSH is the preferred development and deployment interface to the Raspberry Pi.

Keep runtime credentials, private configuration, SSH keys and sensitive diagnostic data outside the public repository.

Do not modify live equipment, deploy software, merge pull requests or perform destructive operations without appropriate authorization.

## Assignment Completion

For completed assignments, report:

- What changed.
- Why it changed.
- Files affected.
- Tests actually performed.
- Assumptions and limitations.
- Remaining issues or recommended next steps.

Keep summaries concise.

Store substantial engineering reports in repository files when explicitly requested rather than producing enormous conversational summaries.

## Final Principle

Automate the administrative burden, not the enjoyment of engineering.

The Clonker is both a working engineering project and an enjoyable hobby.

The marketing department remains disbanded.
