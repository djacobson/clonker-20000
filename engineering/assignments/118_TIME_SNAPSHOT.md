# Chapter 20 — The Monster Learns to Tell Time

## 118 — Time Snapshot

**Closed.** David accepted the [selection model](../../docs/ARCHITECTURE.md#physical-time-snapshot)
implemented in [PR #125](https://github.com/djacobson/clonker-20000/pull/125).
The first recipe remains the initial choice. One backward detent reaches
Time. Leaving and re-entering captures a fresh reading.

### Time and startup evidence

Before deployment, David confirmed successful NTP synchronization on the
Pi and verified the `/run/systemd/timesync/synchronized` marker.
The marker records synchronization during this boot. The
[service](../../deployment/clonker.service) still starts without waiting
for synchronization.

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

### Appliance acceptance

[PR #126](https://github.com/djacobson/clonker-20000/pull/126) restored
compatibility with the installed maintenance helper by removing comments
from `deployment/appliance.py` and moving the recovery and rollback
rationale to the [appliance guide](../../docs/APPLIANCE.md). This
administrative correction left executable behavior unchanged.

David confirmed successful lightweight deployment of merged PR #126 at
`574444dc77c257de88f4890bfc9b2a158121890c`. The service was enabled and
active (running), with result `success`, PID 1150 and zero restarts.
Household revision `287adc27` was active with activation sequence 1.

David confirmed all eight physical exercises passed.

1. The displayed local time was accurate and readable.
2. Pressing the knob on Time was silent.
3. The OLED blanked normally after idle.
4. Leaving and returning to Time produced a fresh snapshot.
5. Selection and wraparound worked in both directions.
6. Time was available in the Sunroom.
7. An unassigned position alternated between Time and NO CUSTOMS.
8. CONFIG took priority over Time.

David’s feedback was “All confirmed above. I love it!”

Chapter 20 is closed. No further qualification or deployment is required.
