# 028 — Owner runbook for the Pi Zero 2 W

**Historical procedure, completed December 26, 2026.** Only the owner runs this on the development Pi
over Wi-Fi to the wired Den Ultra 4850 and Sunroom Ultra 4670X. No equipment
changes or induced faults. [Interpretation and limits](028_ROKU_HTTP.md).

All stages are non-interactive in one Bash shell. No confirmation tokens or
response deadlines. Run one command at a time and inspect the result before
continuing. Durations are planning estimates per device. Each timeout sends
TERM at the stated limit and KILL two seconds later if needed.

## 0. Prepare after merge

No endpoints. Allow about 10–30 seconds, outer limit 90 seconds. Use the
established deployment checkout and existing environment. Stop on any error,
unexpected revision, dirty tree, missing dependency or wrong environment.

```bash
cd ~/clonker-20000/app && source ../venv/bin/activate
timeout -k 2 90 bash -ec '~/clonker-20000/bin/deploy.sh && git status -sb && git rev-parse HEAD && python -V && python -m pip check && python -B -m engineering.probes.roku_028 --help'
```

Confirm clean updated main includes the reviewed change. Verify each address
against the room and model locally. Substitute actual numeric unicast IPv4
values below and adjust each port if necessary. Do not publish addresses.

```bash
DEN='<Den IPv4>'
SUN='<Sunroom IPv4>'
DEN_PORT=8060
SUN_PORT=8060
roku() {
    local limit=$1 host=$2 port=$3
    shift 3
    timeout -k 2 "$limit" python -Bu -m engineering.probes.roku_028 --host "$host" --port "$port" "$@"
}
```

## Gates for every stage

Each invocation requires that room's host and port. Expect exit zero,
one JSON line per pattern or independent pair, all planned successes,
closed retirements, stable FD counts, zero other tasks and no recovery
required. Stop on any failure, timeout, missing evidence, overdue cleanup,
unexpected resource growth or uncertain identity. Keep sanitized output,
room, commit and exit status. Investigate before any new invocation.
Never retry automatically or replace an unresolved owner. A timeout can
leave cleanup unknown. CPU and latency are observations only.

## 1. Check connectivity and XML

Usually a few seconds, outer 15 s each. Expect three fresh GETs, device-info
first, then active-app and apps. Review status, framing and size for each.
Stop on incompatible responses. XML cannot establish room identity.

```bash
roku 15 "$DEN" "$DEN_PORT" check
roku 15 "$SUN" "$SUN_PORT" check
```

## 2. Measure device-info

Each pattern uses ten sequential exchanges per device. Outer 45 s each.
Expect a few seconds for one-shot (ten connections, zero reuse) and burst,
then roughly three to six seconds for spaced (250 ms between exchanges).
Review any loss of reuse against retirement evidence. A peer declining
persistence is a valid observation. Investigate unexplained counts.

```bash
roku 45 "$DEN" "$DEN_PORT" one-shot --count 10
roku 45 "$SUN" "$SUN_PORT" one-shot --count 10
roku 45 "$DEN" "$DEN_PORT" burst --count 10
roku 45 "$SUN" "$SUN_PORT" burst --count 10
roku 45 "$DEN" "$DEN_PORT" spaced --count 10 --gap-ms 250
roku 45 "$SUN" "$SUN_PORT" spaced --count 10 --gap-ms 250
```

## 3. Default retention

About 5–10 s, outer 45 s each. Expect five independent pairs. Check measured
gaps. Reuse is possible below one second. Investigate reuse at 1.5 or 2 s.

```bash
roku 45 "$DEN" "$DEN_PORT" idle
roku 45 "$SUN" "$SUN_PORT" idle
```

## 4. Investigate longer idle periods

About 47–55 s, outer 85 s each. Skip for a device that never permits
retention. Expect four independent pairs. Record reuse or fresh connections
and reasons. Investigate client idle expiry before the 35 s override.
No observed closure through 30 s leaves longer behavior open.

```bash
roku 85 "$DEN" "$DEN_PORT" extended
roku 85 "$SUN" "$SUN_PORT" extended
```
