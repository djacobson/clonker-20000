# Architecture

**Status:** Conceptual architecture; no Linux application has yet been implemented.

The Clonker 20000 inherits the first generation's separation of physical controls, generic intent, scheduling, device behavior and networking.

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
