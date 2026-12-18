# Assignment 002 — Establish the documentation architecture

**Chapter:** 1 — Same Monster. Bigger Brain.  
**Approved scope:** David approved the two-tier documentation structure and division of responsibilities on 2026-12-17.  
**Target:** `djacobson/clonker-20000`, based on current `main`.  
**Purpose:** Establish the documentation framework, not migrate application code or undertake a detailed audit of the original repository yet.

## Implementation instructions

Read `AGENTS.md` first. Read the current `README.md`, including its two recently added board photo tables. Preserve the README's personality, original photographs, capability descriptions and other sections. Only revise its Documentation section.

Create the files below using the supplied initial content. Keep them brief. The supplied prose is a baseline; minor wording/format/link refinements are acceptable if they do not change engineering decisions or invent technical evidence.

Do not copy or port application code, deploy anything, modify live equipment, or change the Clonker 10000 repository. Do not undertake wholesale documentation migration. A subsequent assignment will retrieve and analyze specific first-generation engineering knowledge. Keep private runtime configuration, credentials, keys and private diagnostic data out of the public repository.

## Authorized paths

- `AGENTS.md` — update the documentation policy and completion workflow as specified below.
- `README.md` — modify only Documentation section.
- `docs/ARCHITECTURE.md`, `docs/PLATFORM.md`, `docs/HARDWARE.md`, `docs/PROTOCOLS.md`, `docs/DEVELOPMENT.md`, `docs/HISTORY.md`.
- `engineering/CURRENT_WORK.md`, `engineering/decisions/CONTROLLER_PLATFORM.md`, `engineering/investigations/.gitkeep` (empty file to establish the directory in Git).
- Retain existing `engineering/assignments/` files unchanged, including Assignment 001 and this assignment. An authorized cleanup can remove completed assignments later; Git preserves their history.

No other files may be changed.

## Required AGENTS.md changes

Replace the existing **Documentation Policy** section with the following policy (maintain the other engineering instructions):

### Documentation Policy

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

### Assignment completion refinement

In the existing Assignment Completion section, add: When explicitly authorized by an assignment, push the completed implementation branch to GitHub and open a pull request against main with the summary, validation results and limitations in its description. Do not merge; the owner reviews and authorizes the merge separately. A pull request or repository report is the communication bridge between Codex and ChatGPT; do not require the owner to copy long results between conversations.

## Required README Documentation section

Replace the existing Documentation section with the following (keep the next section and divider intact):

```markdown
## Documentation

The second generation separates concise engineering reference material from active engineering work and continuity.

### Engineering reference

| Document | Purpose |
|---|---|
| [AGENTS.md](AGENTS.md) | Permanent engineering instructions |
| [Architecture](docs/ARCHITECTURE.md) | System design and boundaries |
| [Platform](docs/PLATFORM.md) | Operating system and development platform |
| [Hardware](docs/HARDWARE.md) | Physical design, components, wiring and power |
| [Protocols](docs/PROTOCOLS.md) | Device-specific protocol knowledge |
| [Development](docs/DEVELOPMENT.md) | Development, testing and deployment |
| [History](docs/HISTORY.md) | Significant engineering milestones |

### Engineering work and continuity

| Location | Purpose |
|---|---|
| [Current Work](engineering/CURRENT_WORK.md) | Concise rolling engineering checkpoint |
| [Decisions](engineering/decisions/) | Significant engineering decisions and rationale |
| [Investigations](engineering/investigations/) | Experimental evidence and unresolved issues |
| [Assignments](engineering/assignments/) | Authorized implementation work orders |

Human-oriented reference documents describe the system as it stands, not a diary of its development. Active work and AI collaboration context have their own home. Routine change history belongs in Git. Technical knowledge should have one authoritative home. The original project's extensive documentation remains available in the [Clonker 10000 repository](https://github.com/djacobson/clonker-10000).

This is a personal, experimental maker project, not a finished commercial product. The technical documents distinguish implemented features, experimental findings and planned work.
```

## Initial document bodies

Use the content in the following fenced blocks for each path. Do not add boilerplate about every future experiment or duplicate lengthy historical details. This is the initial documentation baseline, with human-oriented documents intentionally short.

### docs/ARCHITECTURE.md

````markdown
# Architecture

**Status:** Conceptual architecture; no Linux application has yet been implemented.

The Clonker 20000 inherits the first generation's separation of physical controls, generic intent, scheduling, device behavior and networking.

```text
Physical controls / simulated controls
                |
          Action dispatcher <--- Room / device configuration
                |
            Dumb Queue
                |
          Device adapters
                |
        Shared network facilities
                |
          Linux networking
                |
          Home theater equipment
```

This is a conceptual model, not a commitment to a particular Python concurrency or transport implementation.

