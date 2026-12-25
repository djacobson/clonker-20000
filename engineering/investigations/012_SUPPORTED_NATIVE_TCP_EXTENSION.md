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
