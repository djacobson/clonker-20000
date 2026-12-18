# Protocols

**Status:** First-generation protocol inventory; no Linux adapters are implemented or validated yet.

| Equipment / mechanism | First-generation reference | Second generation |
|---|---|---|
| Roku | ECP over HTTP; native held keys | Planned |
| Denon | Persistent TCP; discrete volume commands | Planned |
| LG webOS | Authenticated SSAP and pointer WebSocket control; assisted pairing | Planned |
| LG encrypted WebSocket (WSS) | Implemented, intermittent failure unresolved | Priority validation |
| Generic HTTP | Configurable GET and POST | Planned |
| Wake-on-LAN | UDP magic packets | Planned |
| Apple TV / Amazon Fire TV | Future possibilities | Future possibilities |

Device protocol behavior and recovery semantics will be extracted from the original source and confirmed through controlled Linux tests. No compatibility claim for a Linux adapter is established by the first-generation results.

The original [Firmware & Network reference](https://github.com/djacobson/clonker-10000/blob/main/docs/FIRMWARE_NETWORK.md) and [Device Adapter Design](https://github.com/djacobson/clonker-10000/blob/main/docs/DEVICE_ADAPTER_DESIGN.md) are starting references. Record established mechanism-specific details here; experimental evidence belongs in engineering/investigations.
