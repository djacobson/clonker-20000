# 057 — LG TLS identity and trust compatibility

**Keep Den closed to application traffic.** First isolate chain validation
on the Pi. Prefer ordinary verified endpoint names if one can be established.
For the observed SAN-less case, qualify strict SSG verification plus a
separately authenticated device binding. No policy change or access approved.

[056 results](056_LG.md#owner-reviewed-pi-results) show a successful TLS
presentation followed by a protective identity stop. This says nothing
about the [052 stalls](052_LG_WEBOS.md). The [053 loopback](053_STANDALONE_TRANSPORT.md),
[054 Pi matrices](054_PI_TRANSPORT.md) and [055 closeout](055_TRANSPORT_CLOSEOUT.md)
establish transport and cleanup references. None authenticates Den.

## What the historical client checked

Paths below refer to [Clonker 10000 c908b67](https://github.com/djacobson/clonker-10000/tree/c908b67f390159556c0a7476a84d5857f9ce0511).

* docs/FIRMWARE_NETWORK.md lines 3401–3405 records the tested certificate
  identity as `LGE TV SSG` instead of the TV IP and explicitly limits
  individual identification. docs/DEVELOPMENT_HISTORY.md around 5792
  records SSG validation, upgrade, pairing and key reuse. No proof of
  per-device key uniqueness or a requirement for SNI follows.
* firmware/clonker/devices/lg_webos.py lines 112–113, 550–570 and 680–685
  created a default context, set `check_hostname=False`, loaded the bundled
  CA and supplied that exact label as `server_hostname`. Control and pointer
  shared a runtime context. Pairing used a temporary one (FIRMWARE_NETWORK
  line 3565). net/websocket.py passes the name through to net/tls.py
  line 67 for wrap_socket. TCP still targets the configured address.
  No manual IP, SAN, serial, leaf digest or key comparison. The likely
  reason for disabling ordinary hostname matching was the known IP/name
  mismatch. The author's precise motivation is unrecorded.
* firmware/tests/test_lg_webos_tcp.py A4/A5 compares host versus omission.
  test_lg_webos_pairing.py and test_lg_webos_home.py use the LG label.
  A test case alone cannot establish what certificate an omitted name
  selected. SNI is a ClientHello selection hint. The label contains spaces
  and is unsuitable as a conventional DNS name.
* Important implementation detail in CircuitPython's shared mbedTLS path
  ([10.3.1](https://github.com/adafruit/circuitpython/tree/10.3.1/shared-module/ssl),
  [11.0.0](https://github.com/adafruit/circuitpython/tree/11.0.0/shared-module/ssl)).
  SSLContext.c stores the check_name flag. Loading cadata selects the
  supplied CA in place of the bundle. SSLSocket.c sets VERIFY_REQUIRED
  with that CA and passes a supplied name to mbedtls_ssl_set_hostname
  independently of the flag. Thus expect native path/signature validation
  to SSG and mbedTLS peer-name checking against the label (DNS SAN or
  applicable CN fallback), plus SNI where enabled. Simply copying the
  Python flag to Linux could lose that check. No CRL supplied. Source
  inspection cannot establish the exact running build, clock/date enforcement,
  on-wire SNI or which subject field matched in a historical session.

The [056 PEM](../probes/lg_ssg.pem) compares byte for byte with the
historical file. It is LGE SSG Intermediate CA, issued by LG webOS TV
Root CA, CA true, path length zero, certificate signing allowed, valid
2018-03-12 to 2034-08-15 UTC. Partial chain deliberately trusts this
intermediate directly. It does not authenticate the upstream root.

## What remains unknown

[056 inspection](../probes/qualify_lg.py) used an IPv4 literal without
DNS SNI. No SAN and failed IP matching fit the historical account. Neither
the current CN, historical leaf continuity nor behavior with the label
is established. A matching CA file fingerprint identifies only our input.
Failed handshakes also lack the successful-probe leaf comparison.

System code 20 means unable to get local issuer certificate. Isolated
strict SSG code 64 means IP address mismatch. In OpenSSL 3.5.10
[verify_chain](https://github.com/openssl/openssl/blob/openssl-3.5.10/crypto/x509/x509_vfy.c#L240-L275)
path building, extensions and authentication level precede check_id.
Revocation processing, ordinary signature/time verification and name
constraints follow. **64 can mask a later failure.** Valid presentation
dates cannot settle that question. No additional failure is established.
Repeat with the same anchor, flags, server purpose and no SNI, varying
only IP checking. A successful handshake establishes path acceptance for
that observation under those flags. Default verification supplies no
general guarantee of revocation checking. Stop on any further error.

## Decision for review

| Candidate | Security and operating cost |
|---|---|
| Standard chain and IP SAN or independently assigned unique DNS SAN | Prefer native CERT_REQUIRED and hostname verification. Renewal under approved issuers is automatic. Existing IP configuration lacks a matching SAN. DNS would need a trusted per-device name binding. Never derive the expected name from the peer. |
| Historical subject | Test the exact label with Python hostname checking and explicit common-name fallback only in the lab. A legacy CN may match when SAN is absent. Even success establishes at most LG class membership. No evidence for a unique subject. |
| LG SNI | Cheap to test independently of name checking. May affect selection or be rejected. Adds no authentication. Omit unless measurements require it. Requalify after firmware changes. |
| Strict SSG plus independent endpoint | Smallest compatibility option if an authenticated route already identifies the set. Accept normal leaf renewal on that route. Maintain isolation and review CA replacement before expiry. Any other SSG peer on an unprotected LAN defeats chain-only identity. |
| Strict SSG plus explicit SHA-256 leaf or SPKI binding | Leaf DER is available directly from ssl but every reissue needs approval. SPKI needs key extraction and tolerates same-key renewal only. Both require protected per-device state and an authenticated initial reference. Shared vendor keys can defeat device distinction. |

Use a dedicated LG PROTOCOL_TLS_CLIENT context with only the reviewed
SSG anchor, CERT_REQUIRED, VERIFY_X509_STRICT and VERIFY_X509_PARTIAL_CHAIN.
Keep native validity and server-purpose checks. For an independently
bound endpoint only, scope any exception to IP matching to that context.
Never relax global defaults, remove strict checks, auto-learn trust or
fall back to WS. Keep Sunroom independent.

For example, physically trace a direct isolated wired link to the intended
TV with other paths disabled and verify the interface and route before
each connection. This identifies the endpoint only while isolation holds.
A lease, TV settings, familiar CN, matching successive leaves or a stored
registration key alone cannot do this. No such durable route is established
here. On an ordinary LAN lacking a unique verified name, prefer a manually
approved leaf reference **only if** a trusted device display/vendor record
or a separately authorized physically isolated measurement authenticates
it and there is adequate evidence of device-specific credentials.
Otherwise remain blocked.

Enforce any binding on the actual verified TLS channel before HTTP bytes,
including fresh pointer and reconnect channels. A preliminary probe or
post-upgrade comparison cannot enforce that boundary. Require proof of
a pre-upgrade integration point before choosing pins. Keep policy and
credential release in LG under [pairing ownership](../decisions/APPLICATION_ARCHITECTURE.md#5101--lg-pairing-ownership).
Generic TLS/WebSocket code owns connection and cleanup only. Preserve
056's existing verified upgrade guard.

Owner must approve the threat model, identity source, any name exception,
and persistence before implementation. If needed, keep an integrity-protected
owner-only binding keyed to stable physical device identity outside portable
v5 recipes. Missing, changed or ambiguous bindings block use. On replacement
retire sessions, independently reauthenticate and explicitly approve atomic
replacement before reuse. Review device swaps and pairing credentials
separately. Never silently transfer keys, refresh pins or widen CA trust.

## Proposed next gate, unimplemented

1. Repeat the 056 suite on cloud and quiet Pi first (16/16 within 60 s).
   Run a separate loopback matrix within 60 s using disposable test CAs.
   Prove valid IP success, SAN-less label and wrong label, SAN precedence,
   and capture the server's received SNI for omitted versus exact label.
   Cross SNI with chain-only and name verification where supported.
   Hold leaf constant then switch by SNI. Require detection of every switch.
   Combine wrong IP with an invalid leaf signature to demonstrate 64 then
   signature rejection with IP checking off. Also reject expired, future,
   wrong issuer, wrong purpose and malformed CA cases. Record actual codes.
2. Simulate a second valid same-label device, missing binding, route loss,
   changed leaf between checks and at fresh open, approved renewal and
   stale configuration. Require denial before HTTP for unauthorized peers.
   Exercise silent handshake, cancellation, close timeout, abort, bad/late
   tokens and EOF. Verify zero application bytes for inspection, zero
   connections on input failures and clean recovery in a fresh process.
3. Only after review and separate owner authorization use the
   [056 private preparation](056_PI_RUNBOOK.md), reviewed clean revision,
   synchronized clock, matched PEM, private Den profile, TV and lease
   cross-check, quiet controllers and visible unchanged TV. No credentials.
   **Future TLS-only mode**, unavailable in 056. Type one exact token per
   terminal prompt in order, each deadline from prompt display.

   | Prompt | Token | Deadline |
   |---|---|---|
   | Target | `DEN-C6H` | 30 s |
   | Scope | `TLS-ONLY` | 30 s |
   | Start | `START` | 15 s |

4. Direct private IPv4 port 3001 only. No proxy, DNS, redirects or retries.
   Three fresh TLS handshakes maximum, 8 s each within 35 s total after
   START. First reproduce strict SSG IP rejection (expect 64). Second
   require strict SSG chain success without IP checking or SNI. Third
   repeat second with only `LGE TV SSG` as server_hostname. Record whether
   the subject CN equals the label, SAN types, dates, protocol, cipher,
   verification codes, timings and local leaf/chain equality across
   successes. Expect identical valid presentations if SNI is immaterial.
   No trust decision from equality. No HTTP upgrade, registration, pairing,
   pointer or control. Exit 0 only for expected results and clean teardown.
5. Preserve independent 650 ms close then abort and 250 ms join per
   connection, 120 s process cap with 5 s kill grace. Compare pre-open
   and drained (+20 ms) fd count, socket identities and task count in
   success and failure paths against each process baseline (056 simulation
   displayed 7/2/1). Require no residual process, warning or unresolved owner.
   Wrong input, non-TTY or EOF stops before traffic. Stop immediately on
   any unexpected result, identity change, timeout, cleanup discrepancy,
   TV prompt or visible effect. Ctrl-C once if needed, decline prompts,
   verify exit, preserve redacted evidence privately and return for review.
   No enrollment or automatic rerun. A successful diagnostic still leaves
   verified WSS upgrade and each later [equipment gate](055_TRANSPORT_CLOSEOUT.md)
   subject to separate approval.
