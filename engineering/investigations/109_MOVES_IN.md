# 109 — The Monster Moves In

## Direct USB qualification in progress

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
  Pending inspection and owner disposition before restart.

## Review requested before Gate E

[Save handling](../../clonker/main.py#L264-L310) calls `_fatal()` for
both inactive and uncertain outcomes. D2 preserved the previous active
identity while the new revision reached disk. Keep the inspection warning
and distinguish this outcome from ordinary exit 0 in the qualification
criteria. Do not treat exit 1 generally as success.

The [unit](../../deployment/clonker.service) uses `Restart=on-failure`.
Could a protective exit outside an explicit stop restart before inspection?
Review whether inspection-required exits should have a distinct status
excluded from automatic restart, preserving bounded recovery for crashes.
No policy change or independent failure experiment yet. Boot enablement,
faults, recovery, upgrade and rollback remain pending.
