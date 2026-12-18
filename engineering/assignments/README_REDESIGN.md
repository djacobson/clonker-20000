# Assignment 001 — Clonker 20000 README redesign

**Chapter:** 1 — Same Monster. Bigger Brain.  
**Status:** Approved for implementation by David Jacobson, 2026-12-17.  
**Target:** `djacobson/clonker-20000` (start from current `main` and prepare a reviewable change).  
**Source:** `djacobson/clonker-10000` at commit `dfeb9114b4d0e1e8fae5af1aeead9e4e6e39fcfb` (read-only).  

## Objective

Implement the complete README content below and bring over the exact original image assets it references. The project owner and ChatGPT have agreed on the editorial direction, wording of the proposed new sections, preservation of the full manifesto, and organization. The assembled copy below is the implementation baseline; the final result is subject to owner review before merge.

This assignment deliberately tests the GitHub-to-Codex handoff workflow, not Linux application development.

## Authorized scope

- Replace only the root `README.md` with the content between the README_BEGIN and README_END HTML comments below (excluding the marker lines themselves).
- Add only the ten existing image assets listed below under `images/`, preserving their names, format and bytes.
- Leave this assignment file in place for review; do not delete it.
- Do not modify `AGENTS.md`, create the proposed technical documents, copy firmware, introduce application code, deploy to equipment, change the original repository, or merge a pull request.
- Read and respect the target repository's `AGENTS.md`.

## Image asset manifest

Source paths are identical to target paths. The Git blob IDs and sizes were obtained from the original repository's GitHub images directory. Retrieve only these assets at the pinned source commit; verify Git blob IDs with `git hash-object <file>` if possible. Do not generate substitute photographs or use stock board images. David will supply his own side-by-side board photography later.

| Asset | Source Git blob | Bytes |
|---|---|---:|
| `images/clonker_final.jpeg` | `5bffb2e954651d113a7627c082f6825c4a86555c` | 3432740 |
| `images/main_knobs.jpeg` | `488296a7ffe35006e00b19715237cb00d396cb4e` | 1614560 |
| `images/tmp_toggle.jpeg` | `14ca29632279ba47601d73d18301520a48b9cbfa` | 2428955 |
| `images/nr1_nuclear_sub.jpeg` | `578e1be7d26f511549cef2bce803cd859d1c04d8` | 176732 |
| `images/vintage_zenith_remote.jpeg` | `85ab176d2942b86cbba7a4a48516b31391c45924` | 179107 |
| `images/clonker_prototype2.png` | `01015201e1a8c540a9860498c20d29cb2f1cd565` | 2475131 |
| `images/clonker_nervous_system.jpeg` | `c83aeaa8d8342a85ff4a706868aa0ca34c413b0a` | 6086724 |
| `images/clonker_config_sample.png` | `41397aa5cfdc543c9ded4f465800680c0054a135` | 1446376 |
| `images/clonker_brain.jpeg` | `abce564c31ebf14fcf85fc1e82e87bd6b7fed40a` | 4421299 |
| `images/custom-vette.jpeg` | `e56cb25dd8df59666e322f2578ece53afffa1d87` | 173814 |

If the environment cannot access the original repository or any required images, report the precise blocker rather than substituting images or claiming a complete result. Do not present a README with broken relative image paths as ready for merge.

## Verification and completion

1. Confirm the target repository and branch baseline, read `AGENTS.md`, and read this assignment in full.
2. Copy the specified README body faithfully. Do not rewrite the voice, jokes, architecture or design decisions. Minor Markdown/rendering corrections are permitted if needed; describe them. Any substantive content change requires owner approval.
3. Retrieve the original image files and confirm bytes or blob identity and that every local image path in the README resolves.
4. Cross-check published board specifications with Raspberry Pi's official product pages/product briefs and GPIO documentation linked in the text. The hardware comparison was already checked during assignment preparation. If external access is restricted, report that verification limitation and retain the supplied facts; flag any discrepancy instead of silently changing content. The ratio labels are specifications, not benchmarks.
5. Confirm the relative AGENTS.md link resolves, planned docs are listed without broken links, and first-generation photos, capabilities and Gremlin status are clearly distinguished from planned second-generation work.
6. Check headings, Markdown/HTML formatting, diagram, tables, and Git diff (including whitespace checks where practical). If visual rendering cannot be checked, state that.
7. Report what changed, files affected, checks performed, limitations and remaining issues. Prepare a change for PR review; do not merge, deploy, or implement anything outside scope. Do not claim hardware testing took place.

