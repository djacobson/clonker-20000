# 059 — Native TLS and WSS qualification

[058 Pi evidence](058_TLS.md#owner-reviewed-pi-results) established strict
path acceptance with hostname checking disabled. The [owner decision](../decisions/APPLICATION_ARCHITECTURE.md#lg-tls-service-identity)
selects service identity. Both live gates passed. Retain the
[Pi runbook](059_PI.md) only under the indicated separate authorizations.

## Isolated reference

[den_native](../probes/den_native.py) selects exactly one gate using
the fixed private Den profile. Both create a fresh verified context
and supply the historical name on the actual open. A uses asyncio
streams without application writes. After native success it checks the
single CN and absent SAN as experiment observations. Compare reported
dates and negotiated parameters during review. No stored peer identity.

B requires operator attestation of A success and review. Authorization
is procedural, with no automatic handoff or reusable approval file.
The [056 helper](../probes/qualify_lg.py) passes the explicit name to
websockets while retaining the IP URI, proxy exclusion, redirect refusal,
bounded buffers and disabled compression and keepalive. Native verification
precedes HTTP. Post-open inspection confirms the actual context, name and
destination for evidence. No preliminary probe, registration or LG data.
Require 101 and normal close 1000. Both gates retain shielded cleanup,
bounded abort and a full resource comparison even on failed opens.

## Cloud loopback evidence

Linux x86-64, CPython 3.13.5, OpenSSL 3.5.7, websockets 16.0,
cryptography 50.0.0. Reproduce with the non-interactive suite names
in the runbook. 056 passed 16/16 in 1.729 s, 058 passed 7/7 in 2.548 s
and fresh replay 1/1 in 0.321 s. [059](../probes/test_den_native.py)
passed 8/8 in 2.042 s and twice more in 2.064 and 1.942 s. All displayed
resource checks restored, no ResourceWarning.

| Disposable challenge | Observed |
|---|---|
| Two different SAN-less historical CN leaves | Both accepted by A, exact spaced SNI, zero application bytes. Demonstrates the accepted substitution risk |
| Wrong CN or conflicting DNS SAN | Both gates stopped with 62 |
| Foreign issuer key, invalid signature | Both gates stopped with 20 and 7 respectively |
| Expired, future, client-only purpose | Both gates stopped with 10, 9 and 26 |
| Missing anchor or real SSG against lab peer | FileNotFoundError before open or native verification failure |
| Verified B | One SNI, HTTP Host loopback IP and port, path /, 101, no application messages, 1000 close. Proxy lookup forbidden by test |
| Redirect or abnormal close | Single request, 302 refused. Peer close 1011 failed qualification |
| Silent peer | Timeout and cancellation drained on A and B |
| Wrong token, EOF or exact deadline | Each prompt on each gate stopped before entry. 058 also covers non-TTY and select timeout |

The [transport and application regression](053_STANDALONE_TRANSPORT.md#existing-regression)
passed 390/390 in 223.772 s with pinned dependencies and loopback access.
The initial sandbox denied socket creation. No browser or equipment testing.

## Future shared interface

No production interface change now. The current plain TCP Session and
HTTP stack need no LG options. For a future asyncio stream or WebSocket
open, expose keyword-only optional SSLContext and server_hostname on
secure connections. Default to normal verified system trust and derive
the name from host or URI. Reject empty overrides and contexts lacking
required verification. Pass through native arguments. Keep the TCP
destination independent, preserving URI authority. Only expose a separate
WS host/port override if routing must also differ from the URI.

This costs two optional arguments plus verification and regression checks
and also supports private CAs and fixed-address services with DNS names.
Keep deadlines, direct routing, cleanup and evidence in transports. Leave
trust material, legacy exceptions and session retirement with adapters.
No extra TLS wrapper or verification engine. Retain the [058 pre-HTTP
factory](../probes/test_tls_identity.py) as an experiment pending a real
requirement. Preserve [integrated work](../decisions/CHAPTER_ROADMAP.md)
and [outstanding application checks](050_PI_SAFARI.md#outstanding-evidence).

## Owner-reviewed Pi closeout

Accepted complete at `75130f7a8f7fc3834066f061ec5e96ff1767fd43`.
Unchanged Pi Zero 2 W ARM64, Python 3.13.5, OpenSSL 3.5.10,
websockets 16.0 and cryptography 50.0.0. Dependency integrity, clock
synchronization and SSG fingerprint passed.

| Controlled suite | Passed | Seconds |
|---|---:|---:|
| 056 LG simulation | 16/16 | 3.055 |
| 058 TLS identity | 7/7 | 2.885 |
| 058 fresh-process replay | 1/1 | 0.503 |
| 059 native TLS and WSS | 8/8 | 2.543 |
| Total | 32/32 | 8.986 |

All displayed resource checkpoints restored. Expected protective failures
and cancellation reproduced.

* Owner-authorized Den A verified chain and hostname natively (0), 49.70 ms.
  Exact historical CN, absent SAN, validity consistent with 058. TLS 1.3,
  TLS_AES_256_GCM_SHA384.
* Separately authorized Den B verified afresh (0). Complete verified WSS
  connection 165.70 ms, HTTP 101, normal close 1000.

Each returned to 7 descriptors, 2 sockets and 1 task, completed with exit
0 and left no residual process. Owner confirmed the TV undisturbed in
both cases. Individual observations establish feasibility only. No LG
registration or evidence settling intermittent stalls.
