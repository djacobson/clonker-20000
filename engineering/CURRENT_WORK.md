# Chapter 21 — The Monster Learns to Shake Hands

[Assignment 122 — The Monster Learns to Be Reliable](assignments/122_RELIABLE.md) combines the reusable retirement veto,
AnyIO packaging and Roku connect allowance. Cloud qualification passed.
Owner approved implementation and architecture. Pi passed 216 cancellation
trials and 50 tests. The bare TCP control hit an accept race. Its probe fix
passed in Cloud and awaits a focused Pi recheck. Final review, authorized
installation and physical acceptance remain open. [120](assignments/120_LET_TCP_BE_TCP.md) stays
open. [121](investigations/121_HTTP_CANCELLATION.md) merged in #130.
[119](investigations/119_HTTP_RESILIENCE.md) preserves unresolved Capture 18.
Last reported production remains 574444d, household 287adc27.

## Chapter 20 complete — The Monster Learns to Tell Time

David accepted [118 — Time Snapshot](assignments/118_TIME_SNAPSHOT.md#appliance-acceptance)
after lightweight deployment of PR #126 at `574444d`. All eight physical
exercises passed. Assignment 118 and Chapter 20 are closed.

## Chapter 19 — The Monster Learns to Push Buttons

[117 — Ordinary Button Acquisition Investigation](investigations/117_BUTTONS.md)
is ready for owner closeout review. The Pi trace shows 40 paired gestures,
no global failure and one verified Custom recovery. No isolated button
exceeded pass two. Sunroom misses remain unexplained. Keep production
unchanged and observe ordinary use. No deployment or further exercise.

## Chapter 18 complete

David accepted [116 — Bounded Rotary Recovery](investigations/116_COOL.md).
Last reported deployment e55d66e. David has since observed both selective
recovery and safe global fallback in household use. Keep both PEC11Rs
and existing containment. No further rotary investigation requested.

## Chapter 17 complete

David confirmed #118 (`41a7fc6`) deployed and all seven Shift exercises
passed. [115 investigation](investigations/115_TWITCH.md) merged in
#119. Experimental Pi replay passed. Active Shift remains excluded from
bounded rescue and the intermittent symptom remains unresolved.

## Chapter 16 complete — The Monster Comes Home

### 113 — The Monster Tidies Up

David deployed **`92b50cbe05db9affa3a54d07e830f36e27c5a694`** from
[PR #117](https://github.com/djacobson/clonker-20000/pull/117) and confirmed
all five acceptance checks. After one-time setup, one execution of the
[Termius snippet](../docs/APPLIANCE.md#routine-use) reported SUCCESS.
CONFIG appeared alone and stayed global across assigned room changes.
Returning to RUN restored the room heading above RUN. The release includes
the 112 editor link. No further appliance deployment is needed for closeout.
The subsequent main preview and confirmation refinement was tested
locally. [Upgrade the login-user helper once](../docs/APPLIANCE.md#one-time-termius-setup)
to use it. The accepted Pi run used the original explicit SHA prompt.

### 112 — The Monster’s Cookbook

Merged #116 at 1f28ee9. [Recipe publication succeeded](https://github.com/djacobson/clonker-20000/actions/runs/53183253655).
[DE-006](DEFERRED_ENHANCEMENTS.md#de-006--clonker-20000-recipe-website)
is complete. David confirmed owner acceptance of Assignment 112.

### 111 — Maintenance and handshake

PR #115 merged at e473e8c. [111 maintenance and handshake](investigations/111_TRICKS.md)
was deployed at b9d4b09. Maintenance passed. With the revised two-action
rule, David confirmed handshake halt with Termius connected and automatic
cold start after charger removal. Boot health checks passed. The shutdown
transcript was lost. David confirmed normal operation through insertion,
OLED and remote operation after restart, and accepted the
[interim charging procedure](../docs/APPLIANCE.md#interim-charging-and-automatic-restart).
Require independent ACT halt confirmation before charger removal.

[110 production session](investigations/110_COMES_HOME.md) follows
[109 USB lifecycle qualification](investigations/109_MOVES_IN.md).
Previous release ba36572 matches merged #113. Household primary 287adc27
installed after encrypted backup. Service enabled and running at the
last sample. David completed Den and Sunroom use and reported two
recoveries. Capture review found two brief GPIO pauses and two fresh Home requests.
No queue replay observed. Preserve the
independent development checkout and existing application policies.

Follow [everyday operation](../docs/APPLIANCE.md#everyday-handheld-operation)
and [inspection before restart](../docs/APPLIANCE.md#process-recovery-and-inspection).
Transient margins, repeated startup reliability and endurance remain open. Monitor boot ARP only.
Keep the transient Custom Action room heading separate.

## Chapter 15 complete — The Monster Graduates

David approved [105 closeout and live evidence](investigations/105_GRADUATES.md)
following [104](investigations/104_STRIDE.md) (#108). Qualified production
application **`6247e44fa06775024002cb5558f167fcb650726e`**, configuration
`287adc27`, activation sequence 1. Physical Pi Zero 2 W operation passed
with full diagnostics and live equipment on direct USB power, battery
board disconnected. Keep the [provisional 300 kHz bus and rollback](../docs/PLATFORM.md#oled-bus-and-rollback).
Simulation remains the default launch mode.

Keep the [physical integration decisions](decisions/APPLICATION_ARCHITECTURE.md#physical-integration-decisions)
and qualified defaults. Occasional Custom Action selection inaccuracies
remain accepted. See [prior Pi rounds](investigations/102_REFLEXES.md)
and [GPIO disposition](investigations/103_FAST_LANE.md#gpio-disposition).
The live pass is bounded. Long-term reliability and battery endurance remain open.

## Chapter 13 — Giving the Monster a Black Box

[Chapter 13 closeout](investigations/079_WEIGHING.md#owner-operational-acceptance-at-bd0f3dd)
covered simulated operation, incident retention and Safari downloads.
Keep [full diagnostics](../docs/ARCHITECTURE.md#diagnostic-capture-and-retention)
despite [measured overhead](investigations/079_WEIGHING.md#rotary-decision).

## Prior qualification

Chapter 12 closed with [PR #77](https://github.com/djacobson/clonker-20000/pull/77)
at `96164752fe7c7e36d5cdfecf8ecfc9e1c21f6816`.

## 072 — The Last Dance

[071 owner Pi closeout](investigations/071_APPLICATION.md#owner-pi-closeout)
passed 29/29, merged #76. David approved [D30–D35](decisions/APPLICATION_ARCHITECTURE.md#lg-pointer-ownership).
[Owner qualification](investigations/072_DANCE.md#owner-qualification)
closed Chapter 12 on December 29, 2026. David verified all ten household
Picture Cycles visually. Accept Linux LG for this application workload.
Earlier scheduling excursions remain unexplained and nonblocking.
The USB-powered physical follow-up is recorded in 105.

## LG references

Retain [controlled transport evidence](investigations/055_TRANSPORT_CLOSEOUT.md),
[historical signatures](investigations/052_LG_WEBOS.md),
[owner pairing results](investigations/060_LG.md#owner-supervised-pi-closeout),
[SSG verification](decisions/APPLICATION_ARCHITECTURE.md#lg-tls-service-identity)
and [pairing ownership](decisions/APPLICATION_ARCHITECTURE.md#5101--lg-pairing-ownership).
Keep keys private. Further equipment access requires separate authorization.
Optional Pi Chromium and iPad Safari visual checks remain deferred.

## Production application

[045 assembly](investigations/045_APPLICATION_ASSEMBLY.md) led to
[046 lifecycle](investigations/046_APPLICATION_LIFECYCLE.md),
[047 persistence and identity](investigations/047_CONFIGURATION_PERSISTENCE.md),
[048 administrative HTTP](investigations/048_ADMINISTRATIVE_HTTP.md) and
[049 Test Remote](investigations/049_TEST_REMOTE.md) merged through
[PR #55](https://github.com/djacobson/clonker-20000/pull/55).
Use the [persistent console](../docs/DEVELOPMENT.md#persistent-application-console)
and [trusted LAN precautions](../docs/PLATFORM.md#administrative-access).
Review [deferred enhancements](DEFERRED_ENHANCEMENTS.md), including DE-005
for imported action IDs.