## README content (copy only the material between the markers)

<!-- README_BEGIN -->
# THE CLONKER 20000™

### Less sleek. More CLONK. Bigger brain. ⚡🔩

**Same Monster. Bigger Brain.**

*Second-generation experimental home theater and Hi-Fi remote control, with an unreasonable appreciation for substantial metallic controls.*

<p align="center">
  <img src="images/clonker_final.jpeg" width="350" alt="Original Clonker case">
</p>

<p align="center">
  <img src="images/main_knobs.jpeg" height="150" alt="Clonker main knobs">
  &nbsp;&nbsp;
  <img src="images/tmp_toggle.jpeg" height="150" alt="Clonker room toggle concept">
</p>

*Photographs from the first-generation Clonker project. The Linux-based second generation is at the beginning of development.*

## The Clonker Has Graduated.

The original Clonker 10000 began with a simple objective: build the home theater remote control I've always wanted.

Fewer buttons. Bigger switches. Beautiful metallic knobs. Real tactile feedback. Modern Wi-Fi control.

Somewhere along the way, a Raspberry Pi Pico, a collection of magnificent controls, and an unreasonable amount of ambition became an actual working remote control.

It operates multiple home theater systems. It speaks several different network protocols. It has configurable Custom Actions, rechargeable power, and a rather impressive collection of engineering documentation.

It also weighs 1.8 pounds.

**The Monster lives.**

Now we're giving it a bigger brain.

The Clonker 20000 will replace the original Raspberry Pi Pico 2 W and CircuitPython platform with a Raspberry Pi Zero 2 W running Linux.

Not because the original design failed. Quite the opposite. The original Clonker demonstrated that the design works.

We're keeping the successful ideas, the tactile controls, the engineering philosophy, and quite possibly the same big-ass, honkin' enclosure.

*(Possibly steampunk-ish. Definitely not something that disappears between sofa cushions.)*

