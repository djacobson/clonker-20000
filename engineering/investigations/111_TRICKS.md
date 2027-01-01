# 111 — The Monster Learns New Tricks

## Review baseline

PR #114 merged at 2751d5a. Its source matches the [installed
ba36572](110_COMES_HOME.md). Production now runs b9d4b09. See [accepted interim operation](../../docs/APPLIANCE.md#interim-charging-and-automatic-restart).
Keep the independent development checkout and venv separate.

## Maintenance decisions

The [operator procedure](../../docs/APPLIANCE.md#routine-application-maintenance)
uses the existing trusted Git archive and the installed administrative
tool. No package installation, service control or policy changes occur
on the lightweight path. Require the same unit, requirements and reviewed
tool layout. The exact installed ba36572 is the sole pre-policy exception.
An older archive without the inspection exit exclusion requires full review.

Check root protection, deployed content, effective unit, system Python
3.13 venv, applicable pins, pip check and primary configuration under both
releases. Import application code as the unprivileged account. Leave all
private candidates in place. A healthy primary is required even if a
backup would boot. An archive header provides identity only within the
trusted archive workflow.

Use a root directory lock for maintenance, durable staging and Linux
renameat2 RENAME_EXCHANGE. Require local filesystem support. Sync staged files and directories
bottom up, then their parent, before publishing pending. Sync the parent
after exchange even during recovery. Publish previous and revision durably
before unlinking pending and syncing its directory. The pending
record overrides the revision during interruption. Recovery compares both
whole trees with the retained releases before completing publication.
The full installer still rebuilds in place. Stop on incomplete or
conflicting evidence. No automatic fallback, restart or failed-state reset.

## Authorization and retirement

NoNewPrivileges prevents ordinary setuid sudo elevation. Keep it enabled.
Use logind PowerOff(false) through fixed busctl arguments. The initial
polkit rule requires the dedicated user, system unit and NoNewPrivileges.
[Upstream polkit 126](https://github.com/polkit-org/polkit/blob/126/docs/man/polkit.xml)
documents both subject fields. Verify the target implementation. Any code
running within that boundary gains ordinary poweroff authority. Additional
sessions and inhibitors can deny the request. Do not widen the grant
without review. A successful PIDFD query proves the ordinary action only.

The production path consumes the verified selector event once per process.
Preserve D42 timing and leave the development display and monitor harmless.
No persistent interlock. Keep the existing exit 42 policy and manual
inspection before restart. Ordinary shutdown cancels and joins an
outstanding request without a second invocation or late OLED error.
An accepted request without a subsequent stop remains unconfirmed.
Preserve volatile evidence before testing. An enabled unit may run on
the next boot even after exit 42. Stop on uncertain cleanup.

## Administrative preparation on the Pi

David’s January 1 Termius captures show Debian 13, polkit 126-2, systemd
257.13, logind PowerOff(boolean), the documented unit attributes and the
enabled active service with NoNewPrivileges=yes. After separate approval,
both approved files and the prior tool and service hashes matched. The
previous administrator tool was backed up. The a7b20e9 tool and rule
were installed and compared. Polkit reported loading four rules.

Numeric pkcheck --process requested authentication. [Polkit 126 unit
lookup](https://github.com/polkit-org/polkit/blob/126/src/polkitbackend/polkitbackendduktapeauthority.c#L496-L501)
requires a safe PIDFD. A Gio probe stopped on missing gi. No packages
were installed. At 11:36, busctl with a PIDFD for service PID 613, UID
999 returned `(bba{ss}) true false 0` for the ordinary poweroff action.
No power request was issued. This does not test logind session or
inhibitor decisions.

The corrected tool passes the live PIDFD to a child that maps it to
descriptor 3 for busctl, preserving the parent's maintenance lock.
Cloud testing on an isolated D-Bus verified the received PIDFD, UID,
action and zero flags.

## Maintenance passed on the Pi

David approved ec54ba1 and installed its corrected tool separately.
Integrated preparation took 10 s while the existing service remained
active with zero restarts. The operator verified clean termination,
inactive and disabled, result success and exit 0. Within that single stop,
update to ec54ba1, rollback to ba36572 and reapplication of ec54ba1 each
took 10 s. Settings and data archive comparisons and the device/inode
pairs for the venv directory and pyvenv.cfg matched after each exchange.
The 107 s stop-through-start command interval included manual confirmation
and checks. This was not a measurement of time to physical readiness.

Explicit enable and start returned active/running/enabled, success, zero
restarts and NoNewPrivileges=yes. Installed integrity and live authorization
passed. The same boot published household 287adc27 at activation 1.
David confirmed the expected room above RUN, representative equipment
operation and normal CONFIG and RUN presentation. The procedure used Git
fetch and archive without switching the development checkout.

## Transition exercise stopped before halt

David authorized one exercise. The Termius capture on January 1 at
11:50:58 showed PID 1634 active and enabled. CONFIG became active at
11:52:15. At 11:52:21 the journal recorded "Poweroff request: SHUTDOWN
FAILED". The same PID was subsequently active with zero restarts.
The only listed inhibitor delayed sleep. The handshake did not halt Linux.
That attempt ended before charger removal with the Pi attached.

The requested live journal follower kept an SSH login open. The session
list showed a user login for UID 1000 and a separate manager entry.
[systemd 257.13](https://github.com/systemd/systemd/blob/v257.13/src/login/logind-dbus.c#L1738-L1754)
counts a user login with a UID different from the caller (service UID
999). Its [authorization branch](https://github.com/systemd/systemd/blob/v257.13/src/login/logind-dbus.c#L2075-L2097)
selects the multiple-session action. The original ordinary poweroff rule
did not grant it. This is the leading explanation. The application
discarded client stderr, so the exact error remains unverified.


## Owner-confirmed recovery

David completed recovery after controlled shutdown and independent halt
confirmation. Double-press OFF had no effect with the charger connected.
He opened the case slightly to unplug the Pi’s USB-A feed first, removed
the charger, then used double-press OFF and confirmed the board was off.
Avoiding routine access to the DFRobot button remains an owner goal.
Disconnected charging remained in effect until the revised exercise below.

## Owner-approved policy refinement

David approved the additional power-off-multiple-sessions action for
the same protected service. A live SSH observer must be able to follow
shutdown. Ending other sessions can lose unsaved work. No inhibitor
override or reboot grant. Check both actions on one PIDFD and record
authorization only after both pass. Preserve the completed maintenance
qualification. David authorized separate policy and tool installation, one
update and one focused exercise with Termius connected.

Focused Cloud validation passed 23 tests in engineering.probes.test_111
and the offline Node rule probe. An isolated bus confirmed both actions
with the same live PIDFD, UID and zero interaction flags. The prior
191-test run below applies to ec54ba1.

## Revised policy and cold start on the Pi

David's January 1 Termius captures show that both prior and replacement
administrative file hashes matched. The original pair was backed up.
Both live grants passed. Preparation took 11 s with the service running.
After a clean stop, the lightweight update to b9d4b09 took 11 s.
The 39 s maintenance interval included operator review. Private state
and venv identities matched. Verification passed after enable and start.
No repeat rollback exercise.

David confirmed REQUESTING OFF with the charger and Termius connected,
then 9–10 ACT flashes and at least 30 seconds dark. Termius closed the
window, so individual service cleanup events and the final exit code
cannot be verified from that shutdown. Removing the charger after halt
produced an automatic cold start without using the board button.

The 12:26:34 sample showed a new boot ID (fac29fb0 to 6f197129 prefixes),
PID 615, active/running/enabled, success, zero restarts and
NoNewPrivileges=yes. Production marker b9d4b09, household revision
287adc27 and activation 1 matched. Root was ext4 read-write. No units
failed and no filesystem error appeared in the kernel error sample.
Only the previously recorded Wi-Fi ARP error appeared. No offline
filesystem check was performed.

David confirmed normal operation through charger insertion and normal
OLED presentation and representative remote operation after automatic
startup. He accepted the interim HOLD procedure with independent ACT
confirmation before charger removal. One observed start cannot establish
transient margins, endurance or reliable future starts.

## Cloud qualification

191 Python tests passed with loopback peers and pinned physical/display
dependencies. The policy probe passed separately. Reproduce from the
repository root with Bash.

~~~bash
python -m unittest engineering.probes.test_{111,100,102,108,109,controls,display,lifecycle,reports,diagnostics,grouped,gpio_086,gpio_090}
node engineering/probes/policy_111.js
~~~

Disposable Git archives exercised directory exchange, nested sync order,
failed staging, interruption before and after exchange, interruption after
revision publication and rollback/reapplication. Tests covered cancellation
during announcement and client execution, failure races and fresh startup.
The Bash blocks passed a simulated update and eight refusal or failure
cases with stubbed administrative commands. No Termius device was used. Service, privilege and installed-environment boundaries
were simulated. The process test received SIGTERM with a substituted
workload. No actual poweroff, target authorization, electrical transitions
or live equipment tests were performed.
