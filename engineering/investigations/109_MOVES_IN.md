# 109 — The Monster Moves In

## Disposition — January 1, 2027

The Pi Zero 2 W completed direct USB lifecycle qualification with isolated
destinations. Installed release `ba36572bf82b912f9c5b711000fb15a4905e651f`
is **stopped and disabled** with disposable configuration. The independent
development launcher remains available. Battery service qualification
and any live configuration migration require separate approval.

## Initial installation — December 31, 2026

David's Termius screenshots and OLED observations, December 31, 2026.
Pi Zero 2 W, direct USB procedure with DFRobot disconnected. No household
commands. See [appliance gates](../../docs/APPLIANCE.md).

* **A.** Kernel 6.18.65+rpt-rpi-v8, Python 3.13.5, ext4 rw, 25 GB free,
  no failed units, GPIO and I²C group access 0660 and no users reported.
  First USB boot had one brcmf_inetaddr_changed ARP table err=-52 at
  +21.668071 s in the sample (same event in two queries). SSH worked.
  [107](107_UNPLUGGED.md) saw one per battery boot at +23.696119 and
  +23.664115 s with SSH working. Cause unresolved.
* **B.** Installed merged #112 at
  267cd0c5fc95b12c0e808b168315dd2b18417c45. Binary wheel install and
  pip check passed. Development checkout remained clean at 6247e44.
  Root-owned app and venv 0755, no reported non-root or writable group/other
  exceptions among non-links. Root deployment 0700, tool 0700, revision
  0600, unit 0644. Dedicated locked account. Root settings and service-owned
  data 0700, respective files 0600. Import comparisons and service access
  checks passed. Unit initially disabled and inactive.
  First staging script incorrectly excluded empty Room 3 and stopped before
  import. Preserved it and changed six starter endpoints to loopback only.
* **C.** Physical RUN published 2c0244ef activation 1. GPIO and I²C
  groups present, NoNewPrivs 1. Isolated HTTP/1.1 Roku peer saw only
  its HEAD check through held Down startup and release. One fresh tap
  produced one Down keypress HTTP 200. CONFIG tap added none. Listener
  absent in RUN, HTTP 200 in CONFIG, closed on return. David reported
  correct responsive OLED for Den and Sunroom above RUN and unchanged
  CONFIG. Rapid Custom Action transient remains separate.
* **D1.** Down produced keypress, keydown and shutdown keyup, all HTTP
  200. Timed stop 0.667 s, exit 0, inactive and disabled. No restart,
  listener or hardware user reported after six seconds.
* **D2.** Explicit restart with CONFIG selected logged initial RUN then
  CONFIG available, no additional Roku request. Changed Room 3 to Bench
  through the admin API. At boot +1291.587602 s the test observed file
  creation and invoked stop at +1291.587725 s. Application shutdown request
  logged at +1291.633245 s before SAVE_STATUS inactive phase=stopping at
  +1291.688596 s. HTTP 503 inactive. Exact canonical SHA-256 matches for
  primary fc81a517 and backup 2c0244ef, both 0600, no .bak.old. Old graph
  remained at activation 1. Stop command returned 0 in 0.619 s, application
  exited 1 with INSPECT, unit failed and disabled, zero restarts and no
  listener or hardware users shown. Within 45 s but failed the guide's
  exit-0 expectation. Protective stop matches [D34](../decisions/APPLICATION_ARCHITECTURE.md)
  and [047](047_CONFIGURATION_PERSISTENCE.md). Explicit stop does not
  demonstrate restart policy after an uncommanded protective exit.
  David accepted the protective outcome and approved the correction.

## Approved exit policy

The initial build used 1 for both ordinary failure and inspection.
The [CLI](../../clonker/main.py) uses 0 for normal completion and argparse
reserves 2 for usage errors. Reserve 42 for the existing `INSPECT` latch.
All five calls to `_fatal()` retain their existing triggers.

* [Save and discard](../../clonker/main.py) cover durable inactive or
  uncertain saves, and failed retirement of a discarded graph.
* [Pairing](../../clonker/admin_web.py) covers failed target retirement
  and unresolved pairing resources.
* [Physical input](../../clonker/controls/physical.py) covers an unexpected
  exception escaping the reader's recovery loop. Recoverable GPIO faults
  stay on the existing retry path.

The loop error handler could replace a protective result with 1. Feedback
and report cleanup, runner cancellation and console teardown could also
raise or finish after status selection. Keep the same Requests instance
through process cleanup and check its one-way inspection flag last.
Leave ordinary failure handling, HTTP 503, admission fencing, ownership
and no-replay decisions intact.