The original [Clonker 10000](https://github.com/djacobson/clonker-10000) remains a working implementation and an engineering reference in its own right.

**The brain is replaceable. The philosophy is not.**

*Industrial design department still missing. Marketing department still disbanded.*

---

## Why Does This Thing Exist?

I dislike modern remote controls.

Not because they're modern. I like modern technology.

I dislike the tiny, nearly indistinguishable rubber buttons, the obsession with sleekness, and the apparent assumption that everybody operates their television while staring directly at the remote.

**Humans are tactile beasts.**

I want to reach for my remote in pitch-black darkness, immediately recognize what I'm touching, and operate the important functions without looking.

I want my fingertips to encounter the kind of beautiful metallic knobs and substantial switches normally reserved for high-end Hi-Fi equipment, industrial control panels, and nuclear submarines.

Some vintage remotes came close.

<p align="center">
  <img src="images/nr1_nuclear_sub.jpeg"
       height="300"
       alt="NR-1 Nuclear Submarine"
       style="vertical-align: top;">
  &nbsp;&nbsp;
  <img src="images/vintage_zenith_remote.jpeg"
       height="300"
       alt="Vintage Zenith Remote"
       style="vertical-align: top;">
</p>

And when I press a button, I'd like my aging ears to hear a satisfying little **CLONK**.

Thus was born The Clonker 10000.

Because apparently the only way to get the remote I want is to build the damn thing myself.

---

## The Clonker Design Manifesto

**The Clonker is not a return to the past. It's a selective rescue operation.**

Once upon a time, remote controls had real buttons, satisfying mechanical feedback, and enough heft to remind you that you were holding an actual piece of equipment.

Unfortunately, they also had 117 buttons, six POWER switches, three mysterious INPUT selectors, and a row of controls nobody had touched since the Reagan administration.

Then came the modern remote: sleek, minimalist, and apparently designed for people with microscopic thumbs, perfect eyesight, and a deep emotional attachment to sponsored streaming services.

**The Clonker rejects the worst of both eras.**

We're keeping:

- Big, beautiful metallic switches and knobs.
- Fewer, thoughtfully chosen controls.
- Essential functions you can operate in complete darkness.
- Mechanical feedback that leaves no doubt something happened.
- Repairability and accessible internals.
- Modern Wi-Fi connectivity, configurable commands, and software updates.
- A healthy appreciation for vintage Hi-Fi equipment and nuclear submarines.

We're throwing overboard:

- The 117-button remote with six different POWER buttons.
- Microscopic rubber chiclets masquerading as controls.
- Sponsored streaming-service buttons.
- Sealed enclosures and microscopic proprietary screws.
- Complicated universal-remote programming rituals.
- Manufacturer IR code archaeology.
- Elaborate activity wizards that lose their minds when somebody manually changes an input.
- Anything designed primarily to look fabulous in a marketing photograph.

### The Harmony Memorial Department

I remember the Logitech Harmony era.

Those remotes were an ambitious attempt to bring order to the home theater industry's spectacular mess.

I respect the effort.

I also remember the configuration software.

The Clonker keeps the useful idea — one configurable controller for multiple devices — and leaves the infrared archaeology behind.

No hunting through 400 manufacturer codes. No teaching one remote to blink at another. No spending Saturday programming a *Watch TV* activity that gets confused when somebody turns the receiver on manually.

The design uses network commands and readable configuration.

No IR is planned for the current version, although future optional support isn't ruled out.

**We want to watch the movie, not spend Saturday teaching the remote what a movie is.**

### Credit Where Credit Is Due

A respectful tip of the hat to companies making simplified, large-button remotes for seniors and people with accessibility needs.

They're addressing genuine problems, and I applaud them.

The Clonker isn't intended to replace or compete with those products.

I'm simply wondering why tactile, easy-to-find controls, sensible button counts, and straightforward operation shouldn't be desirable for *everybody*.

After all, you shouldn't have to qualify for a senior discount to get a volume button you can find in the dark.

**Accessibility isn't a niche feature. Sometimes it's just good engineering.**

### Serviceability Is a Feature

The enclosure should be something you can open, inspect, modify, and repair.

I'm seriously considering actual lunchbox-style latches.

And a real internal work light.

Because if servicing your remote requires three proprietary screwdrivers, reading glasses, tweezers, and holding a flashlight in your teeth, somebody has lost the plot.

These are design ideas, not completed hardware features.

**The Clonker isn't retro. It isn't minimalist. It's selectively maximalist.**

Maximum attention to the things that matter. Minimum tolerance for everything that doesn't.

---

## A New Brain. Not Necessarily a New Body.

<table>
  <tr>
    <th>The Original Brain</th>
    <th>The New Brain</th>
  </tr>
  <tr>
    <td align="center">Raspberry Pi Pico 2 W</td>
    <td align="center">Raspberry Pi Zero 2 W</td>
  </tr>
  <tr>
    <td align="center"><i>Small but remarkably ambitious.</i></td>
    <td align="center"><i>Apparently, ambition requires more RAM.</i></td>
  </tr>
</table>

*Side-by-side photographs of the actual boards will be added when available.*

| Specification | Clonker 10000 | Clonker 20000 |
|---|---|---|
| Platform | Microcontroller | Single-board computer |
| Processor | RP2350 | RP3A0 package (Broadcom BCM2710A1) |
| CPU architecture | Arm Cortex-M33 (also supports alternative RISC-V cores) | Arm Cortex-A53 |
| CPU cores | 2 | 4 |
| Nominal clock | 150 MHz | 1 GHz |
| CPU architecture width | 32-bit | 64-bit capable |
| Physical RAM | 520 KB SRAM | 512 MB SDRAM |
| Storage | 4 MB onboard flash | microSD |
| Board dimensions | 51 × 21 mm | 65 × 30 mm |
| GPIO | 26 exposed GPIO | 40-pin header with 28 GPIO¹ |
| Analog inputs | 3 | None natively |
| Wi-Fi | 2.4 GHz | 2.4 GHz |
| Bluetooth | 5.2 | 4.2 |
| Runtime | CircuitPython | Python on Linux (planned) |
| Networking | Embedded TCP/IP stack | Linux networking stack |
| TLS | Embedded implementation | OpenSSL-backed Python TLS (planned) |
| Execution | Cooperative application | OS-managed multitasking (application model TBD) |
| Development interface | USB / REPL | SSH (preferred) |
| Startup | Microcontroller boot | Linux boot |
| Power consumption | Lower | Expected to be higher; measure on actual hardware |
| Shutdown | Direct power removal | Controlled shutdown preferred |

¹ Two of the Zero's 28 GPIO pins (GPIO0 and GPIO1) are conventionally reserved for HAT identification, leaving 26 for ordinary use. Pin counts alone do not establish wiring compatibility.

Specifications: [Raspberry Pi Pico 2 series](https://www.raspberrypi.com/products/raspberry-pi-pico-2/) and [Raspberry Pi Zero 2 W](https://www.raspberrypi.com/products/raspberry-pi-zero-2-w/), with their respective product briefs; see also [Raspberry Pi GPIO header documentation](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#gpio).

### A Bigger Brain, by the Numbers

- Approximately **1,000×** the physical RAM.
- Approximately **6.7×** the nominal CPU clock frequency.
- **2×** the processor cores.
- Approximately **1.82×** the board footprint.

These are hardware specification ratios, not application performance benchmarks. Linux itself consumes some of those resources.

The original Clonker accomplished a remarkable amount with 520 KB of RAM.

The new brain has approximately a thousand times as much.

Of course, we've also invited an entire operating system into the enclosure, so not all of that belongs to us.

But for a remote control that spends most of its time asking televisions, receivers and streaming devices to do relatively simple things, the Raspberry Pi Zero 2 W offers an intriguing amount of computational headroom.

**Substantial metallic knobs. Substantial computational resources.**

The Monster has always been selectively maximalist.

---

## Why Give the Monster a Bigger Brain?

The Clonker 10000 demonstrated that a remarkably capable, configurable, multi-room home theater remote could be built around a small microcontroller running CircuitPython.

The challenge wasn't reading buttons, turning knobs, displaying information, or deciding which device should receive a command.

The challenge was increasingly the plumbing underneath those commands.

Modern home theater equipment presents an entertaining assortment of manufacturer-specific networking interfaces, authentication mechanisms, persistent connections, encrypted WebSockets, and occasionally questionable interpretations of what constitutes a documented API.

The original Clonker successfully navigated much of that territory. Along the way, however, we spent considerable engineering effort investigating behavior within the embedded networking and runtime infrastructure.

One particularly persistent intermittent WSS failure became affectionately known as **The Gremlin**.

The Clonker 20000 takes a different approach: build upon mature operating system networking facilities, established Python libraries, and substantially greater computing resources.

The objective is to spend more engineering time making the remote better, and less time investigating the infrastructure beneath it.

Linux introduces challenges of its own, particularly in power consumption, startup behavior, shutdown management and physical hardware integration.

We intend to investigate those just as thoroughly.

**We're not replacing the engineering philosophy. We're changing the engineering environment.**

As for the Gremlin, it remains an unresolved inhabitant of the original CircuitPython implementation.

Whether it has a forwarding address remains to be determined.

---

## What Does the Clonker Actually Do?

The Clonker is a configurable Wi-Fi remote for multiple home theater systems.

Instead of maintaining separate physical controls for every device, it sends generic actions to equipment selected through the current room's configuration.

The following describes the proven first-generation design and our intended starting point for the Clonker 20000. The Linux implementation has not yet been developed or validated.

### Fourteen Fundamental Actions

Each configured room supports the same fourteen action IDs:

| Function | Actions |
|---|---|
| Volume | Up, Down, Mute Toggle |
| Navigation | Up, Down, Left, Right, Select |
| Shortcuts | Back, Home |
| Playback | Play/Pause, Skip Back, Skip Forward |
| Power | Power Toggle |

Each action can target a configured television, AV receiver, or streaming device.

The physical room selector chooses among independently configured room entries. Unconfigured actions safely do nothing.

### Custom Actions

The Clonker 10000 can execute named sequences of configured commands.

For example, a *Movie* action might:

1. Send Home to the streaming device.
2. Wait a few seconds.
3. Select a receiver listening mode.

Custom Actions are operational through the first-generation browser Test Remote and the second rotary encoder, which selects and executes room-specific actions with OLED feedback. The command queue allows an unrelated eligible command to execute while a custom action is waiting.

We intend to preserve these useful behaviors, without assuming the Linux implementation must use the same underlying machinery.

### Device Compatibility and Development Roadmap

| Capability | Clonker 10000 | Clonker 20000 |
|---|---|---|
| Multi-room operation | Operational | Planned |
| Fourteen fundamental actions | Operational | Planned |
| Configurable Custom Actions | Operational | Planned |
| Roku ECP | Operational | Planned |
| Native Roku key holds | Operational | Planned |
| Denon persistent TCP | Operational | Planned |
| Adaptive volume behavior | Operational | Planned |
| LG webOS SSAP | Implemented | Planned |
| LG pointer control over WS | Operational | Planned |
| LG pointer control over WSS | Implemented; intermittent failure | Priority investigation |
| Integrated LG pairing | Operational | Planned |
| Generic HTTP | Operational | Planned |
| Wake-on-LAN | Operational | Planned |
| Browser configuration editor | Operational | Planned |
| Browser Test Remote | Operational | Planned |
| Physical controls | Operational | Planned integration |
| OLED feedback | Operational | Planned |
| Rechargeable battery operation | Operational | Requires validation |
| Flight Recorder diagnostics | Implemented | Design to be reevaluated |
| Apple TV | Future possibility | Future possibility |
| Amazon Fire TV | Future possibility | Future possibility |

The original LG webOS implementation has been tested on LG G1 and C6H televisions, using authenticated SSAP and pointer commands over WS/WSS. The intermittent WSS issue remains unresolved. Compatibility varies with equipment and firmware.

The goal is simple:

**The physical controls shouldn't care whether they're talking to a Denon, Roku, or something we haven't added yet.**

---

## A Peek at the Hardware

The first-generation Clonker's knobs, switches, buttons and assorted electronic organs assembled into something resembling a remote control.

Or possibly the control panel of a very small submarine.

<p align="center">
  <img src="images/clonker_prototype2.png" width="600" alt="The working Clonker 10000 hardware prototype">
</p>

*Actual Clonker 10000 prototype. Industrial design department still missing. Marketing department still disbanded.*

### The Clonker's Fighting Weight 🥊

| Clonker 10000 configuration | Measured weight |
|---|---:|
| Without batteries | 1.4 lbs |
| Fully loaded | **1.8 lbs** |

Between the hefty metal switches, aluminum faceplate, and
rechargeable power plant, this remote has absolutely no
intention of being lightweight.

**The Monster is chunky.**

The second-generation fighting weight remains to be measured.

### The Original Nervous System

<a href="images/clonker_nervous_system.jpeg">
  <img src="images/clonker_nervous_system.jpeg" alt="Inside the Clonker 10000 — wiring and electronics" width="170" align="right">
</a>

The original controller uses a Pico Cowbell Terminal board for screw-terminal GPIO connections and a WAGO ground bus for the controls.

The physical build includes an aluminum faceplate, substantial controls, and a growing collection of wiring that would probably concern a minimalist industrial designer.

We hope to retain much of the existing physical hardware. Electrical interfaces, GPIO mapping, the power system, mounting and fit must all be reevaluated for the Zero 2 W.

### Physical Controls

These controls are operational in the first generation and provide our starting point for second-generation hardware integration.

| Control | Clonker 10000 |
|---|---|
| Three-position room selector | Operational |
| Momentary Power Toggle | Operational |
| Bourns volume encoder | Operational |
| Volume push-to-mute | Operational |
| Navigation Up/Down/Left/Right | Operational |
| Select / OK | Operational |
| Back and Home | Operational |
| Play/Pause | Operational |
| Skip Back / Skip Forward | Operational |
| Second Bourns custom-action encoder | Operational |
| OLED status display | Operational |
| SERVICE/DEVICE switch | Operational |
| CONFIG/RUN switch | Operational |

The precise Linux implementation of each interface, particularly service and configuration modes, remains to be designed.

### The Big Honkin' CONFIG Switch

You may notice that the CONFIG/RUN switch is somewhat... exaggerated.

This is not an accident.

In RUN mode, the original Clonker is a dedicated physical remote. Buttons, knobs, and the Dumb Queue™ go about their business without inviting a web browser into the proceedings.

Throw the big switch into CONFIG mode, however, and the Pico opens the network gates, inviting Chrome into the house.

**What could possibly go wrong?**

Now we're dealing with browser connections, TCP buffers, timeouts, memory allocation, and whatever mysterious behavior Chrome has decided to exhibit today.

**The switch is not just a control. It's a physical declaration of distrust.**

In the original design, CONFIG mode is deliberately separate from everyday operation. The web server is only needed occasionally, and it has its own diagnostics because experience has taught us that browsers are not always cooperative houseguests.

The engineering objective is serious: **a misbehaving browser must never be allowed to take down the physical remote.**

The industrial design objective is equally serious: make the switch big enough that nobody accidentally invites the gremlins inside.

*RUN MODE: Business as usual.*

*CONFIG MODE: HERE BE GREMLINS.*

**Less sleek. More CLONK. Trust no browser.**

That principle survives the brain transplant. We will reevaluate the implementation using Linux facilities rather than automatically reproducing the Pico's mode-management mechanisms.

### One Knob. Two Protocols.

The original volume encoder controls real equipment in two rooms using different network protocols.

Slow, deliberate movements favor precision. Rapid rotation enters the **Attack Zone™**, with each device adapter independently adjusting its behavior to suit its native control protocol.

Roku adapts its native volume hold duration. Denon adapts individual command transmission pacing.

The physical knob doesn't need to know the difference.

**Fast to Adapt. Fast to Forget.**

Navigation and playback controls support equipment-appropriate gestures, including native Roku key holds. The second encoder selects and executes room-specific Custom Actions with OLED feedback.

These are behaviors we intend to validate and selectively transfer, not claims of a working Linux implementation.

---

## A Peek at the Software

The original Clonker has a browser-based configuration interface running directly on the Pico.

<p align="left">
  <img src="images/clonker_config_sample.png" height="300" alt="First-generation Clonker configuration interface">
</p>

*Clonker 10000 configuration interface — not a screenshot of the future Linux implementation.*

There's also a browser Test Remote that exercises the same fundamental actions used by the physical controls. It can run Custom Actions, test equipment commands, and help verify configuration before using the physical remote.

The browser interface is primarily a configuration and development tool. Both interfaces provide useful design references for the second generation.

**The objective is to use the physical remote without needing the browser at all.**

---

## Software Architecture

<p align="center">
  <img src="images/clonker_brain.jpeg" alt="The original Clonker 10000 brain" width="600">
  <br>
  <sub><b>The Original Clonker Brain</b> — A Raspberry Pi Pico 2 W, a little CircuitPython, and an unreasonable amount of ambition.</sub>
</p>

The software architecture of the first-generation Clonker is intentionally straightforward. Its core principles are the starting point for the Clonker 20000, not a mandate to reproduce its implementation.

```text
 Physical Controls       Simulated Controls / Test Remote
         |                              |
         +--------------+---------------+
                        |
                 Action Dispatcher <--- Room / Device Configuration
                        |
                    Dumb Queue
                        |
                  Device Adapters
                        |
             Shared Network Facilities
                        |
               Linux Networking Stack
                        |
                 Network Equipment
```

*Intended conceptual architecture — not yet implemented on Linux.*

Physical and simulated controls should express generic intent. Room configuration determines which equipment receives the commands. Command scheduling coordinates work, while device adapters own the details of equipment-specific behavior and connection management.

Denon uses discrete volume commands; Roku uses equipment-native held keys. LG uses authenticated SSAP and pointer commands. The same physical volume knob can operate very different interfaces without knowing anything about either protocol.

**One knob. Two protocols. The same satisfying CLONK.**

The Dumb Queue™ should remain blissfully unaware of the underlying protocol.

We distinguish between commanded behavior and actual verified equipment state.

And yes, the queue really is called the **Dumb Queue™**.

Because sometimes the smartest design decision is knowing when not to be clever.

We plan to use mature libraries and operating system facilities where appropriate. We will choose the application execution model, transport implementation, configuration and management mechanisms as experiments establish the requirements. Diagnostics and recovery remain important, but CircuitPython-specific workarounds will be reevaluated.

**Configure the device. Configure the intent. Let the adapter speak the protocol.**

**Standardize the plumbing. Personalize the behavior.**

---

## The Clonker Meets Physics 🔋

Building a ridiculously overengineered remote control has led us into some surprisingly serious engineering territory.

What started as a few switches, a Raspberry Pi Pico, and a Wi-Fi connection eventually became a lesson in battery chemistry, voltage conversion, charging efficiency, power management, and the delicate art of persuading electronics to go to sleep—and wake up again.

Apple has entire engineering teams working to squeeze every possible minute from an iPhone battery while keeping the device thin, cool, responsive, and reliable. The Clonker faces a much smaller version of the same fundamental problem, with one additional complication: we're combining components designed independently, each with its own assumptions about how the others behave.

In the first generation, we discovered that reducing the Pico's current consumption doesn't necessarily maximize usable battery runtime. The DFRobot power module has its own efficiency characteristics and possible minimum-load behavior. A sleeping microcontroller might actually be a less cooperative customer for its power supply than an awake one.

Our experiments with sound uncovered another inconvenient law of physics: making a satisfying noise requires moving enough air to convince an actual human eardrum that something happened. That generally takes speaker size, electrical power, and amplification—none of which come free in a battery-powered device. The Clonker, regrettably, does not run on a car battery.

Perhaps that’s why most remote controls limit their acoustic ambitions to an occasional “Help! I’m lost in the couch cushions!” chirp.

Of course, nobody is going to lose the Clonker in the couch cushions.

**Optimizing individual components doesn't necessarily optimize the whole system.**

And sometimes the best engineering decision is recognizing that a device which runs reliably for days, responds instantly, and charges conveniently might already be good enough.

Of course, that won't stop us from wanting to know *why* it works.

**Less sleek. More CLONK. More physics.**


### The Clonker Meets Linux

For the first generation, we spent considerable time persuading a tiny microcontroller to behave like a much larger computer.

For the second generation, we're going to spend some time persuading a much larger computer to behave like a tiny remote control.

A Linux computer brings an operating system, mature networking facilities, established software libraries, filesystem storage, and an abundance of computational resources.

It also brings boot times, shutdown considerations, background processes, and a potentially more enthusiastic appetite for electricity.

The Clonker still needs to respond when somebody turns a knob.

Nobody wants to wait for an operating system to contemplate the meaning of life before turning down the volume.

**A bigger brain is only an improvement if it makes a better remote.**

The laws of physics have not been repealed.

The marketing department remains disbanded.

---

## The Officially Unofficial Clonker Tagline Competition

The marketing department has been disbanded.

Unfortunately, nobody told them to stop submitting slogans.

The second-generation finalists:

- **Less sleek. More CLONK. Bigger brain.**
- **Same Monster. Bigger Brain.**
- **A New Brain. Not Necessarily a New Body.**
- **The Clonker Has Graduated.**
- **A thousand times the memory. Still no sponsored buttons.**
- **Four cores. Two magnificent knobs. One disbanded marketing department.**
- **Now with an entire operating system you can't see.**
- **More RAM. Same CLONK.**
- **From microcontroller to microcomputer. Still not micro-sized.**
- **The brain is replaceable. The philosophy is not.**

The selection committee is still arguing. The original finalists are preserved in the [Clonker 10000 README](https://github.com/djacobson/clonker-10000/blob/main/README.md).

**Selection committee:** One engineer and an AI with questionable judgment.

**Marketing department:** Still disbanded.

---

## Where the Monster Stands

The Clonker 10000 is a working experimental remote. The Clonker 20000 is a new project, and its Linux platform has yet to be validated.

The new repository and development workflow have been established, and the Raspberry Pi Zero 2 W and supporting hardware have been ordered.

No Linux application capabilities are being claimed yet.

### What's Next?

1. Establish and validate the Linux platform.
2. Validate individual networking mechanisms, especially LG WSS.
3. Develop and test individual device adapters.
4. Perform combined-device and transport stress tests.
5. Establish the application core.
6. Integrate simulated physical controls.
7. Integrate actual physical controls.
8. Validate production operation and battery performance.

Rather than wholesale migration, we will selectively transfer proven behavior, architectural principles and protocol knowledge from the Clonker 10000.

### Engineering for the Enjoyment of Engineering

The Clonker is developed through a combination of hands-on engineering, collaborative AI-assisted design, controlled experiments, and good old-fashioned tinkering.

The second generation introduces a more streamlined development workflow, with GitHub serving as the shared engineering record.

We intend to spend less time maintaining redundant documentation and more time investigating interesting engineering problems.

Automation is welcome. So is opening the enclosure, picking up a soldering iron, writing a little code, and discovering that something actually works.

**Automate the administrative burden, not the enjoyment of engineering.**

---

## Documentation

The second generation uses a streamlined documentation framework. The following technical documents are planned; links will be added as they are established.

| Document | Purpose |
|---|---|
| [AGENTS.md](AGENTS.md) | Permanent engineering instructions |
| `docs/ARCHITECTURE.md` | System design and boundaries |
| `docs/PLATFORM.md` | Operating system and development platform |
| `docs/HARDWARE.md` | Physical design, components, wiring and power |
| `docs/PROTOCOLS.md` | Device-specific protocol knowledge |
| `docs/DEVELOPMENT.md` | Development, testing and deployment |
| `docs/CURRENT_WORK.md` | Concise rolling engineering checkpoint |
| `docs/HISTORY.md` | Significant engineering milestones |

Routine change history belongs in Git. Technical knowledge should have one authoritative home. The original project's extensive documentation remains available in the [Clonker 10000 repository](https://github.com/djacobson/clonker-10000).

This is a personal, experimental maker project, not a finished commercial product. The technical documents distinguish implemented features, experimental findings and planned work.

---

## The Grand Objective

Build a remote that combines the best of the shamefully forgotten past with the carefully curated best of the present.

Keep the beautiful controls.

Keep the modern electronics.

Keep the software flexibility.

Throw away the button farms, the rubber chiclets, the programming rituals, the sealed plastic, and the sponsored nonsense.

And maybe install a couple of lunchbox latches.

---

## The Clonker Will Never Be Finished 🏎️

<p align="center">
  <img src="images/custom-vette.jpeg" height="300" alt="Custom Corvette in the garage">
</p>

Every great garage project eventually reaches that wonderful stage where everything works.

And yet, the owner still rolls his custom Corvette into the garage, opens the hood, and starts tinkering.

Not because anything is wrong with it.

**Just because he likes to.**

That's The Clonker.

The Clonker 10000 became a working remote control. It didn't need a new brain to justify its existence.

But sometimes the fellow in the garage looks at a perfectly good engine and starts wondering what else might fit under the hood.

And here we are.

There will always be another obscure Roku or Apple TV API command to investigate, another performance number to chase, or another ridiculous idea worth trying.

Some experiments will become improvements. Others will never leave the workbench.

**Clonker no longer needs to be broken to justify opening the hood.**

The Clonker is a working engineering project. It's also a hobby that may never be completely finished.

And that's exactly the point.

**THE CLONKER 20000™**

**Same Monster. Bigger Brain.**

**Less sleek. More CLONK.**

**CLONK! ⚡🔩**

*Designed by David Jacobson. Marketing department not consulted.*
<!-- README_END -->