- Inputs express generic intent, independent of equipment protocols.
- Configuration selects the active room and device destinations.
- Scheduling coordinates command execution, waits and recovery.
- Adapters own manufacturer-specific behavior and connection management.
- Track commanded behavior separately from verified equipment state.
- Prefer mature libraries and operating system facilities. Reevaluate CircuitPython-specific workarounds before transferring them.

The original [Clonker 10000 architecture](https://github.com/djacobson/clonker-10000/blob/main/docs/ARCHITECTURE.md) is the engineering reference. Linux execution model, configuration schema and diagnostic implementation remain open.
````

### docs/PLATFORM.md

```markdown
# Platform

**Status:** Selected, not yet validated on physical hardware.

- Controller: Raspberry Pi Zero 2 W.
- Operating system: Linux; distribution, image and exact version to be confirmed.
- Application environment: Python on Linux (planned; version and dependencies TBD).
- Preferred device access: SSH.
- Networking: use Linux facilities and established libraries where practical.

See the [official board specifications](https://www.raspberrypi.com/products/raspberry-pi-zero-2-w/).

Platform validation will establish boot, network connectivity, SSH, software baseline, GPIO access and power/shutdown behavior. Record actual installed versions and verified setup procedures here as they are established. Battery runtime, startup time and network reliability have not yet been measured.
```

### docs/HARDWARE.md

```markdown
# Hardware

**Status:** Second-generation hardware integration planned.

The Clonker 10000 is a working rechargeable, tactile remote, with aluminum faceplate, room selector, guarded power control, two rotary encoders, navigation and playback controls, OLED, and mode switches.

The new controller is a Raspberry Pi Zero 2 W. The existing enclosure, controls and power system are potential reuse candidates, not validated Linux hardware.

Before integration, verify:

- Controller fit, mounting and access to microSD and ports.
- GPIO assignments and electrical compatibility.
- Encoder and switch input behavior and OLED interface.
- Power supply capacity, charging, shutdown and battery runtime.

The original [Hardware Design](https://github.com/djacobson/clonker-10000/blob/main/docs/HARDWARE_DESIGN.md) and [Parts List](https://github.com/djacobson/clonker-10000/blob/main/docs/HARDWARE_PARTS_LIST.md) describe the first-generation build. The 1.8-pound fully loaded measurement belongs to the Clonker 10000.
```

### docs/PROTOCOLS.md

```markdown
# Protocols

**Status:** First-generation protocol inventory; no Linux adapters are implemented or validated yet.

| Equipment / mechanism | First-generation reference | Second generation |
|---|---|---|
| Roku | ECP over HTTP; native held keys | Planned |
| Denon | Persistent TCP; discrete volume commands | Planned |
| LG webOS | Authenticated SSAP and pointer WebSocket control; assisted pairing | Planned |
| LG encrypted WebSocket (WSS) | Implemented, intermittent failure unresolved | Priority validation |
| Generic HTTP | Configurable GET and POST | Planned |
| Wake-on-LAN | UDP magic packets | Planned |
| Apple TV / Amazon Fire TV | Future possibilities | Future possibilities |

Device protocol behavior and recovery semantics will be extracted from the original source and confirmed through controlled Linux tests. No compatibility claim for a Linux adapter is established by the first-generation results.

The original [Firmware & Network reference](https://github.com/djacobson/clonker-10000/blob/main/docs/FIRMWARE_NETWORK.md) and [Device Adapter Design](https://github.com/djacobson/clonker-10000/blob/main/docs/DEVICE_ADAPTER_DESIGN.md) are starting references. Record established mechanism-specific details here; experimental evidence belongs in engineering/investigations.
```

### docs/DEVELOPMENT.md

```markdown
# Development

GitHub is the shared authoritative engineering record. David is the project owner and final engineering decision maker.

- ChatGPT: collaborative design, research, experiment planning, interpretation and continuity.
- Codex: authorized repository analysis, implementation, testing and documentation maintenance.
- Working Copy on iPad: manual editing, committing, pushing and pulling.
- SSH: preferred development/deployment interface to physical Linux hardware.

## Workflow

1. Read AGENTS.md and engineering/CURRENT_WORK.md.
2. Agree on the design, scope and validation strategy.
3. Make a small authorized direct edit, implement manually, or submit an approved assignment from engineering/assignments to Codex.
4. For substantial authorized Codex assignments, open a PR with validation results for review; only David authorizes merging.
5. Review the result together, merge approved changes, and pull main in Working Copy.
6. Perform physical tests when appropriate; record actual evidence and update the rolling checkpoint and only affected reference material.

Avoid transferring long reports manually between chats. Use GitHub files and PR descriptions as the communication bridge. Distinguish repository verification, local automated checks and actual physical hardware testing.

No Linux deployment or test commands have yet been established. Add verified setup and test instructions here when available.
```

### docs/HISTORY.md

```markdown
# History

Significant milestones only. Routine changes are recorded in Git.

- **December 2026 — First generation established:** The Clonker 10000 is preserved as a working CircuitPython implementation and engineering reference. Intermittent encrypted WebSocket unreliability remains unresolved.
- **December 17, 2026 — Second generation begins:** Raspberry Pi Zero 2 W / Linux selected; new repository, engineering instructions, README and AI-assisted development workflow established.
- **Chapter 1 — Documentation architecture:** Concise system reference separated from active engineering work and AI continuity.
```

### engineering/CURRENT_WORK.md

```markdown
# Current Work

**Chapter:** 1 — Same Monster. Bigger Brain.
**Current objective:** Establish project documentation and prepare selective engineering knowledge transfer.

## Verified baseline

- New repository: djacobson/clonker-20000; original reference: djacobson/clonker-10000.
- AGENTS.md is established. Assignment 001 README redesign merged as PR #2; original image assets verified. Temporary board photos added directly afterward.
- End-to-end GitHub handoff, Codex branch/PR creation, ChatGPT review and owner merge workflow exercised successfully.
- Raspberry Pi Zero 2 W and supporting hardware ordered, as reported by David; no Linux physical baseline or app implementation yet.
- Two-tier documentation framework established: docs/ for current human-readable reference, engineering/ for checkpoint, decisions, investigations and assignments.

## Decisions and constraints

- Preserve the successful first generation; selectively transfer architecture, behavior and protocol knowledge.
- Establish and validate Linux before developing application code.
- Favor mature networking facilities; reevaluate platform-specific workarounds.
- Human reference stays concise. This checkpoint is replaced as work changes, ideally within about 100 lines.
- ChatGPT guides the workflow and manages continuity; Codex handles substantial authorized changes; David approves engineering decisions and merges.

## Outstanding issues

- Original CircuitPython WSS Gremlin remains unresolved. Linux behavior is untested.
- Distribution, software baseline, GPIO mapping, enclosure reuse, power, startup and shutdown behavior are not validated.
- David's own side-by-side board photographs are pending.

## Next steps

After the documentation framework is merged and Working Copy is synchronized:

1. Plan targeted engineering knowledge transfer from the original repository; decide which documented protocol and architecture facts are relevant to the Linux platform.
2. Establish and validate the Linux platform when the hardware arrives.
3. Prioritize standalone LG WSS experiments before application integration.

## References

- [Engineering instructions](../AGENTS.md)
- [Architecture](../docs/ARCHITECTURE.md)
- [Platform](../docs/PLATFORM.md)
- [Protocols](../docs/PROTOCOLS.md)
- [Controller platform decision](decisions/CONTROLLER_PLATFORM.md)
- [Original repository](https://github.com/djacobson/clonker-10000)
```

### engineering/decisions/CONTROLLER_PLATFORM.md

```markdown
# Controller platform decision

**Status:** Accepted — December 2026. Design validation pending.

## Decision

Develop the Clonker 20000 on a Raspberry Pi Zero 2 W running Linux. Preserve the Clonker 10000 Pico 2 W / CircuitPython implementation as a working project and engineering reference. Replace the brain, not necessarily the body.

## Rationale

The original architecture proved useful in real daily remote operation. Complex manufacturer-specific network interfaces, especially encrypted WebSockets, motivate access to mature networking infrastructure and greater resources. The original intermittent WSS failure remains unresolved; Linux is a proposed alternative, not a demonstrated fix.

Continuing to improve CircuitPython remains a valid option for the first-generation project. The separate Linux generation allows experimentation without replacing that implementation.

## Tradeoffs and follow-up

Validate Linux networking and recovery independently, especially LG WSS, before building the application core. Reevaluate boot time, controlled shutdown, power consumption, physical GPIO and enclosure integration. Transfer behavior selectively, and avoid blindly importing microcontroller-specific infrastructure.
```

## Checks and PR

1. Start from current main; do not overwrite the latest board photo edits in README.
2. Check all newly introduced relative documentation links and existing README photo references. Confirm no stale `docs/CURRENT_WORK.md` references in the new README/AGENTS; check new checkpoint is at most 100 lines.
3. Review each document for concise scope, correct evidence qualifiers, duplicate narrative and absence of secrets. Confirm no application code and no changes outside the authorized path list.
4. Run `git diff --check` and other appropriate Markdown/link checks; report exactly what was performed and any limitations. No hardware tests are authorized or claimed.
5. Commit the changes on a feature branch, push that branch to GitHub and **create a pull request targeting main**. Include summary, scope, validation results and limitations in the PR description. Do not merge. Report its URL and status.

The marketing department remains disbanded.
