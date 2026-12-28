# Production Test Remote

Fetched main at 88b22e67cc0b25724532f9500c1b030ebf14dafd, merge of #54.
Reviewed the [original firmware](https://github.com/djacobson/clonker-10000/tree/c908b67f390159556c0a7476a84d5857f9ce0511/firmware/clonker)
including www/remote.html, net/web.py and actions.py against the 048 port.

## What a click means

The original fills room slots in selector order, skips absent rooms,
shows 14 single-click Fundamental Actions and rebuilds the named recipe
chooser per room. Selection alone does nothing. Run requires a choice.
Keep the same CSS, controls, Last action region and link back to the editor.
The editor warns about live control of saved assignments and retains its
draft navigation protection. No hold, rotary or pairing emulation.

The original parser expected two ordered ASCII parameters. It computed
configured even for blank work and could enqueue it. Linux accepts either
parameter order and keeps the production blank and incomplete-action rules.
The original busy flag serialized clicks through JSON feedback. There was
no action pacing timer to preserve. Keep one request in flight per page,
including disabling room changes until reply, with no delay afterward.
Clicks during that window are ignored. Keep the [048 Linux accommodations](048_ADMINISTRATIVE_HTTP.md)
in place of CircuitPython clock sequencing, retry loops and paced serving.

The [wire contract](../../docs/NETWORKING_API.md#test-remote) requires
one X-Clonker-Revision with the eight lowercase hex digits loaded alongside
rooms. GET has 10 seconds, action POST three seconds through JSON. Reject
redirects. Show room, action, outstanding depth and admission feedback.
200 queued is a ticket, 200 noop means no ticket, 400 covers bad input or
unavailable recipes, 429 rejects overflow. 409 stale and 503 unavailable
lock the controls pending reload. Lost or malformed replies also lock
them with an unknown outcome warning. Check equipment before acting again.
No automatic POST retry, completion polling or equipment confirmation.
A closed listener can look like any network failure.

## Ownership

The [visit](../../clonker/admin_web.py) retains peer, Host, Origin, request
limits and current visit checks. The action branch never suspends between
those checks, choosing the published graph, checking revision and calling
`dispatcher.submit(action_id, room_id=room_id)`. Count parameters as well
as checking names. Tests exposed that the installed multidict keys view
can collapse repeated names. Reject bodies including chunked framing.

A claimed save blocks Remote even during the initial disk check, as with
GET verification. This can briefly reject a click during an unchanged
save. Ordinary controls and accepted work continue under existing policy.
Changed replacement gates both sources and retains application retirement,
publication and identity. RUN immediately invalidates the visit. Already
admitted work remains with the graph across mode changes. Shutdown retains
normal cancellation. Old sockets retire. A new connection in a later
CONFIG visit can use the same content revision. The FNV token has collision
risk and carries no visit identity. No new credentials or identity scheme.

Each tab supplies its own destination. The original room, prepared commands,
step ordering and wait policy stay with Dispatcher. Aliases share existing
router ownership and serialization. Prediction remains scoped to room,
device slot and action. Both sources see the same history there, including
accepted volume resetting mute direction. No cross-room prediction merge.
A configured toggle may have one blank direction. Busy toggles may resolve
only after earlier work. Deferred LG work may get a ticket and subsequently
fail with NotImplementedError. The page labels LG unavailable. Inspect
Dispatcher.last_failure and existing application identity for investigation.
Generic pairing remains unavailable.

Imported v5 can give a recipe a Fundamental ID. Dispatcher resolves the
Fundamental first and cannot distinguish the caller's intent. The chooser
marks this recipe unavailable and disables Run. A future codec restriction
would require compatibility review. No execution change requested.

## Cloud qualification

CPython 3.12.14, disposable files, synthetic credentials and loopback only.
The sandbox denied socket operations on the initial regression attempt.
Reran with local socket access. See [047 commands](047_CONFIGURATION_PERSISTENCE.md)
and [048 browser setup](048_ADMINISTRATIVE_HTTP.md). Run from repository root
with HISTORICAL_WWW pointing to the original firmware/clonker/www above.

```sh
python -B -W error::ResourceWarning -m unittest -v engineering.probes.qualify_048
python -B -W error::ResourceWarning -m unittest -v engineering.probes.qualify_049
python -B -m engineering.probes.browser_048 "$HISTORICAL_WWW"
python -B -m unittest -v engineering.probes.browser_049
```

| Suite | Passed | Seconds |
|---|---:|---:|
| Regression | 297/297 | 177.806 |
| Lifecycle | 32/32 | 2.436 |
| Persistence and identity | 35/35 | 5.321 |
| Administrative HTTP | 18/18 | 7.884 |
| [Remote](../probes/qualify_049.py) | 8/8 | 0.352 |

Real server and graph, ephemeral Denon port, controlled Roku replies and
a one-ticket capacity for overload. Checked MUON, MUOFF, MUON, MVDOWN,
MUON, MVUP and MSQUICK1 with CR on one connection. Verified POST paths
for Up, Play and Home, persistent reuse, blocked alias ordering, independent
volume, captured recipe steps, invalid requests, early and late save gates,
activation sequence, RUN at admission, partial keepalive retirement, CONFIG
re-entry and shutdown during accepted work. Initial fixture assumptions
were corrected for room two's Roku volume mapping and v5's prohibition on
blank recipe commands. An absent endpoint exercises incomplete recipes.

Chromium 156.0.8078.79 passed the editor and [Remote](../probes/browser_049.py)
probes. Editor navigation uses a blank room. Compared all 14 button rectangles
at 820×1180 with the original, all equal. Exercised independent pages,
blank, conflicting and valid selections, recipe execution, three successive
clicks, full queue, changed revision, reload, editor return and listener
exit. Dropped and stalled real replies each produced one POST and one
Home command. The collision test selects by label after an initial index
selected an existing recipe. No claim of full visual parity or touch testing.

## PR #55 review revisions

Dispatcher returns None for a local no-op without specifying whether a
command, endpoint or toggle direction was blank. Report “No operation.
Nothing queued for this action.” Keep configured unchanged. [DE-005](../DEFERRED_ENHANCEMENTS.md#de-005--custom-action-ids-that-match-fundamental-actions)
defers editor and codec compatibility decisions for colliding IDs.

The page checks HTTP 200, a true ok flag, queued or noop, the submitted
room and action, and response metadata before displaying admission.
A ticket requires a configured action and positive outstanding depth in
the synchronous snapshot. A noop may have either configured value and
other work outstanding. Inconsistent replies use the existing unknown
outcome lock until reload. The three-second deadline remains provisional.

Cloud rerun passed 390/390 using the same commands. Regression 297/297
(178.159 s), lifecycle 32/32 (2.433 s), persistence and identity 35/35
(5.636 s), HTTP 18/18 (7.971 s) and Remote 8/8 (0.345 s). Both Chromium
156.0.8078.79 probes passed. The Remote probe altered nine real HTTP 200
replies after admission, covering truncated JSON, malformed or conflicting
fields, unknown status and wrong room or action. Each case showed unknown
admission, disabled controls until reload and exactly one POST and one
loopback Home command. Earlier qualification limits still apply.

## Proposed 050 acceptance, pending separate authorization

1. Retain earlier Pi regression and 25 live stages across revisions and
   their [limitations](../CURRENT_WORK.md#qualified-baseline). Verify target
   OS, venv, resources and trusted LAN isolation on an expendable config
   copy. Check RUN refusal, CONFIG IP and hostname, guest exclusion and
   the [Safari editor checklist](048_ADMINISTRATIVE_HTTP.md#handoff).
2. On iPad Safari check portrait, landscape, repeated taps, two tabs,
   blank feedback, stale lockout, recovery and unsaved navigation. Use
   controlled peers first. Measure admission latency and validate timeouts.
3. With owner-reviewed targets and safe levels follow the exact gated
   [045 sequence](045_APPLICATION_ASSEMBLY.md) and deadlines. Sample RUN
   normalized input, CONFIG browser Denon down, Roku navigation and a
   harmless recipe. Refresh during a wait. Verify selection and connection
   continuity across modes. Check replacement, original release target,
   stale page rejection, new mapping and shutdown.
4. Record boot/run, revisions, activation, observed targets, resource
   deltas and overlap evidence. Stop for uncertain effects, duplicates,
   missed releases or unexpected routing. Restore safe settings. Repeat
   only unresolved integration cases with authorization.

No 050 execution, Pi install, deployment, household LAN, iPad Safari,
live equipment, power interruption, physical controls or LG qualification.
Retain 048 trusted-network limitations and provisional deadlines.
