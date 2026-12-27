# 044 — Production code readability review

## Final disposition

The owner approved A1–A5 together, including the three comments originally
deferred. All five are implemented. B1 was not approved. No standalone
rename is warranted. C1, C2 and all remaining qualified source stay unchanged.

Compared all 16 production Python modules with merged main `daea84d`
after reconciling the checkpoint. Both versions parsed successfully.
For each module, class, function and async function, normalized only the
first statement’s string value when Python identified it as a docstring
with `ast.get_docstring`. Compared `ast.dump` without location attributes.
All 16 trees matched. All other string expressions and constants remained
in the comparison.

Direct inspection of all five production diff hunks confirmed only the
`Session.request` and `Controls` docstrings and three explanatory comments
changed. Tests, configuration and dependencies are unchanged. Docstring
metadata, string storage and source line numbers may differ. No regression
rerun, Pi deployment or live qualification was performed.

The original findings, suggested wording and priorities below document
the review before approval. Line references use the original baseline.

## Basis and limits

Read all 16 Linux production modules at `fa6de6e`. Locations below are
relative to [clonker/](../../clonker) at that revision. Checked the
[engineering guidance](../../AGENTS.md), [architecture](../../docs/ARCHITECTURE.md),
[application decisions](../decisions/APPLICATION_ARCHITECTURE.md) and the
[043 closeout](https://github.com/djacobson/clonker-20000/pull/49)
at `85ead46`, including its adapter guidance and owner evidence.
That merged documentation update has the same production tree.

Traced preparation through dispatch, then followed cancellation and
release back through each owner. In David’s rooms trial, three outstanding
commands overlapped a fourth exchange, a Sunroom Roku release after
selection moved to Den. That example explains why queue depth alone
cannot describe owner activity. The original [200 / UNCERTAIN](041_CANCELLATION.md)
also matters here. Its exact response boundary remains unknown even
after the [042 correction](042_CANCELLATION.md).

This is a static review. No execution, profiling, deployment, private
artifact inspection or new equipment qualification. Examples are proposed
wording only. “Improve now” means submit for explicit owner approval first.

## A — Presentation only

A1 and A2 change existing docstring text. They would change visible
`__doc__`, help output and potentially string storage. If identical runtime
metadata and allocation are required, leave the strings intact and keep
the clarification in engineering documentation. A3–A5 are ordinary comments
only. They add no executable steps, though inserted lines can shift traceback
and coverage locations.

### A1 — State the HTTP completion boundary

**Improve now. High qualification sensitivity.**
[net/http.py](../../clonker/net/http.py) lines 254–255, 292–315 and
323–366, with [device_router.py](../../clonker/device_router.py) lines 189–204.

The method summary implies that every post-send failure leaves delivery
uncertain. The writer can already have validated the full response and
exited the stream within budget. Cancellation still propagates, while the
router can classify that completed attempt by status. A parsed 200 alone
cannot do this. Make that distinction visible where callers look first.

Before

```python
"""Run once. Failure after send start leaves delivery uncertain."""
```

Proposed

```python
"""Run once. Cancellation propagates even after timely completion.

A possible send without a complete result leaves delivery uncertain.
Check this attempt's outcome before interpreting its status.
"""
```

Keep the writer's final deadline check, the synchronous cancellation
snapshot before retirement and the router's attempt identity check intact.
No change to awaits, status policy, retry behavior or connection lifetime.

### A2 — Describe the control observer’s subject

**Improve now. Medium qualification sensitivity.**
[controls/__init__.py](../../clonker/controls/__init__.py) lines 31–36,
53–63 and 172–186.

“Subject is the selected CustomAction (possibly None) for selection,
otherwise the action ID” overlooks the `room` phase and empty activation.
A future display or Test Remote author could treat an object as an ID.
Replace those two lines with wording such as

> For room and selection, subject is the selected CustomAction or None.
> Other phases carry an action ID or None for an empty recipe press.

Keep the ticket and observer restrictions. No callback signature, payload,
phase, invocation order or gesture scheduling change.

### A3 — Explain why cleanup protection starts before feedback

**Improve when naturally revisited. High qualification sensitivity.**
[actions.py](../../clonker/actions.py) lines 241–295 and 319–325.

`work.cleaning` becomes true well before the cleanup await. The name alone
can suggest moving the assignment closer to that call. A comment at line
254 would connect it to `cancel` and `_finish` across the intervening
history and feedback work.

```python
# Cancellation can still stop the recipe, but must now spare cleanup.
work.cleaning = True
```

This explains why accepted effects survive cancellation while a continuation
can be suppressed. Keep acceptance-based timing, feedback, cleanup and the
done callback in their current order. See [035](035_ACTION_DISPATCHER.md).

### A4 — Identify the production Roku volume path

**Improve when naturally revisited. High qualification sensitivity.**
[devices/roku.py](../../clonker/devices/roku.py) lines 45–66, 83–99,
172–211 and 220–243.

Readers meet the adaptive calculation before the constructor flags. The
default is only clear after following the literal path, first down and
extension. Add a short comment above the Adaptive decorator explaining
that managed volume uses fixed 100 ms idle braking by default, adaptive
varies extension timing and discrete sends individual keypresses. Both
alternatives are internal experiments.

This gives future adapter authors a starting point without moving the
reference calculation. Preserve the first accepted down timing, extension
cap, retry deadlines, flag defaults and conditional allocation. The
[038 adapter record](038_ROKU.md) and 043 trials support retaining the
alternatives pending physical encoder evaluation.

### A5 — Explain why routes are prepared in two passes

**Improve when naturally revisited. High qualification sensitivity.**
[device_router.py](../../clonker/device_router.py) lines 80–93 and 99–136.

The initial `None` entries in `_roku` can look redundant. Membership already
matters before an owner exists. A Generic HTTP command may be encountered
before the Roku command sharing its endpoint. Denon aliases likewise need
their receiver group before any route is built.

Add a comment above the device scan, for example
`# Discover aliases across all rooms before the first command chooses an owner.`
That makes traversal independence clear. Keep both passes, lazy owner
creation, snapshot retention and shared retirement checks exactly as written.
See [036](036_DEVICE_ROUTER.md).

## B — Potentially behavior-preserving source improvement

### B1 — Name the identity used by the router

**Improve when naturally revisited, subject to individual review. Low
sensitivity for spelling alone, high for recognition.**
[device_router.py](../../clonker/device_router.py) lines 43–52, 89–93
and 99–136.

`key` travels from a Fundamental Action mapping into recognition, where
a reader might mistake it for the native Roku key. Consider `action_id`
for that binding and the corresponding private parameter. This would
distinguish the configured action from `native` and make the recipe
sentinel `None` easier to follow.

A consistent rename should require no new calls, tasks, awaits or runtime
containers. It changes local names and signature metadata, may affect
interned names, inspection, keyword callers and test doubles, and requires
a caller review. Preserve evaluation order and the distinction between
literal steps and native gestures. No standalone rename pass warranted.

## C — Outside readability scope

| ID and location | Observation and apparent simplification | Execution implications and disposition |
|---|---|---|
| C1 · [actions.py](../../clonker/actions.py) 190–239, [dumb_queue.py](../../clonker/dumb_queue.py) 49–68 | A single precomputed list might make the nested eligibility scan look shorter. | It can allocate and retain operations, change when prediction and readiness are sampled, or let a later conflict bypass earlier busy work. Future steps reserve nothing. High sensitivity. Leave unchanged. |
| C2 · [devices/roku.py](../../clonker/devices/roku.py) 108–140 and 172–197, [controls/__init__.py](../../clonker/controls/__init__.py) 111–169 | Readiness and the locked check look repetitive. One check or a single dispatch task would be easier to trace. | A release can become due after selection. The shielded worker survives cancellation of a waiting reversal and can run without queue capacity. Combining these paths changes scheduling, ownership and release safety. High sensitivity. Leave unchanged. |

## Sections already clear

All 16 modules have the prescribed three-line header, blank line and a
purpose docstring. Keep the existing vertical grouping and small local
helpers. No general whitespace, section-heading or class-order pass.

| Source | What to retain |
|---|---|
| [net/tcp.py](../../clonker/net/tcp.py), [tcp_async.py](../../clonker/net/tcp_async.py), [tcp_native.py](../../clonker/net/tcp_native.py) | Session documents borrowed descriptors and read-before-write. Phase markers follow the service turn. Readiness keeps registration and disarming together, including partial failure. EVENT default and optional POLL share that contract. Native mode restoration explains its exceptional exits. Keep blocking options separate from the loop. See [022](022_TCP_READINESS_IMPLEMENTATION_QUALIFICATION.md). |
| [net/http.py](../../clonker/net/http.py) | Keep head validation, exchange, retirement and observation distinct. The explicit failed-close fence and separate cleanup evidence justify the length of request handling. |
| [devices/denon.py](../../clonker/devices/denon.py), [denon_async.py](../../clonker/devices/denon_async.py) | Good adapter references. Translation tables, CR framing, local write evidence and optional spacing are easy to find. The driver joins the idle reader before command service and leaves classification to the caller before finish. Preserve unpaced default and [031](031_DENON.md) pacing curve. |
| [devices/roku.py](../../clonker/devices/roku.py), [device_router.py](../../clonker/device_router.py) | Keep the separate button and volume records, explicit uncertainty handling and original-owner routing. Denon’s idle reader and Roku’s independent keyup worker teach different lifecycle contracts. No common adapter base needed. |
| [devices/device_types.py](../../clonker/devices/device_types.py), [config_json.py](../../clonker/config_json.py), [device_config.py](../../clonker/device_config.py) | Selector order and port hints are explicit. Command-kind blocks expose v5 exceptions. Canonical mutable editor data and frozen runtime commands serve distinct consumers. Keep validation and preparation separate. |
| [system/storage.py](../../clonker/system/storage.py), [net/wake_on_lan.py](../../clonker/net/wake_on_lan.py) | Candidate order and credential-safe rejection logging are visible in one loop. The short datagram path states the limit of local acceptance. |
| [dumb_queue.py](../../clonker/dumb_queue.py), [actions.py](../../clonker/actions.py), [controls/__init__.py](../../clonker/controls/__init__.py) | Identity, capacity and tail requeue are explicit. Keep the dispatch conflict comment and the separate eligibility and promotion callbacks. The intervening loop turn gives observed releases priority even after late wakeups. See [039](039_GESTURES.md). |

## Original priorities for owner review

1. Review A1 first, then A2, before new application callers rely on those summaries.
2. Save A3–A5 for work already touching those sections. B1 has the least benefit and needs separate approval.
3. Leave C1, C2 and the remaining source unchanged. No refactoring prerequisite for the [application roadmap](../decisions/CHAPTER_ROADMAP.md).
