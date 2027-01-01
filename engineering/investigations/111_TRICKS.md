# 111 — The Monster Learns New Tricks

## Review baseline

PR #114 merged at 2751d5a. Its source matches the [installed
ba36572](110_COMES_HOME.md). The new branch changes no production
installation. Retain [disconnected charging](../../docs/HARDWARE.md#dfr0969-supply).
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
renameat2 RENAME_EXCHANGE. Require local filesystem support. The pending
record overrides the revision during interruption. Recovery compares both
whole trees with the retained releases before completing publication.
The full installer still rebuilds in place. Stop on incomplete or
conflicting evidence. No automatic fallback, restart or failed-state reset.

## Authorization and retirement

NoNewPrivileges prevents ordinary setuid sudo elevation. Keep it enabled.
Use logind PowerOff(false) through fixed busctl arguments. The proposed
polkit rule requires the dedicated user, system unit and NoNewPrivileges.
[Upstream polkit 126](https://github.com/polkit-org/polkit/blob/126/docs/man/polkit.xml)
documents both subject fields. Verify the target implementation. Any code
running within that boundary gains ordinary poweroff authority. Additional
sessions and inhibitors can deny the request. Do not widen the grant
without review. A successful pkcheck proves the ordinary action only.

The production path consumes the verified selector event once per process.
Preserve D42 timing and leave the development display and monitor harmless.
The guard is durable before the request. It never initiates one. Exit 42
alone would not inhibit a cold start. Check the guard before acquiring
hardware and clear it only on clean SIGTERM retirement. Failure or timeout
leaves the remote available for inspection. A new request needs a fresh
process and gesture. Preserve volatile evidence before testing.

## Two owner exercises pending

1. **Maintenance on stable power with ample reserve.** Obtain separate
   approvals for administrative changes and deployment of the reviewed SHA.
   Verify the target binaries, policy and actual service identity first.
   Record the old ID, enabled state, private snapshot comparison and venv
   inode. Prepare during normal operation. With a clean disabled stop,
   demonstrate update, verified lightweight rollback and reapplication
   before a single explicit enable and start. Recheck unchanged private
   trees and venv before starting. Verify installed content, household
   revision, fresh activation, running/enabled status and representative
   operation. No reboot or battery disconnection is needed.
2. **One separately approved transition.** Begin on battery in HOLD.
   Observe charger insertion. Stop on any reset or unexpected behavior.
   With evidence collection ready, perform the CONFIG handshake and
   observe service retirement via a remote journal follower while available.
   Require independent ACT confirmation per [everyday operation](../../docs/APPLIANCE.md#everyday-handheld-operation).
   Never remove the charger on uncertain halt. Only after confirmed halt
   remove it once. Observe whether the Pi starts. If it stays halted with
   charger absent, double-press OFF, confirm darkness, isolate the USB-A
   feed and use the normal deliberate HOLD cold start. Check fresh boot ID,
   read-write filesystem and kernel journal, failed units, absence of the
   guard, startup state, expected revision and representative remote use.
   Treat incomplete cleanup evidence as unresolved. Stop on electrical
   concerns, filesystem errors, failed cleanup or unexpected behavior.
   Keep stable power and inspect before further operation.

No charger campaign, deep discharge or endurance claims. Even a successful
transition needs David's acceptance before changing the routine procedure.

## Cloud qualification

183 Python tests passed with loopback peers and pinned physical/display
dependencies. The policy probe passed separately. Reproduce from the
repository root with Bash.

~~~bash
python -m unittest engineering.probes.test_{111,100,102,108,109,controls,display,lifecycle,reports,diagnostics,grouped,gpio_086,gpio_090}
node engineering/probes/policy_111.js
~~~

Disposable Git archives exercised real directory exchange, both interruption
points and rollback. Service, privilege and installed-environment boundaries
were simulated. The process test received SIGTERM with a substituted
workload. No actual poweroff, target authorization, electrical transitions
or live equipment tests were performed.
