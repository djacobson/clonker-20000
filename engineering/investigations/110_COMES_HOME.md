# 110 — Production handheld session, January 1, 2027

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
very good and reported recovery from two anomalies. Capture review and
owner confirmation of physical details remain open. Do not attribute the
anomalies to GPIO or the earlier transient room heading without correlation.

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
