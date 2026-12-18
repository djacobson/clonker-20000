# Device protocols

The table summarizes Clonker 10000 behavior. Project owner David Jacobson reported the historical equipment results. Linux adapters remain planned and untested. The [device protocol investigation](../engineering/investigations/003_DEVICE_PROTOCOLS.md) gives pinned sources, wire formats, timings, Picture Cycle recipes and proposed experiments.

| Device or transport | First-generation behavior | What success means |
| --- | --- | --- |
| Roku ECP | HTTP POST, typically port 8060. Persistent taps and native keydown/keyup for navigation, skip and volume. Fixed 100 ms volume idle release with bounded keyup retries. | HTTP 2xx or local extension of a hold. Lost release can leave equipment repeating. |
| Denon AVR | Recognized GET paths map to ASCII commands ending in CR on persistent TCP 23, including matching Custom Actions. Volume spacing varies from 50 to 25 ms with input speed. | Local write completed. Incoming status is drained without updating verified state. |
| LG webOS | Sunroom G1 uses WS 3000. Den C6H uses WSS 3001. Assisted pairing fills an editable key field for explicit save. Registered SSAP control discovers a separate pointer socket. | Transmission advances the queue. SSAP replies can fail later. Pointer navigation has no per-button confirmation. |
| Generic HTTP | IPv4 GET or POST with empty body, default port 80. Includes unmatched HTTP and Roku Custom Actions. | A 2xx status line. |
| Wake-on-LAN | One 102-byte UDP magic packet to configured broadcast and port, independent of device endpoint or pairing. | Datagram sent. Wake requires separate observation. |

**Production decisions.** David selected fixed 100 ms Roku braking after adaptive braking proved unsatisfactory on equipment. Keep fixed braking as the Linux baseline. He also confirmed successful receiver tests of the deliberate Denon optimization that lets matching Custom Actions reuse the persistent TCP connection and its pacing.

Picture Cycle depends on TV menus. G1 starts with MENU from a closed menu. C6H launches Quick Settings explicitly. Check focus and actual picture mode before retrying an interrupted sequence.

**Linux validation priority** is standalone LG WSS with plain WS comparison. The intermittent ten-second send stall and separate TLS allocation failure remain unresolved. Test cold and reused sessions, idle recovery and uncertain delivery before combined workloads. Avoid automatic replay after an ambiguous send.
