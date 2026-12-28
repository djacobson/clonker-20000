# 056 — Pi inspection runbook

**Review copy. No equipment access authorized.** Use a dedicated SSH Bash
session under tmux on the quiet ARM64 Trixie Pi. Keep the production tree,
service, controllers and keys separate. Use the existing GitHub SSH alias from 054.
Start in a fresh directory. Stop on any failure or unexpected output.

## Preparation and simulation

Allow 5–15 minutes. No TV traffic or timed confirmations. Git may require
normal SSH authentication. Run one block at a time. Compare HEAD to the
owner-reviewed SHA before running code. If the branch has been retired,
use reviewed main instead and recheck HEAD.

```bash
umask 077
Q="$HOME/clonker-20000/lgqual"
mkdir -m 700 "$Q" &&
mkdir -m 700 "$Q/private" "$Q/logs" &&
git clone --depth 1 --branch assignment-056 git@github-clonker20000:djacobson/clonker-20000.git "$Q/src" &&
git -C "$Q/src" rev-parse HEAD
```

```bash
(
  set -e
  cd "$Q/src"
  test -z "$(git status --porcelain)"
  test "$(dpkg --print-architecture)" = arm64
  test "$(timedatectl show -p NTPSynchronized --value)" = yes
  date -u
  python3.13 -I -m venv "$Q/env"
  "$Q/env/bin/python" -I -m pip --isolated install --only-binary=:all: --no-cache-dir websockets==16.0 cryptography==50.0.0 cffi==2.1.1 pycparser==3.12
  "$Q/env/bin/python" -I -m pip check
  "$Q/env/bin/python" -I -c 'import sys,ssl,websockets,cryptography; print(sys.version,ssl.OPENSSL_VERSION,websockets.__version__,cryptography.__version__)'
  openssl x509 -in engineering/probes/lg_ssg.pem -noout -fingerprint -sha256
)
```

Check the historical intermediate against [056](056_LG.md). Run this
**non-interactive** test first with empty private directory. The test
supplies its own terminal answers. Ignore its simulated prompts.
Expect 16 tests, OK and exit 0 within 60 s. Only test_cancel_nested should
report close_failure, abort_failure and unresolved for a fake child.
Simulated verification failures and certificate rotations are expected. Stop on any warning,
traceback, changed owner counts or test failure.

```bash
(
  set -eo pipefail
  cd "$Q/src"
  log=$(mktemp ../logs/simulation.XXXXXX)
  git rev-parse HEAD >"$log"
  env -u PYTHONPATH -u PYTHONHOME -u PYTHONOPTIMIZE -u SSLKEYLOGFILE \
    timeout -k 5 60 ../env/bin/python -sBu -W always::ResourceWarning -m unittest -v engineering.probes.test_lg 2>&1 | tee -a "$log"
)
```

## Private targets

Only after separate authorization for the selected set, check TV network
settings and router lease against the intended physical set. Avoid
broadcast, network, router and controller addresses. Quiesce competing
control manually. Require explicit owner acceptance of plaintext on the
isolated G1 LAN. Use no keys. Define these helpers in the same shell.
Profile creation prompts once for a private IPv4 literal, without a timer.
It refuses replacement. Check the file locally against the lease before
each invocation. Keep the screen and scrollback private.

```bash
prepare_lg_profile() (
  set -eC
  case "$1" in
    sunroom) token=SUNROOM-G1 ;;
    den) token=DEN-C6H ;;
    *) exit 2 ;;
  esac
  read -r -p "Verified $token IPv4: " ip
  printf '%s %s\n' "$token" "$ip" >"$Q/private/$1"
  cat "$Q/private/$1"
)
run_lg_qualification() (
  cd "$HOME/clonker-20000/lgqual/src" || exit 1
  case "$1-$2" in sunroom-inspect|den-inspect) ;; *) exit 2 ;; esac
  test "$(timedatectl show -p NTPSynchronized --value)" = yes || exit 1
  test -z "$(git status --porcelain)" || exit 1
  log=$(mktemp "../logs/$1-$2.XXXXXX") || exit 1
  echo "$log"
  git rev-parse HEAD >"$log" || exit 1
  set -o pipefail
  env -u PYTHONHOME -u PYTHONPATH -u PYTHONOPTIMIZE -u SSLKEYLOGFILE \
    -u SSL_CERT_FILE -u SSL_CERT_DIR -u PYTHONASYNCIODEBUG \
    timeout --foreground -k 5 120 ../env/bin/python -sBu -m engineering.probes.qualify_lg \
    --target "$1" --case "$2" 2>&1 | tee -a "$log"
  rc=$?
  echo "exit=$rc" | tee -a "$log"
  exit "$rc"
)
```

## Interactive inspection

Record initial input, picture mode and audio privately. Keep the TV in
sight with remote ready at safe volume. Expect **no prompt, menu or
state change**. Allow two minutes per set including input. Enter each
exact token with Return only after its prompt. No pasted batches.
Wrong answer, EOF, non-terminal or timeout stops before connection.
No PASS or TV approval. Run commands individually.

**Sunroom first** — `SUNROOM-G1` within 30 s, `INSPECT` within 30 s,
`START` within 15 s. One direct WS upgrade on port 3000 and close.

```bash
prepare_lg_profile sunroom
```

```bash
run_lg_qualification sunroom inspect
```

Stop for review. **Den only after independent authorization** —
`DEN-C6H` within 30 s, `INSPECT` within 30 s, `START` within 15 s.
Port 3001, three separate TLS checks and at most one fresh verified WSS
upgrade. A system verification failure may coexist with successful SSG
verification. Require one verified policy,
valid dates and exact IP SAN. The runner compares each successful verified
leaf to the initial presentation. A probe mismatch prevents upgrade.
A mismatch on the final verified WSS connection closes it without completion.
On `leaf_mismatch` stop for review. Do not retry or enroll a certificate.

```bash
prepare_lg_profile den
```

```bash
run_lg_qualification den inspect
```

Require upgrade, complete, exit 0, quiet TV and clean shutdown for each.
Keep separate scorecards with revision, UTC, set, firmware, policy,
verification results, timing, visible observation and exit. A TLS-only
capture or denial is useful evidence but fails the upgrade gate.

## Abort and recovery

Ctrl-C once for any surprise, timeout, wrong destination or prompt.
Decline any permission request. Check for remaining processes and stop
for owner review if any remain. Restore original settings manually.
No power cycle, automatic retry, key change or certificate workaround.
Preserve partial logs even on abort. Add observations without identifiers.
Inspect logs locally before archiving and again before sharing. Remove
addresses, paths, URLs, identifiers, certificate fingerprints and sensitive
environment details from shared copies. Never share private/, shell history,
keys, raw frames or a terminal transcript.

```bash
pgrep -af '[e]ngineering.probes.qualify_lg'
cd "$Q" && tar -czf "lg-$(date -u +%Y%m%dT%H%M%S).tgz" logs
```

Store the archive privately outside the disposable checkout. Resume only
in a fresh process after review. Retire the checkout and venv separately
after preserving evidence.
