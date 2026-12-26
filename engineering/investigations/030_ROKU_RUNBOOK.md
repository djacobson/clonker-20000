# 030 — Owner-only Pi POST trials

After owner review and merge. Read [method and limits](030_ROKU_POST.md).
Never automate a sequence of stages. Never provoke physical network faults.

## Preparation (non-interactive, no tokens)

Use Termius on clonker-pizero. Use **Clonker - App Shell** (existing
deployment checkout and activated venv) and run the **Clonker - Deploy**
script under the limit below. Allow 10–30 s for setup, maximum 90 s plus
2 s kill grace. Expect clean updated main including the reviewed merge,
correct interpreter and dependencies. Stop on any discrepancy.

```bash
timeout -k 2 90 bash -ec '~/clonker-20000/bin/deploy.sh && git status -sb && git rev-parse HEAD && python -V && python -m pip check && python -B -m engineering.probes.roku_030 --help'
```

Optional local peer verification, approximately 12–25 s, maximum 45 s
plus 2 s kill grace. Require all tests OK before live work if run.

```bash
PYTHONPATH=.:engineering/probes timeout -k 2 45 python -B -W error::ResourceWarning -m unittest -v qualify_030
```

## Before each interactive command

- Owner present throughout. Identify **one** Den Ultra 4850 or Sunroom
  Ultra 4670X by room, model, firmware, numeric address, port and ECP
  permissions. Stop any other controller using this endpoint. Check the
  displayed address before confirmation. Keep addresses private.
- Prepare a harmless menu with room to move both ways and repeat safely.
  No purchases, playback selections, Power or destructive actions.
  Confirm actual audio routing, start at known low level with quiet source,
  impose an independent safe volume ceiling and test independent stop,
  mute and recovery controls before any hold or audio stage. Keep them
  in hand. Den normally uses Denon. Never infer Roku volume routing.
  Skip and log device, stage and reason if unsupported or uncertain.
- Each invocation has **one prompt**. Type only the exact token in the
  corresponding row then Enter within **30 seconds**. This authorizes
  that stage once, including its listed holds and matching releases.
  Wrong token or timeout aborts before POST. Never paste multiple commands.
  Typical times below exclude confirmation. For every row allow at most
  12 s cooperative execution after approval, outer TERM at 45 s from launch
  and KILL at 50 s. Network budgets are 250 ms per phase, 400 ms total per
  request plus separate 500 ms cleanup observation. Never wait for a
  timeout to stop unsafe motion.

|Stage|Exact token|Typical seconds|Expected sequence and observation|
|---|---|---:|---|
|home|RUN-HOME|<1|Home once, verify home screen|
|right|RUN-RIGHT|<1|Right tap, one unobstructed move|
|left|RUN-LEFT|<1|Left tap, one unobstructed move|
|fresh|RUN-FRESH|<1|Right then Left, two connections|
|burst|RUN-BURST|<1|Same pair, look for one reuse|
|short|RUN-SHORT|<1|Same pair 250 ms apart after reply, look for reuse|
|idle|RUN-IDLE|1.5–3|Same pair after 1.5 s, idle retirement then fresh|
|stale|RUN-STALE|5–7|Same pair after 5 s under 35 s retention, check stale then fresh|
|navigation|RUN-NAVIGATION|<1|Right down, 300 ms after acknowledgement up, watch repeat and stop|
|promote|RUN-PROMOTE|<1.5|Right tap, down at 250 ms from press, same 300 ms hold, check extra move|
|brake|RUN-BRAKE|<1|VolumeDown hold, up after 100 ms from acknowledgement|
|extend|RUN-EXTEND|<1|Same down, local demand at +50/+100 ms, up about +200 ms|
|reverse|RUN-REVERSE|<1|Down direction for 50 ms, complete release, Up direction for 100 ms then release|
|mute|RUN-MUTE|<1|From confirmed unmuted, one VolumeMute toggle, check actual mute|
|unmute|RUN-UNMUTE|<1|From confirmed muted at safe underlying level, one VolumeDown tap, observe whether mute clears|

Run isolated taps before pairs. Verify each shorter hold before promotion,
extension or reversal. Authorize reversal only if increasing volume is safe.
Choose one row at a time. Substitute its stage name for home below and
set the address locally. Recheck conditions and reset focus between trials.

```bash
ROKU_HOST='<verified IPv4>'
ROKU_PORT=8060
roku_trial() {
    timeout --foreground -k 5 45 python -Bu -m engineering.probes.roku_030 --host "$ROKU_HOST" --port "$ROKU_PORT" "$1"
}
roku_trial home
```

## Review before proceeding

Expect exit 0, one JSON report, ok true, complete 2xx per listed POST,
all holds resolved at HTTP level, closed retirement per used generation,
no errors, overdue cleanup or recovery required. A retained peer at 5 s
leaves stale behavior unqualified. Review unexpected generation or timing
before continuing. Never force a disconnect.

**Stop immediately** on persistent motion, routing or focus change,
unexpected audio, failure, interruption, missing evidence or uncertainty.
Use independent controls immediately, interrupt once with Ctrl-C if running
and verify actual stop. Socket closure cannot release a key. Do not repeat
commands or start another owner until equipment and transport are reconciled.
Restore safe settings manually.

Record commit, room/model, firmware, route, stage, exit, sanitized JSON and
separate owner estimates of first and last movement, repeats, residual steps,
reversal delay, mute state and recovery. Mark skips and unresolved effects.
