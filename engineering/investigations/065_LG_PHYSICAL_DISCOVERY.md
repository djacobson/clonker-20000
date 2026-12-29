# 065 — Physical LG pointer endpoint discovery

Chapter 12 · The Gremlin’s Natural Habitat · **Physically qualified for discovery only**

GitHub main `8159d0bd35420af53507bc7d7d42f1e95e02dd2d` is David’s
merge of [#69](https://github.com/djacobson/clonker-20000/pull/69).
[063](063_LG_POINTER_DISCOVERY.md#owner-pi-closeout) established controlled
correlation. [064 Pi evidence and measurements](064_LG_POINTER_LIFECYCLE.md#owner-pi-closeout)
close controlled lifecycle qualification on both platforms. David’s
December 29, 2026 run at `2f6339a` passed 92/92 executions (91 unique,
34.620 s), exit 0, displayed baselines restored. Simulated overlap saved
59.33 ms. [D1–D15](../decisions/APPLICATION_ARCHITECTURE.md#lg-pointer-ownership)
still require physical coexistence evidence before changing drain.
No Pi, TV, deployment or private configuration work in this review.

## What the old remote establishes

Reviewed Clonker 10000 at
[c908b67](https://github.com/djacobson/clonker-10000/tree/c908b67f390159556c0a7476a84d5857f9ce0511).
The equipment table in docs/FIRMWARE_NETWORK.md §20.6 and
docs/DEVELOPMENT_HISTORY.md lines 5778–5857 identifies **parent** ports.
The shared firmware/clonker/devices/lg_webos.py lines 1003–1036 and
1077 onward derived child transport from the returned scheme. Thus
successful transport observations carry evidence about scheme.

| TV | Physical history and Linux expectation | Child port |
|---|---|---|
| Sunroom G1 | WS 3000 control. WS Picture Cycle and reused pointer commands (about 5–6 ms). Expect ws and matching host. | Unknown |
| Den C6H | WSS 3001 control. Standalone dual TLS success, later WSS Picture Cycle (§20, lines 3741–43). Expect wss and matching host. | Unknown |

The Den lab required extended permissions. Early production failures and
later successes coexist in the record. docs/DIAGNOSTIC_ARCHITECTURE.md
419–441 and 878–901 preserve repeated Den WSS pointer TLS-wrap failures
(GH23A), consistent with docs/CURRENT_INVESTIGATION.md and
docs/TCP_GREMLIN_INVESTIGATION.md. Those Flight Recorder summaries
identify role, transport and stage, without a returned port. No raw
authority series was available in the reviewed checkout. The recorder
implementation is not a capture. firmware/tests/test_lg_webos_lab.py,
test_lg_webos_home.py and test_lg_webos_menu_wss.py could print ports.
No retained output establishing those numbers was found.

Successful shared-adapter discovery implies a host check and slash.
The parser accepted independent schemes and defaulted omitted ports to
80/443. It did not require parent-port equality. Reuse can mean many
commands from one discovery. Neither equality, explicitness, stability
across discoveries nor full Linux path/query compatibility follows.
Beyond transport, no model-specific authority difference was established.
The empty Linux allowlist accepts no physical endpoint. Even with ports
added, universal historical acceptance cannot be shown. Loopback ports
and escaped test targets in 063/064 are fixtures. Confirm once per set
through Linux, with no repeat series or control experiment.

## Probe and controlled evidence

Reuse [discover_lg](../probes/discover_lg.py). The 064 version could
report success despite a host or scheme mismatch, lost omitted-port
evidence and lacked registration timing and target checks. This review
adds the requested structural booleans to D9’s sanitized fields only.
The probe matches an owner-only private profile against exactly one
configured LG destination, validates the saved key before prompting,
then uses production Adapter.session and one drained getPointerInputSocket
through the generation’s request ID and reader. Registration rejection,
a changed key or a prompt stops registration. Den keeps the dedicated
LG anchor, required chain and LGE TV SSG service identity verification
and configured destination. No fallback, redirects or retries.

The evidence parser mirrors _pointer_uri syntax and yields no URI.
It discards the response after extracting fields. Keep these syntax
checks aligned if production changes. No prepare, child open, button,
subscription, launch, power or other command. Production and its empty
allowlist are unchanged. An explicit legal port is evidence only.

Cloud Python 3.12.14, websockets 16.0, cryptography 50.0.0, loopback
permission required. Non-interactive from repository root, no tokens.

```bash
for suite in test_lifecycle test_pointer test_registration; do
  python -B -W error::ResourceWarning -m unittest "engineering.probes.$suite" || break
done
```

Final results 24/24 in 7.384 s, 13/13 in 0.788 s and 26/26 in 3.632 s
respectively (63/63). An initial assertion sampled the peer’s live
registration flag after close. Corrected to sample while discovery
is outstanding. [Lifecycle tests](../probes/test_lifecycle.py) check
WS/WSS authentication, unrelated then matching IDs, one parent upgrade,
no buttons, sanitized fields and restored resources. Negative cases
cover omitted and invalid ports, userinfo, foreign host,
scheme mismatch, malformed escapes, empty query, missing value and
unexpected pairing. Mocked confirmation refusal verifies exact prompt
sequences and no adapter creation. Missing keys stop before prompts.
No physical TTY timing claim. No production or dependency changes
requiring broader application regression.

## David’s Pi runbook (historical)

**Preparation only.** Use a private Bash TTY on the quiet ARM64 Zero 2 W.
Disable tracing, recordings and debug logging. Keep private paths and
process listings out of screenshots. Use the existing lgqual layout and
[056 profiles](056_PI_RUNBOOK.md). No edits, install, service start or
deployment. Enter the reviewed 065 branch head (40 lowercase hex digits)
then the absolute existing private v5 primary filename, both hidden and
untimed. Git may separately request ordinary authentication. No TV tokens
or TV access during setup. Abort on any failure or drift. Use a fresh
shell and retain it for the following definitions.

```bash
set +x
Q="$HOME/clonker-20000/lgqual"
P="$Q/env060/bin/python"
read -rs -p 'Reviewed 065 SHA: ' REV; echo
read -rs -p 'Absolute private v5 primary path: ' CFG; echo
check065() {
  [[ "$REV" =~ ^[0-9a-f]{40}$ && "$CFG" = /* ]]
  test "$(git rev-parse HEAD)" = "$REV"
  test "$(git rev-parse --abbrev-ref HEAD)" = HEAD
  test -z "$(git status --porcelain)"
  test "$(dpkg --print-architecture)" = arm64
  test "$(timedatectl show -p NTPSynchronized --value)" = yes
  git rev-parse HEAD
  date -u
  "$P" -I -m pip check
  "$P" -I - <<'PY'
import sys, ssl, websockets, cryptography
assert sys.version_info[:3] == (3,13,5)
assert ssl.OPENSSL_VERSION.startswith("OpenSSL 3.5.10 ")
assert (websockets.__version__, cryptography.__version__) == ("16.0","50.0.0")
PY
  git show af023d55cfcd593fc96f1ad0b965212ec44588ed:engineering/probes/lg_ssg.pem |
    cmp - clonker/devices/lg_ssg.pem
}
(
  set -eo pipefail
  umask 077
  cd "$Q"
  test ! -e src065
  git -C src060 fetch origin refs/heads/assignment-065
  test "$(git -C src060 rev-parse FETCH_HEAD)" = "$REV"
  git -C src060 worktree add --detach ../src065 "$REV"
  cd src065
  check065
)
echo "setup exit $?"
```

Require setup exit 0. Define the following helper once. Definition
makes no connection. Before **each** invocation privately check
`ps -eo pid,comm,args` and service state on the Pi and confirm other
controllers are idle, including Clonker 10000 and any other host.
Stop if a normal Clonker instance or qualification process is active
or exclusivity is uncertain. Privately verify the named profile and
primary correspond to the intended awake set on the trusted LAN.
Do not show keys. Reaching the first token confirms local profile,
destination and saved-key syntax checks passed.

```bash
discover065() (
  set -eo pipefail
  umask 077
  ulimit -c 0
  unset PYTHONPATH PYTHONHOME PYTHONOPTIMIZE SSLKEYLOGFILE PYTHONASYNCIODEBUG
  cd "$Q/src065"
  check065
  timeout --foreground -k 5 100 "$P" -EsBu -m engineering.probes.discover_lg "$1" "$CFG"
)
```

### Common limits and stops for both interactive runs

Each needs David’s separate explicit authorization for that set and
attempt. Enter each exact token with Enter only after its prompt.
No piping or typeahead. START authorizes one connection. Session limit
15 s including setup/registration up to 8 s and discovery up to 5 s.
Allow up to 3 s more for shutdown (2 s join plus 1 s parent retirement).
Watchdog covers the entire probe including prompts, TERM at 100 s,
KILL after 5 s more. Local preflight precedes the watchdog.

Expect no visible change. On a prompt on the TV, unexpected UI or
control activity, interrupt with Ctrl-C and never approve pairing.
Stop on wrong target, missing key, authorization failure, timeout,
TLS or registration error, malformed reply, unexpected authority,
missing evidence or cleanup doubt. Never retry or continue automatically.
A different explicit port can pass syntax. Flag it for review and stop.
No physical port has been approved, including either parent port.

Expect an endpoint JSON event followed by retirement. Require matching
expected_scheme and scheme, host_match true, numeric port, path_ok true
(slash and valid ASCII path/query including escapes), query_present
either boolean and policy_except_allowlist true. registration_ms includes
parent opening through authenticated session readiness. discovery_ms
runs through correlated reply. Retirement must show cleanup retired,
restored true (same descriptor count, socket identities and asyncio task
set) and elapsed_ms through shutdown. Require exit 0 and privately
recheck processes for no residual probe. A rejected endpoint may show
invalid scheme, omitted or invalid port or false checks, then retirement
and stopped, exit 1. Earlier failure may lack endpoint or retirement.
Any nonzero status including watchdog exit 124 or forced kill is a stop.
Share only target label, sanitized events, status and observations.
Never share private input, addresses, URI, path, query data, key,
payload, tracebacks or peer text. Review before another gate.

### Sunroom G1 only

Interactive, TV on and stable, no dialog. Verify Sunroom WS 3000.
Apply all common limits and stops above. Expect unchanged screen,
ws → ws, port to record, clean retirement and exit 0.
Tokens in order **SUNROOM-G1** within 30 s, **DISCOVER** within
30 s, **START** within 15 s.

```bash
discover065 sunroom
echo "Sunroom exit $?"
```

### Den C6H only

Interactive, TV on and stable, no dialog. Verify Den WSS 3001.
Apply all common limits and stops above. Expect unchanged screen,
wss → wss, port to record, clean retirement and exit 0.
Tokens in order **DEN-C6H** within 30 s, **DISCOVER** within
30 s, **START** within 15 s.

```bash
discover065 den
echo "Den exit $?"
```

## Subsequent gates at review

A. Review each actual scheme, host match, explicit port and structure.
David decides the narrow per-destination policy independently of parent
ports. Resolve omissions or discrepancies before any child access.

B. Separately authorize fresh discovery, validated child upgrade and
retirement per TV. Verify both roles and resource restoration without buttons.

C. Separately authorize a reversible operation from a known state,
observe the effect and restoration, and verify warm reuse without replay.

D. Separately compare drained and outstanding independent read-only
work during discovery. Check correlation, latency, visible behavior
and cleanup. Retain drain pending physical qualification and review.
Keep launch dependencies, eligibility, ordering and settling waits.
No anticipatory preparation, idle timer, catalog, Picture Cycle migration
or application integration.

## Owner physical closeout

David executed reviewed `454b9126f2f6f903375d3f59bf9631e9a94296da` on
December 29, 2026, Raspberry Pi Zero 2 W ARM64, existing env060 and isolated
detached src065. Preparation exited 0. Revision, clean detached worktree,
clock synchronization, pinned dependencies, dependency integrity and LG
trust anchor checks passed. Both separately authorized first attempts
used saved keys. PR #70 merged at `32d9d9adc7bc840712ac2f2ea9cddacbf2ce834d`.

| Observation | Sunroom G1 | Den C6H |
|---|---|---|
| UTC preflight | 16:08:09 | 16:10:45 |
| Parent | ws 3000 | wss 3001 |
| Returned scheme and explicit port | ws 3000 | wss 3001 |
| Host match / path valid | true / true | true / true |
| Query present / policy except allowlist | false / true | false / true |
| Registration ms | 124.65 | 150.38 |
| Discovery ms | 241.29 | 153.93 |
| Total through retirement ms | 389.75 | 328.93 |
| Cleanup / resources restored | retired / true | retired / true |
| Exit / visible disturbance | 0 / none | 0 / none |

David confirmed no residual qualification process and both sets undisturbed.
Both emitted the Python 3.13 positional maxsplit warning addressed in
[066](066_LG_PHYSICAL_CONNECTION.md). No child connection, button,
pairing, credential replacement or configuration change. One observation
per set establishes neither repeated stability nor general LG behavior.
Physical child establishment remains open.
