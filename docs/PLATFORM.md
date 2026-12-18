# Platform

**Status:** Selected, not yet validated on physical hardware.

- Controller: Raspberry Pi Zero 2 W.
- Operating system: Linux; distribution, image and exact version to be confirmed.
- Application environment: Python on Linux (planned; version and dependencies TBD).
- Preferred device access: SSH.
- Networking: use Linux facilities and established libraries where practical.

See the [official board specifications](https://www.raspberrypi.com/products/raspberry-pi-zero-2-w/).

Platform validation will establish boot, network connectivity, SSH, software baseline, GPIO access and power/shutdown behavior. Record actual installed versions and verified setup procedures here as they are established. Battery runtime, startup time and network reliability have not yet been measured.

## Unexpected power loss

The [original remote’s charging transition](HARDWARE.md) makes abrupt power loss a platform risk even if normal shutdown works. The Zero 2 W has yet to undergo this test. Evaluate the following options during platform development. No mechanism has been selected or implemented.

- **Durable atomic configuration saves and backup recovery.** Test interruption during each save stage. Check that startup can recover a complete, valid configuration and that acknowledged changes survive restart. Include a damaged primary and a missing or invalid backup.
- **RAM-based diagnostics and fewer routine storage writes.** Identify frequent writes and measure how much diagnostic evidence would disappear on power loss. Decide what must survive for troubleshooting.
- **Raspberry Pi read-only or overlay filesystems.** Assess protection of the base system, how configuration and backups would persist, and how maintenance and updates would work. Verify which changes survive reboot.
