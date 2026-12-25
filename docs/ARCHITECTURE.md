# Architecture

Clonker 20000 is an input-driven Linux remote control. This is the [approved design](../engineering/decisions/APPLICATION_ARCHITECTURE.md). The Linux application has yet to be implemented or qualified.

## From input to equipment

Physical controls, simulated controls and the CONFIG Test Remote share a command path. Controls express intent without knowing equipment protocols.

| Responsibility | Question it answers |
|---|---|
| Dispatcher and Dumb Queue | When may this action or next Custom Action step run? |
| Device router | Where does the active room configuration direct it? |
| Device adapter | How does this equipment perform the operation? |
| Transport | How are messages exchanged over the network? |

The Dumb Queue bounds pending work. Independent commands can run during a Custom Action wait. Operations and adapters enforce the ordering they need, including [Denon pacing and Roku braking](PROTOCOLS.md). Adapters manage device sessions, including LG pairing, and service replies and releases even when the queue is empty.

For example, arrows and skips act on press. If a press becomes a hold and the user switches rooms, the release still belongs to the original device. Significant execution failures normally cancel pending work globally. Necessary cleanup survives cancellation, though an unreachable device may miss the release. Commands with uncertain transmission outcomes are never replayed automatically.

Equipment owns its state. The remote keeps operational information such as holds and predicted toggle directions. Queue admission, command acceptance and verified equipment changes are different observations.

## Application and feedback

Main assembles subsystems and coordinates operation and shutdown. Each subsystem manages its own resources and instrumentation. Physical controls keep pin assignments centralized and coordinate dedicated input handlers. The display accepts simple status messages and manages OLED updates, replacement and expiry.

Application diagnostics combine a bounded Flight Recorder, Failure Fingerprinting and performance metrics. Subsystems define meaningful events with permanent numeric IDs and descriptive names. Shared facilities preserve primary failure context and support remote retrieval. Linux logs provide additional context.

## RUN and CONFIG

RUN is the primary responsiveness benchmark. CONFIG enables the integrated administrative web interface. The Configuration Editor, recipe chooser, Test Remote and pairing workflows retain the Clonker 10000 experience. Web requests delegate to the same underlying services as the rest of the application.

The initial configuration contract is Clonker 10000 v5 JSON. Compatibility in both directions for supported features still needs verification. Validate and prepare configuration at controlled boundaries. Commands read one authoritative active configuration without repeatedly parsing it.

Unchanged saves leave operation alone. Changed saves may temporarily interrupt controls while preserving safe cancellation, release handling and [durable storage and recovery](PLATFORM.md). CONFIG otherwise needs reasonable physical responsiveness.

## Linux design choices

Prefer mature networking facilities and initially favor non-blocking I/O. Qualify transports and adapters independently against the [Clonker 10000 reference](https://github.com/djacobson/clonker-10000) before building the core. Execution model, libraries, module layout and activation sequence remain open.

[Session](../clonker/net/tcp.py) is the preferred persistent TCP transport. One owner drives nonblocking Linux I/O with service() even while idle. Adapters choose policy, mapping and pacing. Local byte acceptance cannot confirm device execution. There is no automatic replay.

[NativeSession](../clonker/net/tcp_native.py) is a supported option with the same lifecycle. Its constructor mode applies to connect, receive and ordinary writes. Choose `"nonblocking"` (default), `"blocking"` or a positive float in seconds up to 2147483.647. On an established stream, `session.start_write(payload, deadline, mode=0.2)` caps each send for that write only. The selection survives partial sends. Omit mode or pass None to use the session default. Deadlines are absolute monotonic seconds.

- Readiness can go stale. True blocking can hold the owner indefinitely, preventing cancellation, receive maintenance and deadline enforcement inside a call.
- CPython positive timeouts wait synchronously on a nonblocking descriptor. The cap shrinks to the remaining pending budget, including reads during writes. Poll waiting is separate. A service wake time cannot interrupt a native call. Timeout retires the stream.
- Cancel between turns with retire(). Reusable exits and idle take() leave the socket nonblocking. Mode failures retire it even if all bytes were accepted. Inspect the write record before deciding what to do next.
