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

Clonker 20000 is an extensible device-control platform for future commercial devices and protocols, including equipment David has yet to acquire. Its scope extends beyond porting Clonker 10000 to Linux.

## Networking library

Build shared mechanisms for Clonker adapters. Let measured equipment needs guide optimization without generalizing for hypothetical consumers. Keep lifecycle, framing, limits and delivery evidence in transports. Adapters choose retention, timing, eligibility and recovery policy.

- **Default** is the preferred implementation for normal production use.
- **Supported optional** capabilities are explicitly selected, documented, qualified and maintained, even without an active production consumer.
- **Experimental** code investigates behavior without committing to a supported interface.

Evaluate optional support by demonstrated functionality, plausible future usefulness, complexity and maintenance cost. Ownership of a matching device is unnecessary. Keep default paths clean and independent. Prefer localized extensions, composition or simple subclasses over pervasive branches. Avoid speculative frameworks, unnecessary dependencies and duplicate transports.

Expose bounded routine evidence and meaningful failure context independently of Flight Recorder. Enable expensive tracing selectively and avoid excessive logging. Optional capabilities need no configuration editor exposure.

Follow [HTTP ownership and scope](engineering/decisions/APPLICATION_ARCHITECTURE.md#http-ownership-and-scope). Favor practical integrity checks and explicit endpoint ownership. Compare constrained pools and evaluate browser serving independently. Share lifecycle mechanisms, keep policy in adapters and preserve original cleanup targets across room changes. Reuse healthy connections until ordinary idle expiry. Keep experimental pipelining limited to fixed, bounded batches.

Every new default or supported optional networking capability must include concise public API documentation and practical, validated usage examples in the [Networking Library API Guide](docs/NETWORKING_API.md), even without an active production consumer. Update the guide whenever supported interfaces or behavioral contracts change. Keep experimental interfaces in engineering records until promoted. Keep local responsibilities and behavioral contracts in production module docstrings.

## Device adapters as engineering references

Write lean, reliable production adapters that future adapter authors can
read as worked examples. Code can document the engineering. Keep it simple
(KISS) and follow the Python readability guidance below.

Retain useful equipment experiments when compact, clearly named, isolated
in the adapter and negligible in cost when disabled. Internal flags can
select alternatives without adding production editor settings. An adapter
may use neutral queue timing metadata. Keep the equipment behavior there.

Once a production algorithm is qualified and selected, continue ordinary
correctness regression. Revisit comparisons only when equipment,
requirements or engineering objectives change.

## Python readability

Keep efficient, idiomatic Linux Python. Borrow modest visual organization
from Clonker 10000 where useful — brief section comments, selective space
around complex decisions and vertical groups of related constants or
declarations. Explain non-obvious intent briefly. Add no runtime work,
abstractions, allocations, calls or control-flow changes solely for
readability. Formatting alone must preserve executable semantics. Apply
to new or substantively changed code without a repository-wide reformat.

## Production Python headers

Start each production module with these three comments, substituting its repository-relative path, then a blank line and a meaningful module docstring covering purpose, responsibilities, boundaries and important contracts.

```python
# The Clonker 20000
# clonker/net/tcp.py
# Clonker Designed by David Jacobson
```

Keep chapter and assignment references in engineering records. Git tracks development history.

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

Review applicable [deferred enhancements](engineering/DEFERRED_ENHANCEMENTS.md) when beginning subsystem work. Iterate between consumer requirements and underlying mechanisms. Within owner authorization, justify localized refinements with evidence and regression tests. Obtain approval for public contract changes, execution-model changes or broad refactoring.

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

## Validation boundaries

Validate at the earliest boundary with sufficient information. Validate static configuration once per revision and prepare reusable commands where practical. Keep public contract checks in reusable libraries. Check dynamic conditions where they can be evaluated correctly. Avoid redundant parsing, elaborate validation frameworks and premature optimization.

## Testing and Evidence

Match test granularity to purpose. Exploration establishes contracts. Favor small, adjustable, independently runnable scripts for exploration and debugging, with selectable cases or menus for comparisons. Qualification verifies established contracts. Prefer consolidated automated qualification and regression suites with individual results, useful summaries and access to detailed diagnostics. Reuse scenarios where practical without adding unnecessary infrastructure.

Qualify generic transports and adapters independently before mixed workloads and application integration. Require equipment interaction only for meaningful evidence or necessary safety confirmation.


- Distinguish verified findings, observations, hypotheses and planned work.
- Never claim physical hardware tests have passed without actual evidence.
- Before presenting an interactive equipment test command, list the exact confirmation tokens in prompt order and the response deadline for each.
- Preserve reproducible tests and significant failure signatures.
- Prefer controlled experiments that isolate variables.
- Test recovery behavior as well as successful operation.
- Report unexpected findings and unresolved issues.
- Do not mistake correlation for demonstrated causation.

## Documentation Policy

Documentation supports engineering, not administrative overhead. Separate two primary purposes; both humans and AI collaborators may read either area.

**Human-oriented reference — `docs/`**

- `README.md` introduces the project; `AGENTS.md` governs engineering collaboration.
- `docs/ARCHITECTURE.md`: current system design and responsibilities.
- `docs/PLATFORM.md`: operating system and platform.
- `docs/HARDWARE.md`: physical design, parts, wiring and power.
- `docs/PROTOCOLS.md`: device-specific protocol reference.
- `docs/DEVELOPMENT.md`: development, testing and deployment workflow.
- `docs/HISTORY.md`: short record of major milestones, not a routine changelog.

These documents should describe what is true now, clearly distinguish implemented, verified and planned work, and replace obsolete descriptions. Do not append chapter-by-chapter progress or experiment diaries. An experiment that does not change the system's established understanding normally does not require a reference-document update.

**Engineering work and continuity — `engineering/`**

- `engineering/CURRENT_WORK.md`: rolling checkpoint for ChatGPT and Codex, approximately 100 lines or fewer when practical.
- `engineering/decisions/`: important engineering decisions and rationale, including alternatives and relevant tradeoffs.
- `engineering/investigations/`: controlled experiments, significant evidence, active hypotheses and unresolved issues.
- `engineering/assignments/`: authorized implementation work orders and approved specifications.

Replace superseded checkpoint content; do not append a diary. Link to relevant source, commits, decisions and investigations rather than duplicating technical material. Distinguish committed, deployed, simulated and physically tested states. Preserve substantial experimental evidence in the relevant investigation or reproducible tests, not in every document. Create decision and investigation records only when justified. Use Git history for routine changes; completed assignment files can be retired with authorization.

ChatGPT is responsible for maintaining collaborative engineering continuity as part of the agreed work, including recognizing stale checkpoints and proposing updates. Start a new chapter or substantial assignment by reading AGENTS.md, engineering/CURRENT_WORK.md and only the relevant supporting material. Before closing a chapter or completing significant work, reconcile the rolling checkpoint and any affected authoritative reference.

For direct repository updates, obtain the owner's authorization or remain within explicitly authorized standing scope. Small, factual continuity or editorial updates can be performed directly through GitHub when authorized; use Codex for substantial, cross-file or implementation work. The owner need not manually maintain AI context. Neither an engineering discussion nor a checkpoint update authorizes architectural changes, deployment or application implementation.

Maintain one authoritative location per subject. Avoid duplicating the same facts and rationale in multiple documents.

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

When explicitly authorized by an assignment, push the completed implementation branch to GitHub and open a pull request against main with the summary, validation results and limitations in its description. Do not merge; the owner reviews and authorizes the merge separately. A pull request or repository report is the communication bridge between Codex and ChatGPT; do not require the owner to copy long results between conversations.

## Final Principle

Automate the administrative burden, not the enjoyment of engineering.

The Clonker is both a working engineering project and an enjoyable hobby.

The marketing department remains disbanded.

## Historical engineering knowledge transfer

Before designing each Linux subsystem, review the corresponding Clonker 10000 production modules, standalone tests, experimental results and engineering history. Apply this to networking, controls, display, dispatching, configuration, diagnostics and other subsystems.

Distinguish established hardware and device behavior, proven design decisions, rejected approaches and platform-specific workarounds. Record only the relevant findings and source pointers incrementally. Keep the original repository as the historical archive.

Avoid repeating settled investigations without a specific engineering reason. Focus experiments on Linux APIs, libraries, implementation differences and unanswered questions. Run representative regressions for behavior worth preserving and retain useful new standalone tests for later qualification.
