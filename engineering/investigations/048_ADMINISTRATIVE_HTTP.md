# CONFIG administration

Base 0b168e163cc3844b43b846a84e7217d934fe098d, fetched main after #53.
Historical [source](https://github.com/djacobson/clonker-10000/tree/c908b67f390159556c0a7476a84d5857f9ce0511/firmware/clonker)
at c908b67f390159556c0a7476a84d5857f9ce0511. Compare www/index.html
(last editor change e6bda08), www/remote.html and net/web.py.

| Feature inspected | Disposition |
|---|---|
| Panels, fieldsets, room add/remove/name, labelled slots, independent command target, blank assignments, toggles and Fundamental Actions | Preserved |
| Ordered type registry, disabled choices, default ports, HTTP, SSAP payloads, pointer, Wake-on-LAN and manual client key | Preserved |
| Custom Action disclosure list, stable IDs, names, add/remove/reorder steps and final wait reset, Remote chooser | Preserved |
| Browse Recipes external catalogue with descriptions, local JSON file import, validation and replace confirmation | Preserved. No remote submission. Final editor has no separate recipe copy/export or configuration export. Adapted with local draft download for reuse and recovery |
| Validation, byte ceiling, revision, writable flag, busy state, unchanged save and refresh | Adapted to 256 KiB, live estimate (formerly validation only), Linux outcomes and unsaved navigation guard |
| Generic type/endpoint dialog, instructions, selectable response text for manual copy, status, cancel and Use Client Key | Preserved UI. Pairing deferred, no key issued |
| Test Remote navigation, rooms and buttons | Adapted with explicit unavailable feedback until 049 |
| Flight Recorder | Deferred. Final pages have no download buttons. Reserve historical GET /api/flight-recorder with optional backup=1..3 for future bounded attachments |
| Browser clock panel and GET/POST /api/clock | Retired. Linux manages time |

## Reliability archaeology

- 91107a9, da61fd6 and final initializePage serialize clock then config
  with a 500 ms pause to reduce TCP overlap. Remove both clock and wait.
  No final fixed pre/post save sleep. save already awaited POST then load.
- 28e9380 and final load use generation checks, a six-second watchdog and
  three GET attempts separated by 1500 ms. Replace with single bounded
  fetch through JSON completion, serialized UI operations and explicit
  recovery. Never replay POST. Keep pairing poll/cancel timers, which
  manage session state. The host config_refresh_test.py two-second
  interval is probe pacing.
- net/web.py uses one polled client, 128-byte reads, 1 KiB writes paced
  at 50 ms, 250 ms close grace, 1 s write timeout, 200 ms silent and
  4 s active limits. Replace these resource and stall accommodations
  with asyncio flow control, runner teardown and bounded handlers.
  Drop flash streaming, response cache (b677d6b), low-memory abort
  and save-boundary heap collection (997a703). See also
  firmware/tests/socket_send_stall.py and docs/COOPERATIVE_HTTP_SERVER.md.
  Neither the individual workaround effectiveness nor a common cause
  with later LG WSS incidents in docs/CURRENT_INVESTIGATION.md is established.
- Historical firmware/clonker/main.py retried a failed listener every
  five seconds. Keep the approved generation-aware Linux fallback to RUN.
  Fix the bind problem and request CONFIG again.

## Library, ownership and exposure

Use aiohttp.web 3.14.5. The supported AppRunner/TCPSite pair integrates
with the existing loop, accepts a specific numeric host, has parser and
keepalive options and stops sites before draining connections. No nested
run_app, parallel supervisor, replacement outbound transport or new v5 fields.
The [pins](../../requirements.txt) used in Cloud include aiohappyeyeballs
2.7.1, aiosignal 1.4.0, attrs 26.1.0, frozenlist 1.8.0, multidict 7.2.1,
propcache 0.5.4 and yarl 1.25.1 with existing idna 3.18 and conditional
typing_extensions 4.16.0. Cloud already had the packages. Binary download
succeeded for the pinned file with pip download --only-binary=:all:
--python-version 313 --platform manylinux2014_aarch64 --platform
manylinux_2_28_aarch64 (Cloud marker evaluation). This verifies wheel
availability including cp313 ARM64 native extensions. It does not verify
installation, security update status or resource use on the target.

[Startup and security](../../docs/PLATFORM.md#administrative-access)
cover venv installation, explicit LAN options, trusted IPv4 access and
plaintext risks. The recorded target is Raspberry Pi OS Lite Debian 13.8
aarch64 CPython 3.13.5 on Zero 2 W. Expect resident import overhead,
about 65 KiB static assets per visit, kernel buffers and per-request
parser, JSON and response allocations. Eight maximum uploads alone can
occupy about 2 MiB before decoding. Object graphs can be much larger.
Check RSS, idle CPU, free storage, loop responsiveness during maximum
documents and recovery under load on Pi before adoption. No Pi work here.

[Visit](../../clonker/admin_web.py) loads two fixed files off-loop.
Main publishes readiness only after bind. It closes even partial starts.
RUN invalidation, replacement gating and stop reject admissions immediately,
including after reads and body awaits. Runner cleanup stops listening,
retires keepalives and allows one second of handler drain before cancellation
inside the existing five-second cleanup observation. Startup also has five
seconds. A close failure fences re-entry. Disconnect cancellation cannot
cancel a shielded Requests.save. Main settles ownership before re-entry.
Graph identity, selection and diagnostic publication remain with main,
including boot/run IDs, revision and activation sequence. No new catalog
IDs, per-request logs, credential logs or exception text.

Check actual socket peer against the subnet, exactly one approved Host
with port and exact matching HTTP Origin on POST or when supplied on GET.
Ignore forwarded headers. No CORS. Application responses deny framing,
referrers, caching and MIME sniffing. Only fixed paths, no directory serving.

## Contract and limits

- GET / and /remote.html serve the ported assets. GET /api/config serializes
  a detached snapshot of normalized version and rooms with registry device_types,
  revision and advisory filesystem_writable. Keys are included.
- POST /api/config accepts flat UTF-8 application/json version, rooms and
  revision only. Duplicate object fields rejected. 257 KiB envelope,
  256 KiB compact document and canonical codec limit. Preserve the existing
  codec and one save slot. No direct writes. Read-only advice disables the
  button. Unlike the proposed blanket 403, actual storage errors use the
  application result since permissions can change and replacement needs
  directory access. No check promises persistence.
- Result JSON contains status, saved (durability of a new write, null
  for uncertainty), active (confirmed success), revision where known and
  message or error. Other errors include error. Bad envelope 400, policy
  403, unknown route 404, wrong method 405, body deadline 408, excess
  413, media/encoding 415, admission closed or capacity 503. Parser
  rejections before routing may have library text and headers.

| SaveResult | HTTP | Browser action |
|---|---:|---|
| invalid | 400 | Correct draft |
| revision | 409 | Export and reload |
| conflict | 409 | Export and inspect disk before restart |
| busy | 503 | Check active revision after other save |
| failed | 500 | Retain edits, check storage |
| uncertain | 503 | Block save, inspect disk and reload |
| inactive | 503 | Durable only, inspect and restart |
| unchanged | 200 | No new write, refresh |
| saved | 200 | Activated, refresh |

- POST /api/pair/begin takes type and endpoint, returns 501.
  /api/pair/status, /take and /cancel under the same prefix take session
  and return 409. 512 bytes JSON, no registration, session or credential.
  Future pairing must coordinate adapter connection ownership independently
  of configured action routing. POST /api/action?room=…&action=… takes
  no body and returns 501. No clock or recorder routes.
- Disable automatic decompression and reject Content-Encoding. Count
  chunked data as received. Set parser line and field limits to 8192,
  max_headers 64, read buffer 16 KiB, backlog 16. Eight handlers through
  response write, five seconds each for body and response flow control,
  five seconds idle keepalive. Disable lingering on unread bodies.
  aiohttp limits parsed components rather than exactly the entire start
  line. Write completion can mean kernel buffering, never receipt.
  No supported total initial-header deadline or accepted-socket ceiling
  here. Slow pre-header connections consume FDs outside handler admission.
  Cloud soft FD limit 16384. Check actual Pi limit and isolate ingress.
  If needed apply a per-source connection cap at the host firewall before
  broader use. No firewall changes or private parser hooks in this work.

## Browser and verification

Keep historical styling. Replace the clock panel with private JSON export
and an estimated size. Valid exports normalize edited SSAP payloads.
Invalid drafts require confirmation and manual repair. Keep Browse Recipes
as an optional external link only. No CDN or upload. Guard navigation and
open Remote separately with pending edits. Mobile unload warnings are best
effort. Explicitly label preview and pairing availability. GET has a
10 s deadline. POST has 45 s to accommodate storage and graph retirement.
Both include reading JSON. A confirmed result triggers immediate refresh
with revision comparison. An unreadable reply, abort or lost connection
blocks resubmission. Export remains available. The download URL cleanup
timer is unrelated to network sequencing.

Cloud Debian 13.7 x86_64 Linux 6.18.64 CPython 3.12.14, local sockets,
disposable files, synthetic data. Used [047 commands](047_CONFIGURATION_PERSISTENCE.md)
and the following from the repository root

```sh
python -B -W error::ResourceWarning -m unittest -v engineering.probes.qualify_048
python -B -m engineering.probes.browser_048 /path/to/clonker-10000/firmware/clonker/www
```

| Suite | Result | Seconds |
|---|---:|---:|
| Regression | 297/297 | 180.522 |
| Lifecycle | 32/32 | 2.858 |
| Persistence and identity | 35/35 | 7.719 |
| HTTP | 18/18 | 8.651 |

Initial 047 signal failures exposed a new required Namespace member.
Made LAN settings an optional service argument, retaining the original
no-site invocation. Kept reversal injection through second entry to fix
an early test hook release. Reruns above passed without ResourceWarning.

[HTTP probe](../probes/qualify_048.py) exercises 50 double-requested cycles
with unchanged graph, identity, task set and FD count, actual child signals,
bind collision and retry, reversal and cleanup failure. Real TCP covers
parser excess, malformed input, headers, origin and subnet rejection,
compression, chunked limits, metadata, advisory failure, no warning with
canaries, incomplete headers and idle connections during exit, unread
pipelined responses, eight partial bodies alongside loopback device work
and ninth rejection. This does not prove kernel send-buffer saturation.
Ten changed/unchanged cycles read immediately. Disk and retirement barriers
hold responses, gate reads and exercise concurrency. RUN during a valid
partial upload prevents ownership. Disconnect during persistence followed
by re-entry or shutdown preserves single publication or inactive shutdown.
All error mappings also use injected SaveResults. Retain 047 fault evidence.

[Optional browser probe](../probes/browser_048.py) uses Playwright 1.62.0
and Chromium 156.0.8078.79, outside production requirements. Compared
historical and ported first room at 820×1180, both 720×710 with same
layout and changed pairing note. Exercised two-room LG and three-room
Roku/Denon fixtures, manual synthetic key, unavailable Pair, unchanged
and Unicode changed saves, export, import, Remote navigation and unavailable
command. Injected failed, stale, uncertain and inactive replies. Dropped
an actual completed POST response and shortened the browser deadline
for a stalled request. One submission each, save disabled, export usable,
reload verified the persisted change. No iPad or full visual parity claim.

Retain [historical qualification and limitations](045_APPLICATION_ASSEMBLY.md)
including the earlier 297 Pi tests and 25 live stages across revisions.
No new Pi, live device, power interruption or physical control evidence.

## Handoff

049 should require the loaded revision and exactly one room/action, submit
through shared explicit-room dispatch without changing selection, preserve
admission versus delivery feedback, and test stale pages, overload, no-ops,
ordering and replacement with local peers. No LG commands.

050 owner checklist after separate authorization

1. Verify OS, venv, dependencies, free resources and ingress. Check RUN
   unreachable, CONFIG reachable via IP and hostname, guest and IPv6 denied.
2. On iPad Safari compare portrait/landscape layout, touch, keyboard,
   disclosure controls, navigation with unsaved edits and Files downloads.
3. Import both starter recipes. Edit rooms, disabled choices, blank and
   toggle commands, Custom steps, waits and ordering. Check manual key,
   dialog cancellation and selection/copy. Check size and invalid feedback.
4. Export privately, reload and reimport. Try unchanged, changed, two-tab
   conflict and lost reply. Check recovery without duplicate writes.
5. Repeat mode changes and immediate refreshes. Check latency, idle CPU,
   RSS, descriptors, slow readers and log privacy. Qualify Remote separately
   under the approved 049 contract before equipment interaction.

## PR #54 review revision

A busy reply can precede a change of revision. In particular, the owner
checks disk before closing admission for replacement. During that check
the outgoing graph was still readable. GET /api/config now returns 503
while a claimed save remains pending, including that early interval.
The check follows the writability await and precedes the synchronous
snapshot. Ordinary POST admission and the authoritative revision check
remain with Requests.

After busy, Save stays disabled and **Check Revision** appears beside it.
Each click makes one GET. An unavailable check or different revision keeps
Save disabled. A match allows a new manual submission if storage appears
writable. The check never adopts a new revision, renders another client's
rooms or retries the POST. Edits and local export remain available. On a
mismatch, export privately and reload to compare.

The existing disabled fieldset already covers editing from submission
through the awaited refresh, including controls created by render. Only
the outer finally clears busy. Export remains outside the fieldset. Its
existing note now explicitly warns about device credentials.

The expanded Chromium probe paused another real application save before
disk comparison. It exercised early verification, settlement with and
without a revision change, and a second explicit check. Each run observed
one browser POST and two requested GETs. The changed case downloaded the
local draft and verified the other client's value after deliberate reload.
Separate barriers held the completed POST reply and subsequent GET reply.
Room, device, Fundamental and Custom Action, import, pairing and duplicate
save controls were disabled at both barriers. Export stayed enabled.
A valid export required no dialog and an invalid draft required confirmation.
The historical first-room comparison remained 720×710 on both pages.

The same Cloud commands and historical revision above were used again.
Regression passed 297/297 (180.046 s), lifecycle 32/32 (2.767 s),
persistence and identity 35/35 (7.266 s), HTTP 18/18 (8.539 s) and
Chromium 156.0.8078.79 passed the expanded probe. The existing HTTP
busy case now also checks GET refusal. One asyncio debug diagnostic
reported 101 ms in qualify_022.test_unwind, which passed. No ResourceWarning
appeared. The pre-header and socket limitations above remain accepted
provisionally for a trusted household. Browser and server deadlines await
Pi measurements. No Pi, iPad Safari or household LAN qualification.