[RestartPreventExitStatus](../../deployment/clonker.service) excludes only
42. The unit stays failed. This does not persist across explicit starts
or enabled boots. A process killed before returning its status cannot
convey that status. No persistent interlock is proposed. Follow the
[inspection procedure](../../docs/APPLIANCE.md#process-recovery-and-inspection).

## Pi inspection, upgrade and requalification

* **D3.** Inspection before reset confirmed both D2 hashes, six isolated
  endpoints per file, no keys, no outstanding Roku hold and no incident
  files shown. Original archive present, ext4 rw, no further kernel errors.
* **D4.** David approved encrypted transfer to the iPad in place of a
  mounted off-device filesystem. Snapshot diff, decryption comparison
  and SFTP round trip with matching SHA-256 and cmp passed. This was
  not a fresh-media restore. Upgraded to
  `ba36572bf82b912f9c5b711000fb15a4905e651f`. Both archives retained.
  Data and settings compared identical to snapshot, private modes intact.
  No app or venv protection exceptions reported. Pi unit verification
  passed, exclusion 42, restart delay 5 s, three starts per 120 s,
  timeout 45 s. Development checkout clean at 6247e44.
* **D5.** An isolated transient unit used the installed interpreter, app
  and service identity with private devices and network. A simulated
  workload called the real protective latch and returned 0 without
  external stop. INSPECT, true latch, process exit 42, failed unit,
  one invocation and zero restarts after 12 s. Production stayed inactive
  and disabled. This independently tests systemd restart suppression.
* **D6.** Production CONFIG recovered fc81a517 at activation 1. As in D2,
  RUN logged before physical CONFIG. Six loopback targets verified.
  Changed Bench back to Room 3. Stop requested at boot +3392.024298 s,
  application shutdown logged +3392.068959 s before inactive save at
  +3392.125571 s. HTTP 503 inactive, INSPECT and outgoing identity
  fc81a517 activation 1. Primary 2c0244ef and backup fc81a517 matched
  expected bytes, both 0600, no .bak.old. Stop command returned 0 in
  0.618 s. Process exited 42, unit failed and disabled, zero restarts
  after 12 s. No application, hardware users or listener shown.
  E0 records the inspection before restart. F1 covers ordinary crashes.

## Cloud validation of the correction

Python 3.12.14, 224 tests passed using local fixtures and loopback.

~~~bash
python3 -m unittest engineering.probes.{qualify_046,qualify_047,qualify_048,qualify_097,qualify_098,test_lg_application,test_lifecycle,test_reports,test_grouped,test_108,test_109}
~~~

Child processes exercised CLI status collisions, loop failure, late runner
cancellation and cleanup exceptions. Unit assertions check the exact
exclusion and unchanged restart limits. Cloud system verification lacked
access to /run/systemd. User-mode systemd-analyze verify passed on a
temporary copy with only the executable path changed to Cloud Python.
See D4–D6 above for subsequent Pi evidence.

## Automatic startup and recovery — January 1, 2027

David confirmed direct USB as the sole supply with DFRobot disconnected
for the resumed tests, and holding Down as directed through E3, E4 and F1.

* **E0–E2.** On return to wall USB, no disabled-service startup shown.
  Primary and backup passed the D6 hash and isolation checks. Ordinary
  recovery published 2c0244ef activation 1, RUN, no peer traffic, timed
  stop 0.659 s, exit 0. Enabled production and the temporary loopback
  observer together. Both stayed inactive. Observer used Type=notify,
  ordered before production. No change to the installed production unit.
* **E3.** Observer ready +15.063 s, RUN +24.868 s. Owner confirmed OLED.
  Zero requests before the fresh tap, then one POST /keypress/Down.
* **E4.** Observer ready +14.923 s, RUN logged +24.763 s, CONFIG available
  +24.932 s. Both boots published 2c0244ef activation 1, zero restarts.
  Initial and second CONFIG visits returned HTTP 200, listener closed on
  RUN both times. No Roku request. No delayed bind failure observed.
* **Wi-Fi.** One matching ARP error per boot in the samples at +23.740099 s
  (E0), +24.096158 s (E3) and +24.020217 s (E4). SSH worked on all three.
  Same signature across supplies. No causal inference or network changes.
* **F1.** Disabled production before injecting three SIGKILLs against
  distinct ready RUN processes. Replacement detection after 5.390 and
  5.352 s. Third restart job hit “Start request repeated too quickly”.
  NRestarts=3, two actual replacements, MainPID=0, Result=signal.
  Zero peer requests including after the release prompt. Logs establish
  traffic and process outcomes independently of physical hold timing.
* **F2.** Invalid primary rejected, backup fc81a517 activation 1, no
  automatic repair. With all candidates invalid, three starts rejected
  nine files in total and hit the start limit without publication.
  Restored exact primary and backup bytes, service ownership and 0600,
  removed the trial .bak.old. Recovered 2c0244ef activation 1 in RUN.
  Zero unexpected peer commands. Ordinary stop succeeded, exit 0,
  production inactive and disabled. Observer retained for G3.

## Rollback, manual recovery and cleanup — January 1, 2027

* **G1–G2.** Encrypted snapshot round trip and both retained archive
  comparisons against Git exports passed. With production inactive and
  disabled throughout, rolled back to 267cd0c and reinstalled ba36572.
  Both venv checks passed. The exit exclusion was empty on rollback
  and 42 after restoration, matching the installed application each time.
  Private tree comparisons and modes passed throughout. Both revisions
  validated primary 2c0244ef and backup fc81a517. No protection exceptions
  reported. Neither release was started during this maintenance exercise.
* **G3.** Clean independent checkout at
  `6247e44fa06775024002cb5558f167fcb650726e` and its own venv passed
  dependency and launch checks. Physical RUN used a separate verified
  copy of 2c0244ef with six loopback endpoints and no admin options.
  Quiet activation 1, exactly one deliberate POST /keypress/Down, then
  SIGTERM shutdown and exit 0. No live configuration was used.
* **G4.** Temporary observer stopped, disabled and removed. Production
  inactive/dead, disabled, zero restarts, on-failure policy excluding 42.
  Production settings and data still matched the pre-rollback snapshot.
  No GPIO or I²C users, application processes, listeners on 8060 or 9090,
  or failed units were reported. Development checkout remained clean.

## Limits

The observer recorded Roku HTTP requests. The boot ordering included
that observer. No induced Wi-Fi delay, physical media interruption or
battery service run was performed. No populated incident directory was
shown in Pi inventories, so retention of populated slots rests on the
disposable filesystem test. The earlier transient heading during rapid
Custom Action selection remains unexplained and separate from the
verified RUN room presentation.
