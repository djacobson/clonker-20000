# Chapter 20 — The Monster Learns to Tell Time

## 118 — Time Snapshot

David authorized DE-007 on main at `735c468`. Add one permanent local
selection to the physical Custom ring at every verified position. Preserve
existing command admission, Shift, GPIO recovery, CONFIG and OLED ownership.
No Runtime Reset, deployment or merge.

### Owner review

Review the [selection model](../../docs/ARCHITECTURE.md#physical-time-snapshot).
The proposal keeps the first recipe as the initial choice. One backward
detent reaches Time. A tap there stays silent, including after idle.
Leave and re-enter for a fresh reading. No new gesture is proposed.
Main had no per-room history beyond the current dispatcher cursor.
Empty physical scroll previously said “No actions” for assigned rooms
and was suppressed for unassigned positions. Both now use NO CUSTOMS.

### Time and startup evidence

The [platform record](../../docs/PLATFORM.md) reports America/Chicago,
a synchronized clock and retained time synchronization.
[clonker.service](../../deployment/clonker.service) orders after
network.target with no sync prerequisite. The checkout provides no live
Pi access or confirmation of the current provider. Verify the marker
before accepting this policy. A provider that never writes it will always
produce Time unavailable. No service, startup or network changes.

### OLED previews

Production renderer, 128×64 monochrome, Pillow 13.0.0.

![9:29 PM](118/929PM.png)
![12:00 AM](118/1200AM.png)
![11:11 AM](118/1111AM.png)

### Automated evidence

226 tests passed on Linux with fake GPIO, loopback peers and simulated
panels. Run from the repository root with the project dependencies in Bash.

```bash
python -m unittest engineering.probes.qualify_{097,098,099} \
  engineering.probes.test_{100,102,108,109,111,controls,buttons_117,display,rotary_recovery,snapshot} \
  engineering.probes.test_gpio_{086,090,lab}
```

[Focused tests](../probes/test_snapshot.py) check frozen frames, entry-only
reads, worker output through idle, room and mode guards, Shift, traversal,
empty positions, uncertainty, no pending work and no peer requests.
Four recovery fixtures now distinguish landing on Time from selecting a
recipe. Code review traced entry through physical feedback to Display only.
The dispatcher supplies the current cursor. No submit, timer, diagnostic,
adapter or transport path was added.

### Proposed appliance acceptance after separate deployment approval

1. Check `timedatectl status`, `systemctl is-active systemd-timesyncd` and
   `stat /run/systemd/timesync/synchronized` on the Pi. Compare the OLED
   with local time. If encountered before sync, expect Time unavailable
   until a fresh selection after sync.
2. From the first recipe, turn back just before a minute boundary. Check
   readability, frozen digits across rollover, silent tap and normal idle
   blank. Tap again while blank, then turn away and back for fresh time.
   Check both wrap directions without running a recipe.
3. Visit available empty and unassigned positions. Alternate Time and
   NO CUSTOMS. Enter CONFIG on Time, confirm mode priority while turning,
   then return to RUN and verify ordinary room selection. Skip absent
   room types without editing household configuration.

No physical results claimed. No equipment requalification requested.
