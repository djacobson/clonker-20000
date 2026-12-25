# 003 — Device adapters and protocol knowledge

[Assignment](../assignments/003_DEVICE_PROTOCOLS.md) · [Application behavior and queue semantics](002_APPLICATION_ARCHITECTURE.md) · [Clonker 10000 snapshot dfeb9114](https://github.com/djacobson/clonker-10000/tree/dfeb9114b4d0e1e8fae5af1aeead9e4e6e39fcfb)

Static review at the Assignment 002 commit. All citations below use that tree. Paths start in `firmware/clonker/`, with a leading slash for repository root. Wire details describe what the client sends or accepts. Timeouts, routing, restrictions and pacing are implementation choices unless supported by separate equipment evidence. Historical equipment results are reports from project owner David Jacobson, drawn from the cited project records and his review of Assignment 003. No test was run, no manufacturer specification was independently verified and no Linux behavior is established.

## What owns a command?

`devices/device_types.py:33-82` and `devices/device_adapters.py:79-162` (resolve), `devices/device_adapters.py:165-243` (cache and activation), `devices/device_adapters.py:271-490` (ready, execute and poll).

- Check enabled type and supported kind first. Wake-on-LAN wins for all four active types. LG otherwise accepts SSAP and pointer. Denon tests its exact GET map before the Custom Action fallback. Roku specialization requires fundamental or physical hold eligibility. Other supported HTTP goes through generic handling. Apple TV and Fire TV are disabled.
- The Dumb Queue keeps pending work and passes input time and owner. A busy result yields. Acceptance advances a sequence or commanded toggle. HTTP success, local TCP write, WebSocket transmission and UDP byte count offer different evidence. None proves the intended device state. Keep that distinction and preserve the original destination of a release.
- Continue maintenance with an empty queue. Execution failure or a returned LG maintenance failure clears queued work globally. Raised Roku/Denon maintenance errors reach main's logging path. Cancellation independently asks Roku to protect releases, LG to abort setup or transmission and Denon to cancel establishment. Activation attempts full retirement before publishing replacement routes. Shutdown also tries all three adapters. See `devices/device_adapters.py:469-528`, `actions.py:421-597`, `main.py:458-474`. Defer the scope of ordering and cancellation across unrelated endpoints.

## Shared transports

### HTTP

`net/http_transport.py:36-45`, `net/http_transport.py:94-183` (_build_request), `net/http_transport.py:215-281` (_parse_headers), `net/http_transport.py:284-534` (HTTPTransaction and send), `net/http_transport.py:539-654` (persistent lifecycle), `device_config.py:240-257`.

Send UTF-8 with literal path and query, CRLF after each line and one final blank line. Only GET or POST, no body. A nonempty path starts with a slash, maximum 512 characters in configuration. Transport rejects CR/LF. Explicit numeric IPv4 port range is 1–65535. Bare HTTP hosts use 80 even though the type catalog suggests 8060 for Roku and 8080 for Denon.

```text
<METHOD> <path> HTTP/1.1
Host: <IPv4>:<port>
Connection: <close-or-keep-alive>
Content-Length: 0

```

- Generic uses `close`. It reads only through LF, ignoring CR, rejecting a status line reaching 128 buffered bytes. Parse ASCII HTTP/ prefix and numeric status, require 2xx. Ordinary send drives the transaction synchronously. Queued Roku generic requests advance a separate transient transaction cooperatively.
- Persistent uses `keep-alive` and consumes the entire declared body before reuse. Header including terminator and body each have a 4096-byte limit, with 256-byte reads. Reject malformed headers, Transfer-Encoding, absent, conflicting or invalid Content-Length and surplus bytes already buffered. HTTP/1.1 defaults to reuse, older versions require explicit keep-alive. Explicit close wins. No production pipelining.
- Allow 1.5 s total and 0.5 s idle, refreshing idle on phase change/progress. Resume partial writes at the offset. Would-block yields (0 ms cooperative retry interval, 2 ms synchronous). Wi-Fi loss, timeout, invalid progress including EOF, parsing or status failure invalidate the transaction. Never silently repeat a request on a replacement connection. Preserve that boundary and reassess parser limits on Linux.

### TCP and wake

`net/tcp.py:18-28`, `net/tcp.py:48-246` (TCPConnector and send_with_timeout), `net/tcp.py:256-355`, `net/tcp.py:435-494`. There is no arbitrary TCP command kind. Denon, HTTP and WebSocket use shared establishment machinery. First connect can succeed immediately or enter EINPROGRESS. Repeated calls at 10 ms intervals treat EALREADY as pending and guard code 127 as connected. Ordinary success after pending is considered ambiguous. Check deadlines around calls and transfer socket ownership once. The optional timed send restores nonblocking mode. Proxy counters and throttling support WSS experiments. Reevaluate these CircuitPython conventions using Linux connection completion and error reporting. A deadline check cannot interrupt a native call already in progress.

`device_config.py:319-371`, `net/wake_on_lan.py:20-57` (send), `devices/device_adapters.py:331-349`. Decode six colon-separated hex octets. Send six FF bytes followed by 16 copies of the six target bytes in one IPv4 UDP datagram to configured broadcast and port (1–65535, LG examples use 9). No device endpoint, key or connection needed. Timeout 0.5 s, close in finally, propagate errors or count other than 102. No reply or retry. Preserve packet format and check broadcast permissions, routing and standby support separately.

## Roku ECP

`devices/roku.py:30-159` (maps and policy), `devices/roku.py:165-228` (_request and cancellation), `devices/roku.py:688-697`, `/recipes/david-roku-denon-starter.json:5-149`.

Use HTTP POST to the configured Roku, typically port 8060. Tap path is `/keypress/<key>`. Native press and release use `/keydown/<key>` and `/keyup/<key>`.

| Eligible action | Key and behavior |
| --- | --- |
| home, back, select, play-pause, mute-toggle | Home, Back, Select, Play, VolumeMute respectively. Exact action/path match for persistent taps. |
| nav-up/down/left/right, skip-back/forward | Up, Down, Left, Right, Rev, Fwd. Physical press sends a tap. Sustained presses can add a native hold. |
| volume-up/down | VolumeUp, VolumeDown. Persistent hold by default, optional keypress per command. |
| power-toggle, custom and unmatched HTTP | Generic. The mixed recipe uses Power for both toggle directions. Custom Home gets no hold or persistent specialization. |

For navigation/skip and volume the resolver checks membership within each group. The configured path determines the actual key. One shared persistent socket, one active owner across both HTTP modes. Resume only the same endpoint, method, path and transport signature. Reuse an idle socket for the same endpoint for up to 1000 ms after completion. Retire on expiry, endpoint replacement in the persistent client, server close, failure or explicit cleanup. A transient request need not evict a healthy idle socket.

### Release safety

- David confirmed that press-first behavior is intentional for all four physical navigation arrows and both skips. Each queues a tap on press. A short release sends nothing further. A press still pending at or beyond 250 ms queues keydown, followed by keyup on release. Release processing precedes threshold evaluation. Capture the destination across room changes. Failed queue admission for release gates another press and is retried separately. See `controls/physical.py:134-162`, `controls/physical.py:464-636`, `controls/physical.py:855-887`.
- Track one button and one volume hold separately. A duplicate button down for the same target/key is a no-op, a competing hold can raise, and pending release blocks replacement. Validate key and endpoint on up. Button safety release is due 30 s from down initiation. See `devices/roku.py:530-682`.
- Track a volume keydown in either direction before I/O in case delivery is uncertain. After successful keydown start a 2 s cap and 100 ms idle timer. Matching movement extends idle locally from execution time. Reversal, endpoint change or expiry requires release before another down. The earlier adaptive braking experiment used admission interval d in ms, initially 100 ms idle or the same fallback for invalid intervals. Start with 1.5d, subtract (80−d)²/100 for d < 80 and clamp to 60–200 ms (integer ns arithmetic). The adaptive description remains in `/docs/ARCHITECTURE.md:1494-1498`. See `devices/roku.py:257-317`, `devices/roku.py:365-485`.
- On failed up, retain state and raise. Maintenance can retry after 500 ms then 2 s from the respective failures. Third failure clears local tracking and raises abandonment. Polling an unfinished request consumes no extra attempt. Cancellation spares active release owners and flags tracked holds for release. Full close instead attempts both releases and resets tracking. A busy socket or stalled loop can delay safety deadlines. Local reset cannot prove repeat stopped. See `devices/roku.py:342-362`, `devices/roku.py:456-527`, `devices/roku.py:612-655`.

**Reported equipment evidence.** Sunroom testing observed keydown, local extension, reversal and idle release, with roughly 113–114 ms initial downs versus 0.7 ms extensions in one investigation (`/docs/FIRMWARE_NETWORK.md:1860-1875`). Preserve release ownership and bounded retries.

**Owner decision.** David deliberately selected fixed braking after adaptive braking gave unsatisfactory results on the equipment. Use the fixed 100 ms idle release as the Linux baseline. Validate that behavior across input speeds and queue delays. Before Linux Roku work, review the original implementation and historical hold, release and recovery tests. David wants to retain the adaptive demand-braking algorithm above as a small, selectable, independently testable policy if it adds no material complexity to fixed braking. It adjusts key-release timing, unlike Denon discrete-command spacing. Future models may benefit. Improved responsiveness on existing hardware has not been demonstrated.

## Denon AVR

`devices/denon.py:41-65`, `devices/denon.py:94-126` (TCP_COMMANDS), `devices/denon.py:315-511` (connect and close), `devices/denon.py:519-709` (adaptive pacing and send_command), `devices/denon.py:716-820` (poll_rx).

- Exact GET `/goform/formiPhoneAppDirect.xml?<command>` maps to ASCII `<command>\r` on TCP 23, ignoring the HTTP port. MVUP and MVDOWN adjust master volume. Enabled extended mappings are MUON, MUOFF, MSQUICK1, MSQUICK2, MSQUICK3 and MSMOVIE. Other HTTP stays HTTP. The generic HTTP description in `/docs/CONFIGURATION.md:507-511` misses this Custom Action optimization. The mixed recipe sends Roku Home, waits 3000 ms and then requests a Denon preset (`/recipes/david-roku-denon-starter.json:130-174`).
- **Owner decision.** David confirmed that routing matching Custom Action steps over TCP was an intentional production optimization and that he successfully tested it on the receiver. Preserve this route so those steps can reuse the persistent connection and its pacing instead of opening a separate HTTP connection for each step.
- One persistent receiver socket. Reuse by IPv4 host even across HTTP port changes. Cancel a mismatched connector and retire the old receiver on switch. Establish cooperatively with 1 s deadline, register for read/error polling, use 1 s socket timeout. Unready or connecting leaves work queued. Successful sendall accepts immediately. Connect, send or receive failure closes and resets timers and history. Reconnect on subsequent work. Cancellation alone drops only unfinished establishment. A failed send may have delivered some or all bytes. Preserve no replay.
- Readiness compares monotonic time against the next allowed send. Schedule **after** successful transmission, using consecutive observed enqueue timestamps for the curve. Normal spacing 50 ms, fast floor 25 ms, attack 80 ms, reset threshold 200 ms. For increasing same-direction intervals d below 80 ms let k = min(60, floor(80−d)) in whole ms. Subtract floor(25,000,000 × k² / 3600) ns from 50,000,000 ns. Thus 20 ms gives 25 ms and 50 ms gives 43.75 ms. Intervals 80 ms to below 200 ms already give normal spacing. First, missing, non-increasing, reversed or ≥200 ms samples use normal spacing. Non-volume commands clear volume history and schedule 50 ms. Preserve input timing through backlogs and retune on equipment.
- Every 50 ms when connected, check readiness without waiting. Drain up to eight 256-byte reads, rechecking readiness, then restore timeout. Errno 11/35 ends draining, zero bytes signals closure. Production counts and discards status. A diagnostic sends `MV?\r`, splits on CR and collects numeric MV suffixes without reliable request correlation (`/firmware/tests/test_denon_tcp.py:50-74`). Do not infer verified state from a read boundary. Draining followed a reported heavy-volume freeze (`/docs/FIRMWARE_NETWORK.md:1164-1207`). Causation remains uncertain.

## LG webOS

### Identity, registration and assisted pairing

`devices/lg_webos.py:101-151` (manifests), `devices/lg_webos.py:543-568`, `devices/lg_webos.py:644-704` (open), `devices/lg_webos.py:938-1000` (registration), `devices/lg_webos.py:1469-1557` (resolution and readiness).

Control opens at `/` on IPv4, default WS 3000. Only port 3001 selects WSS for control and pairing. No automatic downgrade. Runtime identity is normalized endpoint plus key. Empty, whitespace-only and starter placeholder keys fail runtime resolution. WSS loads the bundled CA, supplies server name `LGE TV SSG` and disables hostname checking. Runtime connections can share a TLS context. Reevaluate trust and identity verification on Linux before using credentials. Plain WS exposes credentials to the network.

Send a JSON text object with incrementing `id` of form `clonker-<n>`, `type` register and a payload containing `pairingType` PROMPT and manifest. Runtime adds `forcePairing:false` and `client-key` from private configuration. Wait for type registered, fail on error. Registration checks type without matching ID. Ordinary WS uses a shorter manifest. WSS and **all forced pairing** use the larger manifest with signed section and media input permission. Preserve these tested combinations pending evidence about minimum permissions.

1. CONFIG exposes POST `/api/pair/begin`, `status`, `take` and `cancel` under the same prefix. One session, matching session ID after begin, 512-byte request limit, 250 ms poll and 60 s session lifetime. Saving is blocked during pairing.
2. Begin rejects an existing pairing connection, pending SSAP or setup. It closes runtime resources and sends register with `forcePairing:true` and no key. Allow 45 s after sending for TV approval. Error, timeout or missing key fails. Approved means a nonempty string in registered payload field `client-key`. Pairing blocks ordinary LG readiness.
3. Take once into the editable field. Only explicit configuration save persists and activates it. Discard temporary data on take, cancel, expiry or CONFIG exit. Manual entry also works. Keep raw responses, keys and backups private. Both TVs reportedly retained old keys after new pairing. Do not assume this on another set.

See `devices/lg_webos_pairing.py:26-28`, `devices/lg_webos_pairing.py:124-282`, `net/web.py:260-456`, `net/web.py:658-670`, `device_config.py:176-183`, `device_config.py:858-953`, `/docs/CONFIGURATION.md:1008-1039`.

### Wire and reply contracts

- Upgrade using HTTP/1.1 GET with Host including port, Upgrade websocket, Connection Upgrade, random 16-byte base64 Sec-WebSocket-Key and version 13. Client checks for 101 in the status line within 4096 header bytes and preserves trailing data. It does not validate Sec-WebSocket-Accept here. Require proper handshake validation in future experiments.
- Send final masked frames with random four-byte mask, text opcode 1, short or 16-bit length. Outgoing payload limit 8192 bytes, incoming frame including header must fit 8192. Reject fragmented, reserved-bit, masked server or 64-bit-length frames. Control limit 125 bytes. Echo PING data in PONG, tolerate PONG, retire on CLOSE or unsupported opcode. Read budget four 256-byte reads and LG processes up to eight frames per connection per maintenance pass. These are local limits. See `net/websocket.py:32-43`, `net/websocket.py:99-251`, `net/websocket.py:410-462`, `net/websocket.py:600-653`.
- SSAP text is `{"id":"clonker-<n>","type":"request","uri":"ssap://<service>/<operation>"}` with optional object field `payload`. Prepared command fragments get fresh IDs. Track up to eight outstanding requests. On control, match response/error by ID, reject type error or explicit payload returnValue false. Ignore unrelated replies. A missing returnValue alone does not fail. Check deadlines after servicing incoming frames. A response is protocol evidence only.
- For the first pointer operation drain pending requests, then request `ssap://com.webos.service.networkinput/getPointerInputSocket`. Match ID, check result and parse payload socketPath. Require ws or wss, same host and a slash, port 1–65535 or scheme default 80/443. Open that returned path separately using its scheme. No second register. Send literal UTF-8 `type:button\nname:<BUTTON>\n\n`. Config permits up to 64 uppercase letters, digits, underscores or hyphens. Pointer text is discarded, no per-button acknowledgement. An existing pointer can operate alongside pending SSAP subject to readiness.

See `device_config.py:258-312`, `devices/lg_webos.py:857-936`, `devices/lg_webos.py:1003-1036`, `devices/lg_webos.py:1522-1589`, `devices/lg_webos.py:1664-1806`.

### Timing, retention and failure boundaries

`devices/lg_webos.py:44-116` (policy), `devices/lg_webos.py:770-824` (open retry), `devices/lg_webos.py:1042-1180` (runtime setup), `devices/lg_webos.py:1191-1263` (close), `devices/lg_webos.py:1436-1465` (expiry), `devices/lg_webos.py:1592-1750` (execute), `devices/lg_webos.py:1753-1924` (maintenance).

| Phase | First-generation policy |
| --- | --- |
| Setup | Lazy control then pointer as needed. Normally each role gets 1.5 s WS or 10 s WSS based on control port. WSS TCP budget 4 s. Setup resumes for matching identity and kind. Registration and discovery can still block. |
| Control connect recovery | One eligible WSS open retry after 500 ms within original deadline. Requires connect-stage OSError 116 or 119, successful cleanup and at least 4 s remaining before scheduling. |
| Pointer connect recovery | No direct open retry. Once only, for WSS pointer connect 116/119 with live WSS control, no pending requests and successful socket_setup retirement, close both, wait 500 ms and rebuild control and rediscover pointer under one fresh 10 s budget. Disable nested retry. |
| Runtime | WS sends directly. WSS resumes a pending write for matching identity and command. TX budget 1.5 s, WSS write timeout 1 s and shared send throttle 50 ms. SSAP response deadline 1.5 s after transmission. Sequence waits start at transmission. |
| Maintenance | Skip reads during pending send on that connection. WS receive interval 20 ms, WSS control 20 ms while awaiting replies and 500 ms idle, pointer WSS 500 ms. Protocol handling budget 0.5 s. No periodic application keepalive. |
| Retention | Outside setup/write, WS pointer expires at 10 s idle. Idle control waits for pending replies and retires its child too. WSS 25 s idle retirement is disabled. CONFIG entry or a different selected room in RUN can retire WSS when queue, setup, write and pending replies are clear. Pointer activity refreshes WSS control. |
| Failure | Endpoint/key replacement waits for pending replies. Close detaches setup/write, retires pointer then control, releases shared context after last connection and abandons pending IDs. Cancellation closes active setup/write. Execution error or maintenance fault with outstanding work propagates failure. Idle poll faults clean up locally. No command replay. |

Keep setup recovery distinct from uncertain transmission. Retry eligibility is experimental. Two observed replacement attempts also failed (`/docs/FIRMWARE_NETWORK.md:4276-4279`). Reevaluate error numbers, poll rates, throttle and retention separately.

### Picture Cycle is menu navigation

Both `/recipes/david-lg-webos-starter.json:140-199` and `/recipes/david-roku-denon-starter.json:218-277` define the Den sequence. Sunroom appears in `/recipes/david-lg-webos-starter.json:341-381` and `/recipes/david-roku-denon-starter.json:490-530`. Numbers are waits **after** each accepted step in ms. All named buttons use the pointer.

| Environment | Ordered steps |
| --- | --- |
| Sunroom G1 (2021), WS 3000 | MENU 500 → RIGHT 250 → ENTER 250 → RIGHT 500 → MENU 0 |
| Den C6H (2026), WSS 3001 | Launch 750 → DOWN 250 → DOWN 250 → ENTER 500 → RIGHT 750 → BACK 250 → BACK 0 |

Launch uses `ssap://system.launcher/launch` with `{"id":"com.webos.app.quicksettings"}`. G1 assumes Quick Settings closed. C6H explicit launch reportedly gave a more consistent starting point than MENU from HDMI and Home. Subsequent steps assume focus, menu layout and timing allow reaching Picture Mode, advancing once and exiting. Interleaving, firmware changes or partial failure can leave a different UI. Inspect and restore before manual retry. No rollback or direct picture-state confirmation. See `/docs/CONFIGURATION.md:513-562`, `/docs/FIRMWARE_NETWORK.md:2382-2385`.

The LG starter also maps wake, `ssap://system/turnOff`, `ssap://audio/setMute` with boolean mute, audio volumeUp/volumeDown and UP/DOWN/LEFT/RIGHT/ENTER/HOME/BACK. Playback and skip buttons are blank (`/recipes/david-lg-webos-starter.json:20-135`, `/recipes/david-lg-webos-starter.json:221-336`). The older experimental Den entry in `/docs/FIRMWARE_NETWORK.md:2337-2340` predates operational WSS (`/docs/FIRMWARE_NETWORK.md:3319-3321`). The starter contains both rooms despite `/recipes/README.md:23-29`.

## Gremlin evidence and limits

The virtual-input application driver used production scheduling (`/firmware/tests/system/test_app_driver.py:1-40`). Project records report a physical Den picture change in G1C. All six initial G1D mixed runs failed. The script included Roku but no Denon activity. See `/docs/CURRENT_INVESTIGATION.md:85-153`, `/docs/CURRENT_INVESTIGATION.md:185-214`.

- Classic runtime ENTER returned 59/59 bytes after about 9997.7 ms and then failed the post-I/O deadline. Upgrade during first DOWN returned 151/151 after 9997.804 ms followed by a native receive error without a Clonker deadline flag. A full return count cannot establish remote effect. The detector checks fresh, distinct failed runtime write or upgrade evidence at ≥9000 ms. Optional recovery mode is set to none (`devices/lg_webos.py:1308-1366`).
- GH23A was a separate pointer tls_wrap MemoryError in about 48 ms. Earlier G2D runs completed where later-starting G2C failed despite matching initial heap readings. Timing or prior activity could influence failures. No common cause or Linux cure follows. See `/docs/TCP_GREMLIN_INVESTIGATION.md:4720-4737`. Leave allocator and platform workaround analysis to Assignment 004.

## Proposed standalone Linux validation, in order

These are experiment designs only. Test citations identify existing scenarios inspected as source, without claiming passes. Record trial counts and failures by model, firmware, transport, session age and stage. Use monotonic start/end times, deadline overshoot, bytes attempted/returned, redacted request IDs, reply latency, close outcomes, open socket counts and independently observed effects. Exclude registration data, raw responses and private destinations.

1. **Prioritize LG WSS with WS control trials.** After platform validation, isolate each TV. Establish known UI and pair separately. Exercise approve, deny, timeout, cancel, take once, unsaved edits, save/restart and invalid key. Verify failure without silent fallback. Compare cold control-only, first pointer discovery, then warm reuse. Count SSAP sends/replies and pointer sends as in `/firmware/tests/test_lg_custom_action.py:273-283`. Observe actual focus, one mode change and exit from HDMI and Home. Model and transport vary together, so use a controlled peer for same-workload WS/WSS comparisons.
2. **Reproduce and isolate.** Repeat early and delayed first cycles at roughly 17 and 61 s uptime. Compare immediate repeat, idle just below/above 10 and 25 s, five-minute idle, forced retirement and fresh process. Change one factor per series. Check ping servicing, stale peer close, room/config retirement, rediscovery and next independent command. Track long sends separately from fast setup failures. A clean series bounds observed incidence only.
3. **Inject faults on a controlled peer.** Delay connect, TLS, upgrade, registration and discovery independently. Return wrong host, malformed frames, rejected, missing, late and out-of-order replies. Drop before write, mid-frame and after full receipt before response. Compare peer capture with local deadline and classify unknown delivery. Require bounded setup attempts, no replay, released resources and successful fresh work. See `/firmware/tests/test_lg_failure_recovery.py:369-455`, `/firmware/tests/test_websocket_failures.py:412-536`.
4. **Generic transports.** Capture exact HTTP bytes, partial writes, split status, non-2xx, conflicting lengths, truncation, server close and stale reuse. Verify clean next connection and independent transient traffic (`/firmware/tests/test_http_transport_recovery.py:483-701`). Simulate TCP refusal, delayed completion and cancellation. Capture UDP locally, verify all 102 bytes, invalid inputs, short send and cleanup before a separate standby wake trial (`/firmware/tests/system/test_typed_adapters.py:827-925`).
5. **Roku.** Use a recording peer before equipment. Check press/release around 250 ms, room switch, queue saturation, same and competing keys, fixed 100 ms idle release after slow and fast bursts, reversal and both caps. Lose down response and fail up once then three times. Check no early retry, exact attempt counts, abandonment and later recovery (`/firmware/tests/test_roku_keyup_retry.py:45-112`). On hardware start at safe volume with an independent stop control. Measure overshoot and release lateness.
6. **Denon.** Check that matching Custom Action steps reuse the receiver socket and unmatched requests use HTTP. Replay 20, 50, 80 and 200 ms input gaps with delayed dispatch, missing timestamps, reversal and intervening mute. Compare actual completion-to-next-send gaps to formula. Split/coalesce unsolicited CR reports, flood, close mid-write and switch receivers. Check maintenance fairness, no duplicate increment and independent volume observations at safe levels (`/firmware/tests/test_denon_adaptive_pacing.py:115-465`, `/firmware/tests/test_denon_rx_maintenance.py:355-449`).
7. **Combined only after isolation.** Reproduce G1D first, then add Denon traffic, held Roku keys and room/config transitions separately. Measure input gaps, late releases, starvation, cancellation of unrelated work and leaked sessions during a stalled LG write. Decide ordering scope, verified-state criteria and useful retention times from results before integration.
