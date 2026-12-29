# Device protocols

The table summarizes Clonker 10000 behavior. Project owner David Jacobson reported the historical equipment results. The standalone Linux Denon adapter passed controlled tests and, with pacing enabled, owner Wi-Fi qualification on the AVR-X1800H and AVR-X3700H. David also qualified [default unpaced operation](../engineering/investigations/031_DENON.md#owner-equipment-qualification) on the Sunroom AVR-X1800H, including short volume bursts and implicit unmute. David also completed [integrated Linux Denon and Roku qualification](../engineering/investigations/040_INTEGRATED.md#owner-qualification) with synthetic input in both rooms. Linux LG registration and CONFIG pairing passed [owner-supervised Pi qualification on both TVs](../engineering/investigations/060_LG.md#owner-supervised-pi-closeout). Controlled dispatch passed on cloud and Pi. [Complete application qualification](../engineering/investigations/071_APPLICATION.md) uses simulated TVs. The [device protocol investigation](../engineering/investigations/003_DEVICE_PROTOCOLS.md) gives pinned sources, wire formats, timings, Picture Cycle recipes and proposed experiments.

| Device or transport | First-generation behavior | What success means |
| --- | --- | --- |
| Roku ECP | HTTP POST, typically port 8060. Persistent taps and native keydown/keyup for navigation, skip and volume. Fixed 100 ms volume idle release with bounded keyup retries. | HTTP 2xx or local extension of a hold. Lost release can leave equipment repeating. |
| Denon AVR | Recognized GET paths map to ASCII commands ending in CR on persistent TCP 23, including matching Custom Actions. Volume spacing varies from 50 to 25 ms with input speed. | Local write completed. Incoming status is drained without updating verified state. |
| LG webOS | Sunroom G1 uses WS 3000. Den C6H uses WSS 3001. Assisted pairing fills an editable key field for explicit save. Registered SSAP control discovers a separate pointer socket. | Transmission advances the queue. SSAP replies can fail later. Pointer navigation has no per-button confirmation. |
| Generic HTTP | IPv4 GET or POST with empty body, default port 80. Includes unmatched HTTP and Roku Custom Actions. | A 2xx status line. |
| Wake-on-LAN | One 102-byte UDP magic packet to configured broadcast and port, independent of device endpoint or pairing. | Datagram sent. Wake requires separate observation. |

**Production decisions.** David selected fixed 100 ms Roku braking after adaptive braking proved unsatisfactory on equipment. Keep fixed 100 ms idle release as the Linux default. Optional Denon pacing spaces discrete commands. He also confirmed successful receiver tests of the deliberate Denon optimization that lets matching Custom Actions reuse the persistent TCP connection and its pacing.

Picture Cycle depends on TV menus. G1 starts with MENU from a closed menu. C6H launches Quick Settings explicitly. Check focus and actual picture mode before retrying an interrupted sequence.

[Controlled Picture Cycle](../engineering/investigations/070_PICTURE.md)
uses the published v5 commands unchanged. Linux starts waits after local
pointer send or correlated SSAP acceptance. Neither proves menu focus.
The intermittent ten-second send stall and separate TLS allocation failure remain unresolved. Test cold and reused sessions, idle recovery and uncertain delivery before combined workloads. Avoid automatic replay after an ambiguous send.

## Linux routing

The [router](ARCHITECTURE.md#device-router) checks Wake-on-LAN first for
every enabled type. It sends one magic packet even without a control
endpoint. An empty MAC is unconfigured. LG SSAP and pointer
operations share one lazy owner per saved destination. [Controlled Linux
discovery](../engineering/investigations/063_LG_POINTER_DISCOVERY.md)
uses registered SSAP getPointerInputSocket and a direct WS or verified
WSS upgrade without registering again. [Standalone reuse](../engineering/investigations/064_LG_POINTER_LIFECYCLE.md)
keeps both roles warm. Button transmission reports local completion only.
[Physical discovery](../engineering/investigations/065_LG_PHYSICAL_DISCOVERY.md#owner-physical-closeout)
returned explicit WS 3000 on G1 and WSS 3001 on C6H once each.
The adapter requires those respective ports and the configured
host. [Physical child connections and warm buttons](../engineering/investigations/067_LG_PHYSICAL_POINTER.md#owner-closeout) passed on both TVs. [Cold discovery and warm buttons](../engineering/investigations/068_COEXISTENCE.md#owner-closeout) can coexist with independent SSAP replies outstanding. Keep dependent steps ordered.

Generic HTTP and unmatched Denon and Roku HTTP send the configured GET or POST,
literal escaped target and empty body. Bare IPv4 uses port 80. The catalog
port is an editor suggestion. Consume a bounded complete HTTP/1.1 response,
discard the body and accept only 2xx. A complete rejection fails. A lost or
invalid response after possible send leaves delivery uncertain. Retirement
errors cannot undo completed replies. No redirects or automatic retries.

Reuse healthy HTTP/1.1 connections sequentially for up to one second
of idle time. Honor peer close and retire after EOF-delimited replies.
A stale connection can still fail after selection. An incomplete framed
reply after possible send remains uncertain. Generic equipment must meet
the [HTTP framing and association limits](NETWORKING_API.md#ordinary-asynchronous-http).

For Denon, the router uses EVENT by default, optional `mode="POLL"`,
a one-second budget per TCP command and optional `adaptive_pacing=True`.
Only tests override `denon_port=23`. A TCP write marked complete remains
accepted even if subsequent adapter service fails or is cancelled.
Accepted bytes without write completion leave delivery uncertain.
Before transmission, interruption can cancel safely.
Volume Fundamentals and recognized MVUP/MVDOWN steps participate in
mute prediction. Known non-volume native commands take precedence over
a button label. Arbitrary HTTP recipe paths have no inferred effect.

## Linux Roku ECP

The [adapter](../clonker/devices/roku.py) specializes Fundamental POST
paths beginning with `/keypress/`. Matching is case-sensitive and exact.

- Either volume action can select VolumeUp or VolumeDown. The configured
  key determines direction. By default send native down, then start a 100 ms idle
  interval on acknowledgement. Accept a matching detent locally before
  expiry, extending from service time up to two seconds from acknowledgement.
  At expiry, the cap or reversal, acknowledge the old up before restarting.
- Any arrow or skip can select Up, Down, Left, Right, Rev or Fwd. Controls
  sends one tap on press. A [sustained press](ARCHITECTURE.md#normalized-button-gestures)
  can add down and up on the original key with a
  30-second limit from down initiation. Only one button can be held
  alongside volume. Repeating the same down does not renew its limit.
- Home, Back, Select, Play and VolumeMute match only home, back, select,
  play-pause and mute-toggle respectively. Both mute branches may issue
  the same native toggle. Only accepted exact Roku POST mappings to
  `/keypress/VolumeUp` or `/keypress/VolumeDown` reset the next mute
  prediction for that room and slot. This includes managed starts and
  local extensions, discrete presses and literal recipe steps. GETs and
  unmatched paths retain history even on a volume action. No equipment
  query or additional mute command follows.

Power, GET, unmatched commands and Custom steps remain literal, including
volume keypress steps. **Raw configured keydown and keyup paths have no
managed release protection.** The author owns pairing and recovery.

A lost down reply triggers defensive up. A due release has priority after
the current exchange. Deadlines trigger service and cannot guarantee a
physical stop time. Retry failed up after 500 ms and then two seconds
from each failure. After three unsuccessful attempts, report unknown
equipment state and inhibit new managed holds on that endpoint. Taps
remain available through healthy HTTP. See [ownership and recovery](ARCHITECTURE.md#roku-ownership).

## Linux Denon AVR

[Adapter](../clonker/devices/denon.py) · [controlled tests](../engineering/investigations/014_DENON_TCP_ADAPTER.md) · [equipment results](../engineering/investigations/015_REAL_DEVICE_DENON_QUALIFICATION.md)

For validated Denon HTTP actions call `route(kind, method, path)`. Only
`fundamental` and `custom` with GET and exact
`/goform/formiPhoneAppDirect.xml?<name>` match. Both share one stream.
A return of None selects generic HTTP for this command.
Never fall back following a TCP error.

| Name returned | Purpose |
|---|---|
| MVUP, MVDOWN | One master volume step per detent |
| MUON, MUOFF | Mute on, off |
| MSQUICK1, MSQUICK2, MSQUICK3 | Quick Select 1–3 |
| MSMOVIE | Movie audio mode |

Send ASCII name plus one CR. Only explicit diagnostic calls may additionally
use `MV?`. No arbitrary TCP passthrough.

1. Create `d = Denon()` and call `d.select(endpoint)` with numeric IPv4
   optionally followed by the HTTP port. Only the IP matters on TCP 23.
   A keyword `tcp_port` permits local peers. Changing the TCP destination
   cancels work, retires the stream and clears framing and pacing.
2. With `d.pending is None`, call `op = d.start(name, deadline, observed_ns=stamp)`.
   Use an absolute monotonic deadline including pacing and setup. Preserve the
   original input time in integer nanoseconds or omit it if unknown. Busy
   admission raises RuntimeError. Retain unadmitted work in the Dumb Queue.
3. Call `d.service(until)` through setup, pacing, writing and idle. Default
   zero polls once. A future absolute monotonic time permits one bounded poll,
   shortened for pending work. A disconnected idle adapter returns immediately.
   Revisit after each wake. Each turn processes at most one 4096-byte chunk.
   Returned nonempty CR-delimited byte strings exclude CR. Fragments carry
   across turns. Discard lines over 256 bytes through CR as a local memory
   bound. Reports can be unsolicited, including numeric MV observations.
4. Retain the read-only command record. Inspect `op.outcome` (pending,
   complete, failed or cancelled), `op.write` (None until admitted, then
   [transport progress](NETWORKING_API.md#session)), and `d.session.connect`.
   Service errors propagate and retire the stream. Even a failed command
   can have a complete write. Never retry automatically. A fresh explicit
   request may reconnect. `d.cancel()` retires pending work and retains
   selection. `d.close()` also forgets selection and closes idle streams.
   Neither can retract bytes.

`d.eligible` is the earliest next write time, copied to `op.eligible` on
admission. Zero means unrestricted. The default leaves it zero. For engineering
comparisons construct `Denon(adaptive_pacing=True)` instead. In that mode
each success (including a discrete command) adds 50 ms to write.ended
unless two successive same-direction inputs are increasing and under 80 ms
apart. For gap g in ms subtract floor(25000000 × k² / 3600) ns with
k = min(60, floor(80 − g)). The floor spacing is 25 ms. Reversal, missing
or non-increasing observations, discrete commands and inactivity of at least
200 ms restore baseline for the following send. Gaps from 80 ms already
give baseline. There is no independent inactivity timer.

For comparisons pass a fresh `NativeSession()` to Denon with optional
`volume_mode` and `discrete_mode` write overrides. Queries use discrete.
Native blocking may prevent cancellation indefinitely. Session remains default.
