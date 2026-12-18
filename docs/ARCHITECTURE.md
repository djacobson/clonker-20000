# Architecture

**Status:** Conceptual architecture; no Linux application has yet been implemented.

## Inherited reference behavior

In the Clonker 10000, physical controls and the browser remote share one dispatcher. The Dumb Queue lets eligible work proceed during a Custom Action wait. Adapters continue servicing releases and replies after the queue empties. A queued action, an accepted command and a verified equipment change represent different levels of evidence.

See the [source review and proposed regression checks](../engineering/investigations/002_APPLICATION_ARCHITECTURE.md) for the original behavior and open questions.

## Planned Linux architecture

```text
Physical controls / simulated controls
                |
          Action dispatcher <--- Room / device configuration
                |
            Dumb Queue
                |
          Device adapters
                |
        Shared network facilities
                |
          Linux networking
                |
          Home theater equipment
```

This is a conceptual model, not a commitment to a particular Python concurrency or transport implementation.

- Inputs express generic intent, independent of equipment protocols.
- Configuration selects the active room and device destinations.
- Scheduling coordinates command execution, waits and recovery.
- Adapters own manufacturer-specific behavior and connection management.
- Track commanded behavior separately from verified equipment state.
- Prefer mature libraries and operating system facilities. Reevaluate CircuitPython-specific workarounds before transferring them.

The original [Clonker 10000 architecture](https://github.com/djacobson/clonker-10000/blob/main/docs/ARCHITECTURE.md) is the engineering reference. Linux execution model, configuration schema and diagnostic implementation remain open.
