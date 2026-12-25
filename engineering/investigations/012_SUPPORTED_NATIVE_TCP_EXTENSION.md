# 012 — Supported native TCP extension

The owner approved optional support without a current consumer. [011](011_NATIVE_TCP_IO_FLEXIBILITY.md) demonstrated distinct behavior on Linux and Pi. An adapter can now compare policies for discrete commands on a persistent stream without duplicating connection management. There is no evidence yet that a particular device benefits. Use [Session](../../clonker/net/tcp.py) by default.

## Review

- [NativeSession](../../clonker/net/tcp_native.py) adds two fields and wraps setup, receive and send. Only standard library imports. No changes to the base module or its callers. Keep fresh poll registration per 011. Rerun both suites when changing the shared private methods, service sequencing or ownership.
- Require literal mode strings or positive finite float seconds within Linux signed poll milliseconds. Reject oversized timeouts before touching the stream. The prototype allowed unrepresentable values and equality-based matches from unrelated objects. Only successful base admission commits the write selection. Every suffix uses that selection. Receive keeps the constructor policy and runs first on joint readiness.
- The prototype could swallow BlockingIOError from entering receive mode as stale readiness. Wrap that transition failure and equivalent restoration failures in RuntimeError with the original cause. A recoverable would-block must restore successfully. Fatal I/O failures go directly to retirement so restoration cannot mask them. The base preserves close errors as diagnostic notes.
- Shared send accounting precedes restoration. Even a complete write can accompany a service failure and closed socket. Preserve accepted counts and never infer execution or replay. Cancel between turns by retiring and dropping the suffix. Only idle established sockets transfer, already nonblocking.
- True blocking can prevent service indefinitely. Positive timeout uses CPython synchronous waits clipped to the remaining operation deadline. Delayed returns remain possible. See the [transport reference](../../docs/ARCHITECTURE.md) for caller obligations.

## Codex loopback

Linux 6.18.64 x86_64 glibc 2.41 CPython 3.12.14. Sandbox socket creation was denied. Both externally guarded suites passed with loopback access.

| Suite | Passed | Seconds | Observations |
|---|---:|---:|---|
| 010 | 8/8 | 0.779 | 1,000 exchanges, sampled descriptors 7/9, pressure 6144 / 6144 / 12288 with 8192 outstanding |
| 011 against production | 8/8 | 0.638 | First sends accepted 6144 nonblocking, 6144 timed and 65536 blocking. Stale reads took 151.09 ms blocking and 50.77 ms timed against 50 ms pending. |

Three added tests cover admission and forced short sends with reverse input and default recovery, receive transition faults, and primary send failure with restoration fault armed. Existing coverage includes completed-send restoration failure, cancellation, replacement and transfer. No unexpected behavior requiring extended churn.

## Owner Pi regression

From the reviewed checkout root with project venv active and assertions enabled, run once with external guards. Expect two eight-test passes. Stop on failure or timeout.

```sh
git rev-parse HEAD
PYTHONPATH=. timeout -k 2 60 python3 -B engineering/probes/qualify_010.py &&
PYTHONPATH=. timeout -k 2 60 python3 -B engineering/probes/qualify_011.py
```

LINUX-TCP-05 covers the earlier prototype. No deployment or equipment contact here. Wi-Fi, sustained single-process operation and integrated responsiveness remain open.

## LINUX-TCP-06 — owner production regression, December 24, 2026

David ran dc262a0 on Raspberry Pi Zero 2 W, Linux 6.18.65+rpt-rpi-v8,
aarch64, glibc 2.41, CPython 3.13.5.

Default persistent TCP passed 8/8 in 1.838 s with 1,000 lifecycle exchanges.
Client/peer PSS started at 19426/15893 KiB and measured 16875/16025 KiB
at each of 250, 500, 750 and 1000 cycles. Descriptors stayed at 7/9 and
orphans at zero throughout sampling. TIME_WAIT went from 1 to 1001.
TCP memory started at zero and measured 237 pages from cycle 500 onward.
Pressure resume, expiry and replacement accepted 6144 / 6144 / 12288 bytes
with 8192 outstanding output bytes. Deadline overrun was 0.046561 ms.

Supported NativeSession passed 8/8 in 3.441 s including all new production
extension regressions.

| Policy | First send bytes | First send ms | Stale-readiness receive ms |
|---|---:|---:|---:|
| Nonblocking | 6144 | 0.154321 | — |
| Blocking | 65536 | 61.309865 | 151.177129 |
| Positive timeout | 6144 | 0.112186 | 51.146311 |

Reused poll, fresh poll and complete service measured 3512, 7082 and
19055 ns/call respectively. Both implementations qualify for this stage.

Pi lifecycle coverage totals 19,000 documented exchanges (13,000 in 009,
3,000 in 010, 2,000 visible in 011 and 1,000 here). The 20,000 estimate
includes 1,000 inferred from the guarded loop reaching Run 3 in
[011](011_NATIVE_TCP_IO_FLEXIBILITY.md). Run 2 suite output was unavailable.
No progressive warm PSS accumulation or descriptor leakage was observed.
Final post-run idle recovery was unmeasured.

After [equipment qualification](015_REAL_DEVICE_DENON_QUALIFICATION.md),
nonblocking Session remains the first-class default. NativeSession remains
a supported option with nonblocking, positive-timeout and true blocking
I/O. True blocking offers no cooperative deadline guarantee.
