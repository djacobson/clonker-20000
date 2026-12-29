# 070 — The Monster Learns to Dance

**Cloud and Pi loopback only.** [069 closed on Pi and both TVs](069_VINES.md#owner-closeout).
The new [integration suite](../probes/test_picture.py) runs ordinary
configuration through Dispatcher, Dumb Queue, DeviceRouter, the production
LG adapter and native WebSockets. No production application switch, new
queue, scheduler, physical access, pairing, installation or private data.

## What survived the move

Reviewed [Clonker 10000 c908b67](https://github.com/djacobson/clonker-10000/tree/c908b67f390159556c0a7476a84d5857f9ce0511).
See docs/CONFIGURATION.md §§4.2–3 and lines 513–566, recipes/david-lg-webos-starter.json,
firmware/clonker/devices/lg_webos.py lines 864–938, 1560–1750 and 1770–1810,
actions.py 421–598, device_adapters.py 275–367 and 469–528.
The historical tests test_lg_custom_action and test_lg_dispatcher_lifecycle
look up the configured Den action. system/test_app_driver selects it like
a person using the remote. G1D there denotes a workload on Den.
[003](003_DEVICE_PROTOCOLS.md#lg-webos) inventories the wire evidence.
[052](052_LG_WEBOS.md) separates the long send, EINVAL and second TLS
allocation signatures. [062](062_LG_POINTER.md) through [069](069_VINES.md)
establish the current reader, ownership and equipment limits.

The [existing sanitized fixture](../probes/fixtures/david-lg-webos-starter.json)
agrees with both published sequences. Preserve stable imported IDs and
room-specific actions. Substitutions for the two cycles are loopback
addresses, disposable ports, keys and test trust. No evidence about edits
in a private household file. Numbers are minimum milliseconds **after**
the preceding command on that line.

* Sunroom G1 WS, ca-mww7rlvq-g5l5phct, starts with settings closed.
  MENU 500 → RIGHT 250 → ENTER 250 → RIGHT 500 → MENU 0.
* Den C6H WSS, ca-mx3kxdiq-64lfr0jg. Launch Quick Settings 750 →
  DOWN 250 → DOWN 250 → ENTER 500 → RIGHT 750 → BACK 250 → BACK 0.
  Historical HDMI and Home observations favored explicit launch over MENU.

One physical selection or Test Remote action can navigate to Picture Mode,
advance it and dismiss settings. This value comes from user-editable
steps, including waits and mixed targets. Firmware, initial UI, focus or
interleaved input can change the result. No direct picture-state assertion,
rollback, guessed private steps or model logic in the dispatcher.

## Command migration matrix

v5 defines an open catalog. config_json validates once, device_config
freezes nested data. The adapter emits text JSON with a fresh generation
ID, type `request`, URI and optional object payload. Preserve empty objects,
arrays and scalar types. Omit absent payload. Below, S means the registered
parent and correlated response acceptance, P the retained child and local
send completion. Neither establishes visible TV behavior.

| Historical action | Linux mapping | Mechanism and completion | Coverage |
|---|---|---|---|
| Power on | Existing Wake-on-LAN MAC, broadcast, port | UDP local send independent of LG key | 036/037, no household wake |
| Power off | ssap://system/turnOff | S | catalog via remapped action to avoid wake |
| Mute on/off | ssap://audio/setMute with {"mute":true} or {"mute":false} | S | catalog, alias |
| Volume up/down | ssap://audio/volumeUp and ssap://audio/volumeDown | S, volume policy for mute prediction | catalog, late response |
| Quick Settings | ssap://system.launcher/launch with {"id":"com.webos.app.quicksettings"} | S | C6H twice, rejection, timeout, cancellation and loss |
| Navigation, select, home, back | UP DOWN LEFT RIGHT ENTER HOME BACK | P | catalog and cycles |
| G1 menu | MENU | P | G1 twice and interrupted send |
| Other v5 SSAP and buttons | Literal configured URI/object or 1–64 uppercase letters, digits, underscore or hyphen | S or P | nested payload, schema and framing, device support unknown |
| Pointer discovery | ssap://com.webos.service.networkinput/getPointerInputSocket | Internal correlated ticket, validated child upgrade | 063–069 and both cycles |
| Skip back/forward and play/pause | Blank starter assignments remain inert | None until configured | v5 blank handling |

Discovery stays reserved to the adapter. No historical production hold,
motion or subscription contract to migrate. No arbitrary raw socket URL,
automatic pairing or replacement key. Button text is exactly
`type:button\nname:<BUTTON>\n\n`. Keep verified host, port, scheme and
Den TLS policy on both roles. No CircuitPython frame caches, forced GC,
stack tuning, CONFIG memory eviction or direct reply drain.

## Completion and owner review

Historically both sends advanced steps and predictions locally. Polling
matched SSAP IDs, ignored unrelated traffic and detected later errors or
timeouts. Counters, acknowledgement latency and failed-command context
helped diagnose abandonment. Async failure could clear all queued work
without undoing history. Review these Linux choices before live use.

* Wait for the single reader's matching successful response object
  before advancing SSAP steps or toggle history. Missing returnValue alone
  remains acceptable. Negative or invalid replies fail. This can add a
  round trip to every SSAP operation. A TV closing before a power-off
  response leaves delivery uncertain. Review that behavior and volume
  responsiveness on real hardware before specializing.
* Preserve local pointer acceptance. Dispatcher starts the full wait at
  acceptance, returns continuations to the tail and reserves no device
  during waits. Same-endpoint commands serialize during execution.
  Unrelated work and defensive releases stay independent. Stop the failed
  recipe, preserve its sent prefix and never replay. Cancellation before
  command send is clean. Once send starts, interruption without completion
  evidence is uncertain. Late replies cannot satisfy a new ID.
* Use one eight-second absolute operation budget including cold setup,
  then the existing bounded retirement barriers. Review this initial
  budget for handheld use. Passive readers have no idle policy. The Commands class
  reuses Adapter's scope across dispatcher tasks without retaining a
  timeout bound to the first caller. A new user command can replace an
  inactive generation only after join and confirmed retirement.
  Unresolved ownership fails closed. A rejected key stays latched.

## Cloud evidence

Linux x86_64. Python 3.13.5, OpenSSL 3.5.7, websockets 16.0,
cryptography 50.0.0 with pinned requirements. Use [066 environment and
suite commands](066_LG_PHYSICAL_CONNECTION.md#controlled-linux-results)
with /tmp/lg070. Run the following from the checkout.

```bash
P=/tmp/lg070/bin/python
"$P" -m engineering.probes.qualify_053 --quick
bash engineering/probes/check_lg.sh "$P" picture
PYTHONPATH=.:engineering/probes python -B -W error::ResourceWarning -m unittest -v engineering.probes.qualify_{033..042} engineering.probes.qualify_{046..049}
```

Ran unittest modules individually. All selected runs below exited 0.
Counts are executions, including replay and inherited cases.

| Cloud group | Passed |
|---|---:|
| Lifecycle, pointer, simulated LG | 38 + 13 + 16 |
| TLS identity, fresh process replay, native Den, registration | 7 + 1 + 8 + 26 |
| Python 3.12.14 configuration, queue, dispatcher, router 033–036 | 12 + 10 + 27 + 22 |
| Controls, Roku, integrated and cancellation 037–042 | 11 + 30 + 32 + 15 + 3 + 15 |
| Application, persistence, web and Test Remote 046–049 | 32 + 35 + 18 + 8 |
| Integrated Picture Cycle | 13 |
| **Total** | **392** |

053 quick TLS/WS/WSS also passed. Separate consolidated transport replay
51/51 in 22 s with 51 restores, both overlap counts 4, residual none.
An initial attempt under sandbox restrictions could not open sockets.
Running LG probes under 3.12 also failed chain inspection
(SSLObject.get_unverified_chain unavailable) and verified-channel
checks. Use 3.13 for this qualification. No verification bypass.

Picture runner 13/13 in 9.286 s, 10 s elapsed, exit 0. All 13 restored
7 descriptors, 2 sockets and zero background tasks. No residual probes.
Both cycles repeated on original connections, exact peer frames and
payload, minimum waits from adapter completion to next execution, selection
changed immediately after admission. Mixed test observed native Denon MVUP
and Roku HTTP Home during withheld launch response and again during the
750 ms wait. Includes aliases, conflict and default-off tests, rejection,
parent loss, late reply, timeout, cancellation during discovery and after
observed SSAP and pointer transmission. A new independent HOME after the
interrupted MENU used a replacement child without replay.

Measured inside pointer preparation, excluding registration and button
write. First WS 1.549 ms and WSS 12.074 ms, subsequent checks 0.004–0.079 ms
combined. Den has a 750 ms opportunity after launch acceptance. G1 needs
the pointer before its first 500 ms wait. No anticipatory work under D11.
Loopback costs do not estimate TV timing or resolve the Gremlin.

## Targeted Pi run

Use the quiet ARM64 Pi and existing private env060. No TV, profile,
configuration file or confirmation tokens. Enter only the reviewed full
070 commit SHA, untimed. Stop on mismatch. Reuse [069 isolated Pi setup](069_VINES.md#isolated-pi-setup)
**only the first Bash block** through setup exit, replacing every 069
with 070 (branch, worktree and function). Require setup exit 0. Do not
define or run physical trials. In the same shell run

```bash
(
  set -eo pipefail
  umask 077
  ulimit -c 0
  unset PYTHONPATH PYTHONHOME PYTHONOPTIMIZE SSLKEYLOGFILE PYTHONASYNCIODEBUG
  cd "$Q/src070"
  check070
  bash engineering/probes/check_lg.sh "$P" picture
)
echo "controlled exit $?"
```

Require 13/13, restored 13, both preparation series, residual none,
suite and controlled exit 0. Record SHA, versions and elapsed times,
retain the printed private diagnostics directory locally. Investigate any
warning, mismatch or timeout (60 s plus 5 s grace) before proceeding.
This exercises new execution, cancellation, retirement and application
routing on ARM. Keep unchanged isolated transports and unrelated editor
regression in cloud unless evidence calls for expansion. See [owner closeout](#owner-pi-closeout).

## Recommended 071 — application lifecycle

1. Keep one lazy owner per normalized LG endpoint across room aliases.
   Review rejection versus disabling just the affected destination for
   conflicting keys, blank aliases, padded addresses or one host configured
   with different schemes. Never guess credentials or downgrade.
2. Exercise main._build and admin_web.Visit with the loopback graph.
   Keep owners through ordinary room and RUN/CONFIG changes and unchanged
   saves. Use the active saved snapshot and explicit room for Test Remote.
   Preserve normal dispatch admission limits and distinguish admission
   from completion in diagnostics.
3. Before Visit.pairing begins, exclude LG admissions from every source,
   account for delayed recipe continuations and aliases, quiesce and retire
   the target, then allow pairing. Maintain exclusion through take, cancel,
   expiry or visit close and confirmed cleanup. Review target-only versus
   all-LG exclusion and behavior after key issuance before Save. Never use
   draft credentials for dispatch.
4. Keep changed candidates dormant. Test save failure, persistence
   uncertainty, dispatcher drain, old router retirement before publication,
   failed retirement and shutdown during active work. main._retire and
   router.close already coordinate teardown. Block replacement on unresolved
   ownership. Preserve independent cleanup even when one owner fails.
5. Propagate bounded stage, original destination identity, generation,
   ticket/step, delivery and secondary cleanup outcomes through feedback
   and diagnostics. Avoid raw frames, paths, keys or exception payloads.
   Test loss while idle and define escalation for unresolved owners.

After lifecycle review and separate authorization per set, the next TV
milestone is integrated Picture Cycle with observed focus, one mode change
and dismissal. Stop and inspect any partial result. Then measure long idle,
mixed traffic, CONFIG activity and endurance against the pre-LG baseline.

## Owner Pi closeout

David supervised ARM64 qualification on December 29, 2026 at 18:28:48 UTC.
[PR #75](https://github.com/djacobson/clonker-20000/pull/75) merged
`59999f3537001a5841e8c142ce05cdfdd5e1b3c5` (qualified revision) at
`d827b54d82c63b70225da619b1ce87a60f4f0bff`. Reviewed revision,
environment and trust anchor checks passed. Python 3.13.5, OpenSSL
3.5.10, websockets 16.0 and cryptography 50.0.0. All 13 passed in
10.274 s (14 s consolidated), all 13 resource baselines restored,
zero failed or incomplete, no residual probes. Setup, suite and
controlled exits 0. Cloud passed 392/392 plus quick transport.

Internal pointer preparation in ms excluding registration and button send

| Scheme | Successive measurements |
|---|---|
| WSS | 30.404, 0.031, 0.032, 0.028, 0.028, 0.032, 0.038, 0.038, 0.037, 0.037, 0.111, 0.035 |
| WS | 7.885, 0.035, 0.033, 0.033, 0.033, 0.030, 0.034, 0.030, 0.033, 0.034 |

Both published v5 cycles passed through Dispatcher, Dumb Queue,
DeviceRouter and production LG on Linux ARM64 loopback. These timings
describe controlled peers only. No physical TV access, deployment or
live application enablement occurred. See [D25–D29](../decisions/APPLICATION_ARCHITECTURE.md#lg-pointer-ownership).
