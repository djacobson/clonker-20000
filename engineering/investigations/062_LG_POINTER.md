# 062 — LG pointer | The Gremlin’s Natural Habitat

**Proposal for David’s review.** Keep a registered control session and
at most one subordinate pointer per active LG destination. Give discovery
the same reply handling as other SSAP requests. Start conservatively with
ordered cold discovery and qualify overlap separately. The most important
test is loss of ownership between discovery and the next button.

Source review only. No implementation, new measurements, equipment
authorization or change to [accepted decisions](../decisions/APPLICATION_ARCHITECTURE.md).
[061](061_LG.md#owner-pi-closeout) closes controlled registration work.
The production two-socket lifecycle and application workload remain open.

## What the firmware actually did

Use [052](052_LG_WEBOS.md)'s [10000 tree c908b67f390159556c0a7476a84d5857f9ce0511](https://github.com/djacobson/clonker-10000/tree/c908b67f390159556c0a7476a84d5857f9ce0511).
LG below means [firmware/clonker/devices/lg_webos.py](https://github.com/djacobson/clonker-10000/blob/c908b67/firmware/clonker/devices/lg_webos.py).
Additional historical revisions consulted include the retention change
[210d335](https://github.com/djacobson/clonker-10000/commit/210d335),
selective policy [4a58204](https://github.com/djacobson/clonker-10000/commit/4a58204)
and setup correction [b0d8c82](https://github.com/djacobson/clonker-10000/commit/b0d8c82),
and slower idle polling [45bf9f2](https://github.com/djacobson/clonker-10000/commit/45bf9f2).
Linux baseline throughout is 20000 main `9678fbdaa307409557d0c77fb02947e39eeb9dcb`.

### Three coupled choices

1. **Who consumes the next reply?** LG 857–870, 926–1036, 1528–1559,
   1664–1806. A saved key registered control at / using the transport’s
   manifest. Each request got a new clonker-N ID. Normal polling matched
   response/error frames against up to eight pending IDs with 1.5 s
   response deadlines. Cold setup instead sent a request to
   `ssap://com.webos.service.networkinput/getPointerInputSocket` and read
   control directly until its own ID arrived. It counted and discarded
   everything else. Readiness deferred cold work and discovery asserted
   an empty table. Thus a pending reply could otherwise be lost (code
   inference). Warm input used another socket, installed no reply ticket
   and left polling in charge. Capacity, endpoint/key and single unfinished
   transmit gates still applied. This was overlap with outstanding replies,
   no evidence of simultaneous application writes or a TV drain requirement.
2. **What counts as use?** 210d335 introduced a longer WSS lifetime
   (then 60 s) and explicitly kept the pair warm. On complete pointer
   transmission LG copied child activity to the WSS parent. Parent expiry
   also closed the child because independent survival was untested
   (1436–1468). Otherwise navigation alone could lose the pair mid-use.
   This was a local bookkeeping update. It sent no parent heartbeat and
   proved nothing about peer liveness. The update survived the later
   disabling of timed WSS retirement.
3. **When was memory worth reclaiming?** WS kept 10 s idle expiry.
   WSS retained a disabled 25 s threshold. [TCP history](https://github.com/djacobson/clonker-10000/blob/c908b67/docs/TCP_GREMLIN_INVESTIGATION.md)
   §17 explicitly tested voluntary retirement as a trigger. FR78–80 still
   stalled, including on previously successful sockets. §§45.1–4 and LG
   1809–1924 document a separate choice. Release quiet WSS resources
   and SSL context on leaving the owning room in RUN or once on CONFIG
   entry. Include setup in detecting WSS, defer through queued work,
   setup, transmit and pending replies. CONFIG could establish new sessions.
   FR132/133 showed clean releases, including 730 empty reads in 733
   attempts in FR133. FR134 still failed after clean retirement.
   Avoiding repeated secure setup while shedding idle TLS maintenance
   when unlikely to be needed is a reasonable interpretation. Neither
   an optimum interval nor a WS protocol difference follows.

### Failure evidence to keep separate

| Signature | Evidence and limits | What to record on Linux |
|---|---|---|
| Classic native TCP send stall under WSS | TCP history §§17, 43, 45.9. Approximately 10 s during pointer upgrade or an established write. Also PONG and launcher traffic. Full byte counts could precede a deadline or receive error. | Role, stage, monotonic elapsed, overdue timers, peer receipt where controlled, next error. A buffered asyncio send cannot measure the underlying native call directly. |
| GH22C | [Execution context](https://github.com/djacobson/clonker-10000/blob/c908b67/docs/PYTHON_EXECUTION_CONTEXT_INVESTIGATION.md), lines 18–168. Fast discovery write EINVAL (22) after launch, sensitive to wrappers. PYSTACK 2048/4096/2048 failed/passed/failed. Larger stack mitigated this signature only. | Preserve errno, call stage, timing and workload. Avoid inferring a stack fault from errno alone. |
| GH23A | Same record 319–351 and TCP history §§46–47. Second TLS wrap raised MemoryError in tens of milliseconds after control succeeded despite reported free heap. | Separate second-open allocation from send and verification. Capture concurrent allocations and cleanup. Free heap cannot identify the allocator. |

Owner experience was exceptionally reliable on Sunroom G1 WS and
intermittently poor on Den C6H WSS. Equipment and recipes also differ.
In [firmware/tests](https://github.com/djacobson/clonker-10000/tree/c908b67/firmware/tests)
compare test_lg_gremlin_hunt.py (setup, idle, prime), test_lg_webos_rx_dual.py
(two-channel polling) and test_lg_dispatcher_lifecycle.py (action counts
and resource drain). Standalone work generally struggled to reproduce the
classic failure. Restoring application scheduling and constrained runtime
context helped. [Frozen G1D](https://github.com/djacobson/clonker-10000/blob/c908b67/docs/CURRENT_INVESTIGATION.md#6-frozen-g1d-reference-reproduction)
on **Den** included initial idle, Roku and Picture Cycle. First six runs
gave four classic stalls (including ENTER and DOWN upgrade) and two GH23A.
This selected workload gives no household failure rate. Import, timing and
memory interventions changed outcomes inconsistently. Root cause remains
open. Linux registration and standalone endurance cannot establish a cure.

### Disposition matrix

Evidence references use the pinned tree. Reasons inferred from behavior
are identified above or described as hypotheses.

| Problem and historical response | Disposition and Linux rationale | Remaining question |
|---|---|---|
| Authenticate before acquisition. LG 938–1135 matched discovery ID, rejected error/false, extracted payload.socketPath and upgraded separately without a second register. | Preserve. Request only through registered control. Never send a key to the child. | Returned fields and path lifetime per model? |
| Constrain redirection. LG 1017–1036 required ws/wss, same host, slash and port 1–65535 (defaults 80/443). Parent 3001 selected TLS. Child scheme came from URL independently. | Preserve destination binding and tighten scheme/port checks below. Historical parser alone permits downgrade. | Which child ports actually occur? |
| Avoid reply theft and stale reuse. Global control/pointer, endpoint/key checks, increasing IDs and coordinated close (LG 1191–1264, 1528–1664). | Simplify using Linux capabilities. One reader, bounded tickets, explicit generations instead of implicit socket identity. | Can cold overlap safely improve latency? |
| Avoid duplicate input. LG 1560–1728 retained one partial frame and resumed the same mask, payload and ID. | Preserve single writer and delivery classification. Library owns partial writes. | Where does interruption first become observable? |
| Keep a useful pair warm while bounding idle cost (§§17, 45). | Reconsider through qualification. Track pair use separately from actual I/O. Compare retained and expired pairs on both sets. | Peer idle limits and Pi cost? |
| Release scarce WSS resources across room and CONFIG transitions (§45). | Retire unconditional platform-specific reclamation triggers in the proposal. Preserve deferred cleanup for active work. | Does measured CONFIG or multi-room pressure justify selective release? |
| Handle transient setup failure. LG 770–824, 1137–1180 allowed one qualified connect retry or one fresh pair after pointer connect errors 116/119, clean close and no pending work for pair rebuild. | Retire errno recipes, 500 ms settling, TCP priming and context resets. Preserve bounded pre-send recovery and close evidence. | Is even one immediate reconnect beneficial? |
| Fit runtime and bound polling. firmware/clonker/net/websocket.py 99–251, 329–462 and LG 49–82, 871–937, 1753–1806 used manual masking, buffers, cached bytes, paced sends and demand-driven reads. | Simplify using Linux capabilities. Native framing, flow control and event-driven I/O. Retire 50 ms TCP pacing, specialized caches and empty polling. Keep finite limits. | Burst fairness and backpressure under load? |
| Heap and execution sensitivity (GH trials above, LG 815–823). | Retire forced GC, import sequencing, PYSTACK tuning and experimental runtime interventions. Keep ordinary GC per [055](055_TRANSPORT_CLOSEOUT.md). | Integrated memory plateau and scheduling tails? |
| Preserve recipe order and allow independent work. firmware/clonker/actions.py 284–548, 569–598 advanced after transmission, waited then requeued. Async failure could discard unrelated tasks. | Preserve waits, captured targets and transmitted prefix. Simplify failure scope to affected work with existing dispatcher ownership. | How to surface a negative reply after continuation? |

## Linux inventory and proposed ownership

* [LG](../../clonker/devices/lg_webos.py) already supplies destination,
  _trust, unique registration IDs, validated registration, busy exclusion,
  rejection latch and Adapter.registered() with a generation scoped to
  the context. Keep that interface and the separate CONFIG pair() flow.
  Hold the context inside the adapter across commands. Today it supplies
  no retained pointer, runtime SSAP demultiplexing or retirement policy.
* [open_channel](../../clonker/net/websocket.py) owns direct connection,
  upgrade, framing, protocol controls, 8192-byte messages, queue limit 4,
  write limit 8192, finite loop deadlines, classified Failure and shielded
  close with abort fallback. No proxy, redirects, compression, automatic
  pings or retry. Reuse for both roles. is_open is a snapshot.
  closed_normally and close failure are separate evidence. During primary
  failure the transport may only warn about failed cleanup. Qualify this
  path before relying on automatic replacement. If necessary seek review
  for a narrow generic cleanup outcome, never inspect private sockets in LG.
* [056](056_LG.md), [Peer and Session](../probes/simulated_lg.py) and
  [test_lg](../probes/test_lg.py) already exercise opaque queries, reply
  routing, cold exclusion, disconnects, identity, redirects and cancellation.
  Experimental Session uses its own connection helpers, same-port policy,
  a pending map and broad retirement. Extend Peer with delayed discovery,
  alternate listeners and generation-specific counters. Run the production
  adapter against it. Avoid copying probe transport or promoting fixtures.
  Reuse [native identity](059_NATIVE.md) and [registration](060_LG.md)
  fixtures and gates.
* [Router](../../clonker/device_router.py) currently serves Denon/Roku.
  Later bind one LG owner per configured destination in the active snapshot,
  shared across room aliases. Reject conflicting credentials for one target
  before admission. Dispatcher orders work. LG chooses eligibility,
  budgets, retention and recovery. No global network lock or second queue.

## Proposed session contract

### Cold acquisition and security

1. On eligible demand enter registered() with the stored credential.
   Keep existing setup limit and credential rejection behavior. No implicit
   pairing. Capture snapshot, endpoint, parent generation and a fresh child
   attempt number. Allow only one discovery/open in flight.
2. After registration transfer control receive ownership to one reader.
   Reserve a bounded ticket **before** sending the JSON text request with
   fresh string ID, type request and the URI above. Key by generation and
   ID, retain operation, deadline and completion owner. Start with eight
   slots. Remove exactly once on result, expiry, retirement or cancellation.
   Ignore and count unknown, stale, duplicate and unsolicited replies.
   Require matching response type, object payload, no negative returnValue
   and nonempty string socketPath. Fail matched errors immediately. Reject
   malformed JSON, duplicate keys or ambiguous envelopes. Never let a
   discovery path satisfy a different operation.
3. Treat the response as untrusted routing input even after authentication.
   Parse once, first rejecting controls, whitespace, backslashes and
   fragments. Require absolute ws for configured WS or wss for WSS,
   canonical configured IPv4, no credentials, DNS names or alternate
   authority syntax, explicit decimal port 1–65535 and slash path.
   Propose a positive list of reviewed child ports per scheme/device,
   independent of parent port. Until evidence exists, use only controlled
   listener ports in simulation. In a separately approved equipment step
   record scheme, host-match and port only, stop before dialing unreviewed
   ports. Review omitted ports or scheme differences before expanding policy.
   Same host alone permits reaching unrelated services.
4. Build the direct URI from trusted authority and original path/query
   suffix. Never decode, reorder, normalize escapes or follow redirects.
   Test the actual upgrade target including repeated query keys. Reject
   representations the library cannot preserve. Never log URI, raw
   exceptions, payload, tokens, keys or peer reasons.
5. For each WSS handshake apply the [approved identity policy](../decisions/APPLICATION_ARCHITECTURE.md#lg-tls-service-identity)
   through LG _trust and server_hostname `LGE TV SSG`. Keep SSG-only
   STRICT/PARTIAL_CHAIN, required certificate and hostname checks with
   approved CN fallback. No weaker retry, global exception or downgrade.
   This verifies service identity at a configured address. Another valid
   TV there could pass. WS has no cryptographic peer protection. Stop on
   address uncertainty. Upgrade once without another register. Discard
   path after use and recheck ownership before publishing the child.

### Operation, invalidation and recovery

| State or event | Proposed action |
|---|---|
| Registered, no child | Initially defer discovery behind prior SSAP replies within the operation deadline. Keep reading and prevent later work overtaking. Compare interleaving via the same reader. A successful routing experiment alone cannot prove that a launch has taken effect. |
| Pair ready | Serialize application sends per LG owner, releasing the writer after local completion. Permit warm buttons with outstanding control replies. No concurrent readers per socket. Drain bounded child input for closure and protocol health, never as button confirmation. Yield during bursts. |
| Child lost or second open failed | Revoke child attempt, close child scope and discard path. Keep healthy control and unrelated tickets. Next eligible intent discovers afresh. Start with no automatic retry. Compare one fresh discovery only for proven pre-button failure within original budget after verified cleanup. Stop on security failure. |
| Parent lost, invalid control stream or replaced identity | Fence generation first, invalidate child and all tickets, stop writers, join tasks and exit child then parent scopes even after child failure. Next independent intent registers afresh only after drain. Never adopt an old child. |
| Matched SSAP rejection or missing response | Fail affected operation, expire ticket and ignore late replies. Preserve healthy connection for isolated command rejection. Retire suspect control on loss of protocol integrity. Distinguish stored-key rejection from command error. |
| Cancellation or timeout | Before writer entry report unsent. Once send starts classify interruption as uncertain unless completion was recorded. Leave affected channel scope on I/O failure, propagate cancellation after protected cleanup. A ticket wait timeout alone need not cancel shared reader I/O. |
| Cleanup overdue or unresolved | Revoke admission and retain owner accounting. Report primary and cleanup outcomes separately. Require confirmed task termination and channel retirement before successor writes. Escalate unresolved ownership through existing shutdown path. A generation check cannot retract bytes already submitted. |

Check owner and attempt after each suspension that can race replacement,
immediately before writing and before publishing results. Old callbacks
may only release their own resources. Use absolute loop.time() deadlines
including queueing for the writer, drain, registration, discovery, upgrade
and send. Cap each stage by remaining operation budget. Give cleanup its
own bounded allowance within application retirement. Use finite receive
deadlines aligned with session maintenance. Account for the transport
contract requiring scope exit on receive failure. Avoid periodic timeout
polls that accidentally retire warm sockets. Measure before fixing values.

### What the user can infer

* **Local send** completes one UTF-8 text message
  `type:button\nname:<BUTTON>\n\n` with real LF separators. Validate
  supported names before formatting, exclude line injection. Record local
  completion time immediately. No pointer acknowledgement exists here.
* **Correlated SSAP response** supplies a protocol result for one request,
  including discovery. It cannot confirm a button or a visible menu.
* **Observed action** requires independent equipment evidence. A successful
  send followed by disconnect can leave physical state unknown. Never
  replay uncertain input, retry a transmitted step or restart a recipe.

[Historical recipes](https://github.com/djacobson/clonker-10000/blob/c908b67/recipes/david-lg-webos-starter.json)
show why this matters. Den launches Quick Settings, waits 750 ms then
DOWN, DOWN, ENTER with intervening waits. G1 begins MENU then waits
500 ms before RIGHT. Preserve v5 step timing from local completion,
tail continuation and same-owner order via [actions](../../clonker/actions.py)
and [Dumb Queue](../../clonker/dumb_queue.py). Record transmitted prefix,
uncertain step and skipped suffix. Stop remaining dependent steps on known
failure. A late failure cannot undo steps already sent. Preserve unrelated
work and owed releases. Keep commanded predictions distinct from state.

### Lifetime across application events

Record last application use of the pair (including successful buttons),
per-role I/O and pending deadlines separately. Protocol traffic must
not keep an abandoned session indefinitely. Compare bounded idle retention
with child-first expiry and pair expiry at matched uptime. Measure cold
cost, reconnect failures, idle CPU and sockets. Protect setup, writes,
pending responses and admitted continuations. Never extend a response
deadline for pointer activity.

Keep healthy sessions through ordinary room changes and RUN/CONFIG
transitions unless measurements justify reclamation. Preserve captured
destinations. Test Remote must use normal dispatch. Exclude competing LG
work during pairing and quiesce the target before explicit pairing.
Keep visit cancellation and Save rules. For changed configuration or
shutdown follow [main](../../clonker/main.py) retirement, stop admission,
drain dispatcher then close router owners against the original snapshot.
No replacement on failed retirement. Leave unchanged saves undisturbed.

## Qualification matrix (future work)

Run controlled cases for WS and verified WSS. Count actual opens, requests,
frames and closes at both ends. Use deterministic barriers at each race,
then repeat with varied scheduling. Keep separate results by stage and set.

| Controlled case | Required observation |
|---|---|
| Cold, then warm burst | One registration, one discovery, exact opaque upgrade target, no child registration, one exact text frame per intent, no extra opens. |
| Pending SSAP before cold | Delay and reorder replies, saturate slots, compare drain and overlap. No stolen tickets, starvation or unbounded wait. Record latency and launch ordering. |
| Warm plus active SSAP | Interleave events, errors and out-of-order responses with buttons and control frames. Preserve send order and independent completion. |
| Destination attacks | Wrong IP, scheme, omitted/invalid/unapproved port, credentials, fragment, malformed authority, redirect. No unauthorized connection or secret in logs. Approved different port succeeds. |
| Child TLS rejection | Valid parent, wrong name, expired or untrusted child. No upgrade or input, no fallback. |
| Stale discovery | Delay past timeout, duplicate ID, wrong generation, cancel during upgrade, replace parent before publication. No stale child or writer. |
| Child loss and allocation failure | Abort child alone, refuse second open or inject allocation failure. No phantom button. Control remains usable when healthy. Verify fresh discovery. |
| Parent loss | Drop during setup, pending response and warm input. Both roles fenced, tickets settled, fresh registration required. |
| Interrupted write | Stall reads and apply bounded backpressure, cancel before/during/after send, drop after peer receipt. Compare classifications with peer counts. Zero replays. |
| Cleanup failure | Delay close, force abort and join faults, repeat cancellation and release old tasks late. No replacement writer while unresolved. Exercise simultaneous primary failure. |
| Churn and idle | Repeat acquire/use/retire including long idle and peer half-close. Check resource restoration and warm versus cold cost. |
| Application integration | Independent Denon/Roku progress and timer probes during stalls. Exercise room departure, RUN/CONFIG cycles, Test Remote, pairing exclusion, unchanged/changed saves and shutdown. No misrouting or leaked owners. |

1. **Simulation** extend [existing cases](../probes/test_lg.py) first.
   Verify the fault and peer counters before interpreting production runs.
2. **Cloud** run applicable matrix against production code, replay 061
   suites and application regressions when integrated. Isolate browser
   port use. Include debug leak checks separately from timing runs.
3. **Pi** repeat controlled gates on the reviewed revision in the qualified
   isolated environment. Record versions, dependency and anchor checks,
   exit status and residual processes. Follow [054](054_PI_TRANSPORT.md)
   and [055](055_TRANSPORT_CLOSEOUT.md) for before/load/drain samples.
   Require restored descriptor, socket, task and owner counts, no resource
   warnings or accumulating tickets. Distinguish kernel TIME_WAIT from
   owned sockets and stable RSS plateau from continuing growth. Record
   CPU, RSS, GC, stage latency distributions, timer lateness and independent
   command progress. Investigate unexplained drift before promotion.
4. **Physical, separately authorized per set and action** first characterize
   discovery privately, then approved upgrade and reversible button with
   screen observation and stop conditions for unexpected UI or identity.
   Later repeat cold, warm, idle and recovery. Stop on uncertain input.
   Do not manufacture destructive faults on household equipment.
5. **Representative endurance after integration** replay both recipes
   repeatedly including third cycle, interrupted sequences, long idle,
   alternating rooms, Denon/Roku traffic, RUN and CONFIG browser load.
   Compare [050](050_PI_SAFARI.md#pre-lg-baseline) and matched quiet runs.
   Revisit the unexplained **105.47 ms Pi scheduling gap** with timestamped
   loop probes alongside stages, GC, resource samples and other device
   latency. Keep [061 cloud callback durations](061_LG.md#cloud-evidence)
   separate. No cause assigned. Report duration, cycle counts, failures,
   screen observations and exposure limits even on clean runs.

## Decisions requested and sequence

David’s approval is requested for the following proposals before adoption.

1. Accept adapter ownership, generation fencing, single reader and ordered
   writer. Next qualify controlled discovery using existing peers. Compare
   drain with correlated overlap before relaxing the conservative gate.
2. Approve the destination rules and how to obtain the child port list.
   If actual authorities remain unknown, isolate discovery-only equipment
   review before authorizing child connections. Keep approved TLS unchanged.
3. Approve child-local recovery, initial zero retries, no uncertain replay
   and measured retention. Combine production lifecycle implementation
   with its cloud fault regressions after discovery review. Resolve cleanup
   observability before enabling replacement. Select budgets from evidence.
4. Review cloud results, then Pi results independently before physical
   pointer approval. Never combine equipment authorization with automated
   acceptance. Decide on retention and any pre-send retry after comparisons.
5. Migrate commands and Custom Actions together with timing and late-error
   tests. Review failure propagation before router, dispatcher, Dumb Queue,
   lifecycle and Test Remote integration. Combine those integration checks
   around one real application harness. Keep representative endurance a
   separate gate. Later work can cross chapter boundaries.
