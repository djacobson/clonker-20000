# Assignment 005 — Physical Hardware Reuse Inventory

Status: Ready for owner initiation in Codex; source analysis and documentation only.

## Objective

Inventory the physical Clonker 10000 design and identify potential reuse and required adaptations when replacing its Pico 2 W controller with Raspberry Pi Zero 2 W. Read AGENTS.md, engineering/CURRENT_WORK.md, docs/HARDWARE.md, the controller platform decision, and the relevant merged investigations. Examine original hardware reference, parts list, photographs/diagrams as relevant and available, firmware pin mappings and driver/control source at the same pinned snapshot dfeb9114b4d0e1e8fae5af1aeead9e4e6e39fcfb. Identify any other revisions used.

## Scope

- Inventory actual documented enclosure, faceplate, mounting, controls, rotary encoders, switches, guarded power, navigation/playback buttons, room selector, OLED, wiring/connectors and battery/power components; capture exact documented part numbers and identify uncertain variants. Distinguish original documented build, owner-reported facts, source-confirmed configuration, candidate reuse and unknown physical details.
- Extract original GPIO assignment and signal inventory from firmware, including direction, active polarity, pull requirements, debouncing/encoder interpretation, switch positions, I2C bus/controller/address, storage/mode switch semantics, and any reserved or shared signals. Distinguish GPIO numbering from physical header numbering. Reconcile source/document discrepancies. Count independent required signals and identify potential new-platform constraints; do not select final pins or issue wiring instructions.
- Identify likely interface compatibility questions for the Zero 2 W: voltage levels, limits, boot defaults, pulls, I2C, access to connectors and microSD, board/header orientation, mechanical clearance, grounding, current supply and transient capacity, charger/boost behavior, startup, safe OS shutdown, abrupt power loss/storage integrity and battery runtime. Use authoritative manufacturer reference for any electrical/specification claims that can be checked and cite version/model/source. If access or exact part identity is missing, label it unverified. Do not assume that a component can be connected safely from nominal voltage or current alone.
- Classify each item as likely direct reuse (subject to verification), adaptation needed, replace candidate, or unknown. Identify physical inspection/measurement needed, risks and staged validation steps. Preserve the owner's working first-generation remote; initially validate the new board independently and do not recommend irreversible modification before owner approval.
- Propose a staged hardware bring-up checklist, after Linux platform and standalone network validation: simulated controls, independent physical component trials on the bench, power/shutdown testing and eventual integrated operation. Include needed owner measurements or photographs without inventing results. No hardware changes, final GPIO mapping, electrical design, purchases, wiring, code implementation or live tests in this assignment.

## Deliverables

1. engineering/investigations/005_HARDWARE_REUSE.md: source-grounded component and signal inventory, compatibility classification, unresolved facts, validation sequence, references to exact source paths/line ranges and relevant manufacturer sources when available.
2. docs/HARDWARE.md: concise current human-readable first-generation reference and planned second-generation integration, clearly distinguish unverified candidates and unknowns; link to detailed investigation rather than duplicating it.
3. engineering/CURRENT_WORK.md: concise rolling checkpoint with analysis status, remaining hardware/first-boot steps and planned chapter closeout; distinguish owner-reported preparation from verified Linux operation. Do not claim merge or owner acceptance.

## Constraints and completion

Original repository read-only. Respect private settings and sensitive data. No deployment or modification of hardware, firmware, Linux app code, OS setup, or dependencies. No electrical safety, compatibility, physical fit or battery-runtime claim without supporting evidence; actual integration must be separately authorized and validated. Identify source access gaps rather than guessing. Check references and links, report actual validation, limitations, files changed and next steps. Push a dedicated branch and open a pull request against main. Do not merge.
