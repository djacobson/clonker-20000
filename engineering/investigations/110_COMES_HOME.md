# 110 — Production handheld session, January 1, 2027

David accepted production handheld qualification and approved handback
on battery in HOLD with the charger disconnected, household configuration
installed and automatic startup enabled. The service was running at the
last observation. Preserve the independent development environment.

David's Termius results and observations on the Pi Zero 2 W.
[Everyday operation and charging](../../docs/APPLIANCE.md#everyday-handheld-operation)

## Release and private state

Merged #113 at b2fe28b differs from installed ba36572 only in documentation.
The installed 44-file digest matched the Git export including unit and
tooling. All 20 applicable pins matched and pip check passed. No reinstall.
Initial service inactive and disabled, successful last exit, zero restarts,
no drop-ins, no competing hardware users or listeners reported. Independent
checkout clean at 6247e44. Retained [109](109_MOVES_IN.md) recovery policy.

The installed validator accepted two identical household primaries with
revision 287adc27. Neither had adjacent backups in the inventory. A third
primary matched disposable 2c0244ef. Production primary 2c0244ef and backup
fc81a517 were checked separately, older backup absent. Production data and
settings compared equal to the snapshot. Both qualified sources were
included in the encrypted archive. Decryption comparison and iPad SFTP
round trip passed SHA-256 and byte checks. No fresh-media restore.

With approval and service disabled, quarantined both disposable candidates
outside data. Installed unchanged household bytes as sole primary, validated
as clonker-svc, 0600 inside 0700 data. Settings unchanged. USB launch
published 287adc27 activation 1 with zero restarts. David confirmed OLED
feedback. Physical RUN → CONFIG → RUN changed admin availability accordingly
and left no listener on 9090.

## Cold start and owner use

David authorized enablement and charger-free HOLD transition and confirmed
the ACT shutdown sequence. SSH after boot showed active, enabled, zero
restarts, same household revision, activation 1 and RUN at about +24.62 s.
No failed units. David completed Den and Sunroom testing, rated operation
very good and reported recovery from two anomalies. David confirmed repeated Picture and Denon Audio cycles in both rooms.
The session covered Den WSS and Sunroom WS, volume, mute, Roku navigation
and playback controls, room selection and a downloaded CONFIG capture.
The earlier transient room heading remains a separate observation.

David confirmed HOLD, four indicators after a full charge the previous
evening and a room heading above RUN on automatic startup. He found
volume in both rooms as responsive as on the Pico and rated the Custom
Action knob and visual selection feedback highly. This is an owner
assessment. Four indicators do not establish remaining operating time.

## Private capture review

The manual CONFIG capture covered 193 requests and 193 completed, accepted
terminal results with no cleanup failures. No recorder overwrites or
rejections. Queue empty at capture, peak two outstanding. OLED ready with
zero retries and no reported error. These outcomes describe application
processing, not independently observed device effects.

* **Sunroom picture pause.** All eight five-step cycles completed. The
  first took 1.714 s including about 199 ms for its first LG command with
  new parent and pointer connections. The other seven took 1.515–1.528 s
  with reuse. Maximum dispatch lateness across 40 steps was 2.166 ms.
  Connection setup could explain a first-cycle pause. The owner did not
  identify which cycle paused and local sends cannot time the TV display.
* **Two apparently missed Home presses.** After the last audio cycle and
  before Down, the eight GPIO entries form two all-input pass-limit
  inhibitions 3.54 s apart. Each recovered and verified the room in about
  90 ms. No action request entered the queue in that interval. This fits
  the reported sequence but the evidence does not identify the triggering
  pin or establish which presses were lost. See [GPIO acquisition](../../clonker/controls/gpio.py).
* **Apparent double Home.** After Down and Up, two separate controls-origin
  Home requests arrived 192.6 ms apart. Each dispatched within 1 ms at
  depth one, generated one HTTP exchange with status 200 and completed
  with depth zero. The first completed about 133 ms before the second
  request. [Home is a single push](../../clonker/controls/physical.py).
  No queued replay or HTTP retry explains this pair. The capture cannot
  distinguish two physical presses from duplicate input recognition.

No inspection trigger identified. If the behavior recurs, investigate
physical input acquisition separately. Preserve current policies.

## Passive sample after use

* Same main PID after 19 min 04 s, active, zero restarts, 1.4% lifetime
  CPU, 56,536 KiB RSS, 238 MiB available and 0 of 414 MiB swap used.
  [105](105_GRADUATES.md) recorded 55,120 KiB RSS and about 0.52% CPU.
  Workloads and sampling differ. No causal comparison.
* CPU 37.6 °C early and 38.6 °C later, throttled=0x0. Writable ext4,
  25 GB free. Wi-Fi up, SSH working. Only kernel error shown was the
  recurring ARP err=-52 at +23.952 s, also seen on USB and in
  [107](107_UNPLUGGED.md). No evidence here of a second occurrence.
* Service journal filter counted eight GPIO acquisition events, zero OLED
  failures, INSPECT events, warnings or errors. Counts alone cannot explain
  individual gestures or prove equipment response.

Keep charging physically disconnected. Charger transition continuity,
loaded voltage margin and endurance remain unresolved.
