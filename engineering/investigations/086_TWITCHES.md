# 086 — The Monster Twitches

## One owner capture

After the reviewed revision is installed in app/, use the existing SSH
session on wall power with battery disconnected, production and monitor
stopped. No typed tokens, prompts or response deadlines.

```sh
cd ~/clonker-20000/app && ../venv/bin/python -m engineering.probes.gpio_086
```

1. Check the initial display against [085](085_SURGERY.md#owner-results).
   Wait for the baseline line. If unexpected, stop and retain the file.
2. Slowly press and release Up three times, then Down once. Leave roughly
   one second between actions, including press and release. Timing is loose.
3. Turn Volume one detent clockwise, pause, then one counterclockwise.
4. Pause about a second, press Ctrl-C once and wait for the saved path.
   Use Termius SFTP on the same Pi host to download the printed file from
   `/home/clonker/clonker-20000/runtime/gpio-086-*.txt`. Return it privately.
   If the event limit stops capture early, return that file and note the
   last action. Leave further qualification suspended.

## Reading the evidence

The [081 grouped request](081_NERVES.md#owner-closeout) and
[082 unwired replay and monitor work](../../docs/DEVELOPMENT.md#schrödingers-switches)
did not verify native edges. The pipe fake assigns Boolean edge types,
levels, counters and times itself. It tests consumer logic but cannot
validate the binding, IRQ behavior or clock alignment. Target is Debian
13 Trixie ARM64, Linux 6.18.65+rpt-rpi-v8, Python 3.13.5, gpiod 2.6.0.

The [probe](../probes/gpio_086.py) uses production acquire, baseline,
snapshot, consume and Decoder. It retains up to 4096 events in memory
before recovery can discard them. One additional grouped read per batch
can change timing. Its sample interval follows the batch observation,
possibly after further transitions. Compare isolated edges with settled
samples and replacement baselines. No sample reconstructs the waveform.

* **Level.** The [v2 ABI](https://docs.kernel.org/userspace-api/gpio/gpio-v2-line-event-read.html)
  defines logical edges. With active-low, grounding Up should give rising
  and ACTIVE (1), release falling and INACTIVE (0). A repeated inferred
  state trips loss before debounce, phase decoding or selector handling.
  Alternating bounce alone need not trip it. Check for consistent inversion
  across isolated operations versus rapid clusters or repeated directions.
  [Upstream Linux 6.18](https://github.com/torvalds/linux/blob/v6.18/drivers/gpio/gpiolib-cdev.c#L751-L799)
  classifies both edges by reading the logical level in the IRQ thread.
  A second transition before that read could affect classification.
  This is a hypothesis for the Pi build, not evidence of bounce or wiring faults.
* **Sequence.** Upstream increments the request and line counters from zero.
  Replay uses production Sequence.accept including startup drains, first
  expected 1, unsigned wrap and line relearning after a global gap. On that
  gap the displayed prior line expectation is informational. A gap identifies
  discontinuity in delivered numbering, not its cause.
* **Time.** The request selects CLOCK_MONOTONIC, also used by Linux Python
  monotonic_ns(). Only a negative kernel-minus-baseline delta fails. The
  fence follows the grouped read and precedes the last readiness check.
  Look for isolated late delivery around a fence versus systematic offsets
  from observation time. Ordinary userspace delay alone need not fail.

Each consume row expands all three checks even after a failure. The decoder
level freezes for the rest of a lost batch, so inspect the first failure
before interpreting subsequent rows. Baseline drains advance only counters.
The terminal batch at the cap is recorded and evaluated offline only.
The separate quiet-timer snapshot mismatch has a different loss message.
Neither [085 observation](085_SURGERY.md#owner-results) identifies the
failing predicate. Await the owner file before proposing a correction.
