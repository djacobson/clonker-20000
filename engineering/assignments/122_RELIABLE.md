# Chapter 21 · Assignment 122 — The Monster Learns to Be Reliable

**Closed with owner acceptance.** Assignments [120](120_LET_TCP_BE_TCP.md)
and 122 complete Chapter 21 — The Monster Learns to Shake Hands.

## Production acceptance

The owner installed and verified [PR #131](https://github.com/djacobson/clonker-20000/pull/131)
at `c309d2910a92d7cf6892bd154444d0fcde766607` with household revision
`287adc27`. The service was active and enabled with zero unexpected restarts.
All seven physical acceptance checks passed.

- Capture 19 recorded eight Home requests, each with an HTTP 200 response.
  The recorder cannot confirm what appeared on screen for each press.
- The owner reported that ChatGPT's review of Capture 20 supported successful
  HTTP exchanges, command acceptance and volume release. During a GPIO
  recovery event, HTTP operation continued, supporting subsystem isolation
  in that instance.

The [Capture 18 failures](../investigations/119_HTTP_RESILIENCE.md#capture-18)
remain unexplained. Neither later capture establishes their cause or proves
the [controlled handoff failure](120_LET_TCP_BE_TCP.md#handoff-reproducer)
occurred in the household. See the [cancellation investigation](../investigations/121_HTTP_CANCELLATION.md)
for the limits of send authorization.

Continue ordinary household monitoring. On recurrence, preserve the capture
and the observed sequence before restarting or shutting down.

## Contract and limits

[Session](../../clonker/net/http.py) retains the completed-writer check.
On failure the owner detaches the generation, marks retirement, requests
writer cancellation and schedules independent settlement before publishing
delivery, without yielding. The trace checks retirement before touching
send state at each header and body start, then checks absolute time and
sets possible_send in that same turn. A retired writer exits via labelled
CancelledError, outside the Exception path for native failures. The caller
keeps the original cause. A stale generation already undergoing cleanup
still blocks admission. No replay or waiting for a better answer.

httpcore 1.0.9 exposes async traces and async close. Its response stream
extension arrives too late for initial sends. AnyIO 4.17.0 SocketStream.send
checks cancellation and may wait for write readiness before transport.write,
then wait or checkpoint afterwards. Neither public interface supplies a
synchronous per-enqueue hook or an owned synchronous abort during handoff.
A stream wrapper leaves the internal scheduling gap. In one 3.12 injected
late trial, retirement at 2,999 µs and uncertain publication at 3,091 µs
preceded the 92-byte write call at 3,582 µs. Peer read one POST.
These are instrumented call times. Packet departure and execution are unknown.

**Owner accepted this boundary.** Authorization and validated stream exit must
precede expiry. An already authorized write may enqueue after retirement
or potentially after expiry under suppressed cancellation or scheduling
delay. No hard physical cutoff is established. Keep uncertain even for
zero observed bytes after authorization unless timely completion is known.
Keep the supported backend and existing trace boundary. Queued bytes cannot
be recalled. Private hooks remain probe-only.

## Incremental Cloud evidence

Linux 6.18.64, numeric loopback, Python 3.12.14 with existing HTTP pins
then isolated AnyIO overlay. Same httpcore 1.0.9 throughout. Counts include
both budgets and the historical probe fence on/off. Off exercises Clonker
alone. Original matrix used two repetitions per stage B/C.

|State|HTTP 025|121 evidence|
|---|---|---|
|A · 70a88f1, 4.14.2|15 passed|121 original live, exit and injected suppression produced POST after unsent|
|B · ec50b8b, 4.14.2|15 passed|104 passed. Group suppressed overlapping cancellation, production veto stopped both handoffs and artificial suppression|
|C · a8913a1, 4.17.0|15 passed|104 passed. Group propagated cancellation, peer EOF with zero bytes, artificial suppression still stopped|
|D · 49d7a5e plus expanded probes d7265ba|16 passed|216 passed on each interpreter, 3 repetitions, 18 cases, 2 budgets, 2 fence modes|

The live/exit distinction matches #1214 residual cancellation accounting.
Exceptional handoff EOF before collection supports #1364 winner cleanup.
No independent reproduction of every upstream leak path. Final probe also
passed 68 trials on 4.14.2 (one repetition, newer paused-send case omitted).
All unsent peers had zero request bytes. 9102 retained CancelledError.
Checks include blocked admission during pending cleanup, exact next POST
on generation two, writer settlement, zero extra tasks and zero FD delta
before cyclic GC. No ResourceWarning in the matrix. Timer cases shorten
the operation deadline at trace entry and queue writer/caller wakeups
in both orders at expiry. The outer wait remains separately tested.
Paused pre-write was uncertain with zero bytes. Suppression at body start
left only headers. Split cancellation left exactly two of four body bytes.
Both were uncertain. The guarded control uses a private test interception.

On both interpreters 025 + 041 + 038 Integration passed 50/50. Includes
refusal, upload pressure, slow headers/body, loss, absolute timeout, stale
reuse, failed close, prolonged fencing, partial and completed cancellation.
Roku tests inject 1.05 s socket delays. Two Home requests across rooms then
Back used one generation. Delayed keyup retained ownership past 650 ms,
then reversal down/up and Home followed in order. A sustained stall consumed
at least 1.49 s, unsent, then only Back arrived. Generic defaults unchanged.
Queueing and compensating release attempts can extend user-visible delay.

119 on 3.12 gave 0.531 s timeout with no POST versus 1.015 s with one
POST and one connect. Bare TCP_INFO showed one retransmission at 1.034 s.
Pending cancellation 0.102 s unsent. Historical retry controls alone used
retries (lost response uncertain, outer expiry 2.001 s). All FD deltas zero.
3.13.5 long open 1.031 s. Fresh Cloud 3.13.5 venv resolved and checked all
21 packages with uv including typing_extensions 4.16.0 (required below
3.15). This Cloud run did not verify ARM wheels, Pi timing or the installed service.

Five alternating A/D 025 cycle runs (100 healthy samples each) gave median
of medians 3.12/3.09 ms, worst maxima 26/63 ms including cold startup.
Separate non-debug loopback POST to immediate 204, 10 warmups then 250
samples per mode, three alternating runs, median of medians fresh
1.85/1.88 ms and reused 0.530/0.555 ms. No material typical slowdown seen.
Shared Cloud tails varied. Verify on Pi.

## Owner Pi loopback

Owner Termius evidence, Jan 2, 2027, candidate 4e59c34 against 70a88f1.
Zero 2 W, aarch64 Linux 6.18.65+rpt-rpi-v8, Python 3.13.5. Both isolated
binary installs passed pip check. AnyIO 4.14.2 → 4.17.0, typing_extensions
absent → 4.16.0, httpcore unchanged at 1.0.9. Production active with PID
614 at both checks. No installed environment changes.

* 216/216 cancellation trials including 108 unsent with zero bytes.
  HTTP 025, cancellation 041 and Roku 038 Integration passed 50/50 in
  27.515 s. Cycle descriptors 8 → 8, median/max 20.95/59.03 ms in-suite.
* Filled queue, default timeout 0.660 s unsent (first connect began at
  0.158 s). Long budget 1.042 s, one connect and one POST, 200.
  Bare TCP 1.026 s, one retransmission. Historical retry controls only,
  lost response uncertain, outer deadline 2.005 s unsent. Pending cancel
  0.105 s unsent.
* Three alternating debug cycle runs, milliseconds, FD 8 → 8 each.

|Round|Baseline median / max|Candidate median / max|
|---|---|---|
|1|20.531 / 158.78|20.542 / 235.25|
|2|20.456 / 123.44|20.584 / 226.07|
|3|20.583 / 123.57|20.677 / 227.02|

Median of medians rose about 0.05 ms (0.26%). Each fresh candidate
process reported an early 157–163 ms exchange task step. Peaks were
consistently higher. These aggregates cannot isolate startup cost or
establish unchanged tail latency. No corresponding healthy timeout.

### Bare TCP control exception

119 logged asyncio _sock_accept InvalidStateError at selector_events.py:724.
FD delta +1 for native, −1 for outer and zero elsewhere. A zero final sum
does not establish prompt closure. The control cancels its test server
immediately after the bare client connects. On Cloud Python 3.13.5,
starting sock_accept on an empty listener, connecting synchronously and
queuing task cancellation with call_soon before yielding reproduced the
same exception and +1 FD until collection without Clonker or AnyIO.
The callback had accepted a socket but could not publish to a cancelled
future. This supports a fixture race. The Pi descriptor identity was
not traced. 47d2e01 waits for accept and EOF in that control and asserts
each FD delta. All seven 119 cases passed on Cloud 3.13.5 with cyclic GC
disabled, zero deltas. Production unchanged.

**Pi recheck passed.** Owner Termius output at 11:21 AM Jan 2, PR head
814c3c4. The command verified unchanged application and requirements
against 4e59c34 and the probe against 47d2e01. All seven cases reported
zero FD delta with cyclic GC disabled. No callback exception appeared.
The production service was active at the end.

|Case|Seconds|Observation|
|---|---:|---|
|Default|0.652|ConnectTimeout, unsent|
|Extended|1.028|One connect, one POST, HTTP 200|
|Bare TCP|1.026|TCP_INFO counted one retransmission|
|Retry control|0.521|One POST, HTTP 200|
|Lost response control|0.522|One POST, uncertain|
|Outer deadline control|2.004|TimeoutError, unsent|
|Pending cancellation|0.104|CancelledError, unsent|

Only the bare socket measured retransmission directly. The retry controls
remain probe-only. The following block records the focused recheck.

~~~bash
(
set -euo pipefail
cd ~/clonker-20000/app
git fetch origin refs/pull/131/head
rev=$(git rev-parse FETCH_HEAD)
echo "PR #131 $rev"
old=4e59c34f4d6738537fb321add8d3d51de84c260a
git diff --exit-code "$old" "$rev" -- clonker requirements.txt
git diff --exit-code 47d2e010cf9e96318a6e74c4363e49c9b308ffda "$rev" -- engineering/probes/http_119.py
dirs=("$HOME"/qual122.*/"$old")
test "${#dirs[@]}" = 1
dir=${dirs[0]}
test -x "$dir/env/bin/python"
git show "$rev:engineering/probes/http_119.py" > "$dir/recheck119.py"
cd "$dir"
env/bin/python -B -c 'import gc,runpy; gc.disable(); runpy.run_path("recheck119.py",run_name="__main__")'
systemctl is-active clonker.service
)
~~~

### Full reproduction for reference

Run in Termius from the development account. Compare the
printed revision with the PR. The [runner](../probes/pi_122.sh) checks
the approved implementation, isolates both environments, alternates three
healthy-cycle comparisons and runs focused candidate tests on loopback.
Production stays running. Keep report.txt and trials.jsonl for review.

~~~bash
(
set -euo pipefail
cd ~/clonker-20000/app
git fetch origin refs/pull/131/head
rev=$(git rev-parse --verify 'FETCH_HEAD^{commit}')
echo "PR #131 $rev"
test "$rev" = "$(git ls-remote origin refs/heads/assignment-122 | cut -f1)"
git show "$rev:engineering/probes/pi_122.sh" | bash -s -- "$rev"
)
~~~

Expect 216 trials, 50 focused tests, one long-budget POST, zero FD deltas
and unchanged active PID. Review timing and any failures before proceeding.

## Historical upgrade and rollback procedure

The upgrade is complete. The original plan below is retained for reference.

Use the owner-approved local backup below in place of the external snapshot in
[Maintenance](../../docs/APPLIANCE.md#maintenance) and
[Install or upgrade](../../docs/APPLIANCE.md#install-or-upgrade).
The lightweight guard rightly rejects changed requirements. Keep the
administrator tool, policy and service unchanged. Verify stable power,
free space, no other writer and current household 287adc27. Review any drift first.
The block assumes the approved merge is still main. Stage binary packages
before downtime. The installer rebuilds in place, uses the staged local wheels
and is non-atomic. No reboot. Run only with deployment approval.

~~~bash
(
set -euo pipefail
umask 077
cd ~/clonker-20000/app
git fetch origin main
read -rp 'Approved merge (full SHA) ' rev
test "$(git rev-parse FETCH_HEAD)" = "$rev"
old=574444dc77c257de88f4890bfc9b2a158121890c
git diff --exit-code "$old" "$rev" -- deployment
base=/opt/clonker
admin=$base/deployment
tool=$admin/appliance.py
unit=clonker.service
sudo /usr/bin/python3 -I "$tool" verify "$old"
sudo test -f "$admin/$old.tar"
work=$(mktemp -d)
git archive -o "$work/app.tar" "$rev" clonker requirements.txt deployment
test "$(git get-tar-commit-id < "$work/app.tar")" = "$rev"
git show "$rev:deployment/appliance.py" | sudo cmp - "$tool"
stage=$(sudo mktemp -d "$admin/wheels122.XXXXXXXX")
echo "Keep $stage for rollback"
for sha in "$old" "$rev"; do
    git show "$sha:requirements.txt" | sudo tee "$stage/$sha.txt" >/dev/null
    sudo /usr/bin/python3 -I -m venv "$stage/check-$sha"
    pipcmd=("$stage/check-$sha/bin/python" -I -m pip)
    sudo "${pipcmd[@]}" download --only-binary=:all: -d "$stage/$sha" -r "$stage/$sha.txt"
    sudo "${pipcmd[@]}" install --ignore-installed --no-index --find-links "$stage/$sha" -r "$stage/$sha.txt"
    sudo "${pipcmd[@]}" check
    sudo /usr/bin/python3 -I -m venv --clear --without-pip "$stage/check-$sha"
done
snap=$stage/private
sudo systemctl disable --now "$unit"
sudo /usr/bin/python3 -I "$tool" verify "$old"
sudo /usr/bin/python3 -I "$tool" backup "$snap"
for tree in data settings; do sudo diff -qr "$base/$tree" "$snap/$tree"; done
sudo env PIP_NO_INDEX=1 PIP_FIND_LINKS="$stage/$rev" /usr/bin/python3 -I "$tool" install "$work/app.tar"
sudo systemd-analyze verify /etc/systemd/system/clonker.service
sudo /usr/bin/python3 -I "$tool" verify "$rev"
sudo systemctl enable --now "$unit"
sleep 5
systemctl is-active "$unit"
systemctl is-enabled "$unit"
sudo /usr/bin/python3 -I "$tool" verify "$rev"
sudo cat "$admin/revision"
"$base/.venv/bin/python" -IB -m pip freeze
systemctl show "$unit" -p MainPID -p Result -p NRestarts
sudo journalctl -b -u "$unit" -n 30 --no-pager
)
~~~

Check the journal privately for the correct activation and household,
healthy RUN, no rejection or restarts. Keep the snapshot including LG keys
private. Stop on any failure. After an interrupted install leave disabled,
inspect the revision and retained archive, and reinstall before starting.

**Rollback after separate approval.** Disable and stop as above. Preserve new
incidents and private changes in a separate verified backup. Require the
previously verified archive and saved wheel directory. Reset base, admin,
tool, unit and old as above and set stage to the printed root-only directory.
Run `sudo env PIP_NO_INDEX=1 PIP_FIND_LINKS="$stage/$old" /usr/bin/python3 -I "$tool" install "$admin/$old.tar"`.
Repeat from systemd-analyze through journal inspection with rev set to old.
Leave data/settings in place. The local backup (directories 0700, files
0600) protects configuration, keys and household state during this change.
It shares the SD card failure domain. Restore only with separate approval.

## Physical acceptance procedure (completed)

After authorized deployment at safe volume, try Home after idle, two
deliberate rapid Home presses, navigation, short managed volume hold and
release, reversal then navigation. Check OLED feedback, prompt stop and
order. Stop on continued volume, repeats or abnormal recovery. Preserve
the capture and review rollback. Correlate Flight Recorder 9105 starts
with 9103 results, 9101/9102 phase and delivery, 9104 cleanup and 9304
release attempts by owner, operation and generation where present.
Check the household revision again. No network disruption. Follow success
with ordinary household use. A clean sample cannot close Capture 18.
