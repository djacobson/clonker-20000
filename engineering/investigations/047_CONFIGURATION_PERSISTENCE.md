# 047 — Durable configuration persistence and runtime activation

For owner and engineering review. GitHub `refs/heads/main` independently
matched local HEAD `3a3fe622ee9020eaa1e34479dc410b5f1f73c1d5`, merge of
approved [046](046_APPLICATION_LIFECYCLE.md) in PR #52. Production changes
are confined to [main](../../clonker/main.py) and
[storage](../../clonker/system/storage.py). Execution modules, v5 codec,
dependencies and CLI options are unchanged.

## Application contract

Call `await requests.save(visit, revision, raw)` on the application loop.
Supply the exact started CONFIG site, the current eight-hex v5 revision
and immutable UTF-8 JSON bytes containing only version and rooms. Treat a
missing revision as None. A trusted factory supplies a distinct visit in
tests. Production has no listener. The single save slot is claimed before
yielding and the requester waits through shield. Losing a reply requires
reloading before another decision.

| SaveResult.status | saved | Meaning and action |
|---|---|---|
| invalid | false | Invalid schema, encoding or size. Correct input |
| revision | false | Missing, invalid or stale token. Refresh |
| conflict | false | Wrong visit or disk drift. Drift blocks edits until restart |
| busy | false | A save already owns the slot |
| unchanged | false | Validated equality. Return current revision |
| failed | false | Read, preparation, stopping or definite installation failure. See phase |
| uncertain | unknown (None) | Inspect storage and equipment before restart |
| inactive | true | Durable revision identified, activation skipped or failed. Inspect before restart |
| saved | true | Durable and active. Return new revision |

Phase is optional and safe for diagnostics. The revision is present for
unchanged, inactive and saved. FNV is a compatibility token with collision
risk. Canonical byte equality decides change. Existing codec checks raw and
canonical sizes independently at 262,144 bytes. A schema-valid disk file
that exceeds the canonical limit blocks editing even if startup recovered
a backup. Read failures, exhaustion and drift never authorize a repair.

## Sequence and failure boundaries

1. Normalize and prepare a Candidate. Strictly read primary, .bak, .bak.old
   in order until validated. Missing and malformed allow fallback. Ambiguous
   I/O or length changes stop the check. Compare against active bytes before
   accepting equality. The application is the sole supported writer. Keep
   the directory private and perform external edits offline. Comparison
   cannot serialize another process.
2. Build an idle Graph on the loop. Dispose completed owners on construction
   failure. Retain selected room by identity lookup in the old room map,
   selecting that ID if present in the new map. Otherwise keep the first
   room. Close both admission gates only after preparation. Accepted
   operations, maintenance and captured releases continue during file work.
3. In asyncio.to_thread recheck disk immediately before installing previous
   active bytes as .bak, then proposed bytes as primary. Always reinstall
   the backup because earlier durability is unknown. Never rotate corrupt
   primary bytes or consume .bak.old. Only immutable content, paths and
   outcome data cross the save worker boundary.
4. For each destination use an exclusive same-directory 0600 temporary,
   complete write, flush, file fsync, close, bounded exact readback and v5
   validation, os.replace and parent directory fsync. WriteFailure identifies
   destination, phase and replacement evidence. Treat EIO or absent errno
   on rename as unknown. A sync failure after either rename is fatal.
   Remove only this operation's leftover temporary. Recovery ignores orphans.
5. Definite failure disposes the idle graph and retains the original owners.
   Only reopen when still running and cleanup succeeded. After primary
   durability transfer retirement ownership before awaiting dispatcher
   close then router close. Never repeat that retirement. Publish the whole
   replacement in one turn after clean drain if still running. New prediction
   history and recipe index start empty and zero. No work or gesture moves.
   A failed or overdue retirement, failed activation or stop after persistence
   leaves the durable revision inactive. Require inspection, no automatic
   rollback, replay or retry.

RUN immediately invalidates the visit. Close it and settle the owned save
before achieving RUN or binding a new visit. A successful save may reopen
ordinary controls independently. Stop latches both gates. Abort before
worker submission when possible. Once submitted, observe the writer even
after requester cancellation. A writer timeout fences the process, reports
uncertainty and retains the task for late outcome logging during shutdown.
Device retirement can proceed independently of a timed-out disk worker.
No late result permits publication. Fatal cases return nonzero.

No change to [045](045_APPLICATION_ASSEMBLY.md) deadlines. The initial
save disk check, graph construction and writer share ten seconds. Allow
five seconds each for site start and cleanup, ten for combined dispatcher
and router retirement per graph and thirty overall from stop. These are
observation budgets. A blocked syscall or Python executor teardown can
outlast them. Verify on Pi and plan external stop margins.

## Verification

Cloud Debian 13.7 x86_64, Linux 6.18.64, CPython 3.12.14, httpcore 1.0.9,
h11 0.16.0, anyio 4.14.2 as provided. Bash from repository root.

```sh
PYTHONPATH=.:engineering/probes timeout -k 5 420 python -B -W error::ResourceWarning -m unittest -v qualify_{010,011,014,015,022,023,025,028,030,031,033,034,035,036,037,038,039,040,041,042}
python -B -W error::ResourceWarning -m unittest -v engineering.probes.qualify_046
python -B -W error::ResourceWarning -m unittest -v engineering.probes.qualify_047
```

The restricted sandbox denied sockets (238 errors). With loopback enabled
the regression passed 297/297 in 177.157 s. A debug slow callback of
367 ms appeared during remap and fallback. A repeat passed 297/297 in
176.361 s without that warning. No timing qualification inferred.
The lifecycle suite passed 32/32 in 2.364 s. The
[focused suite](../probes/qualify_047.py) passed 27/27 in 4.679 s.
Captured diagnostic checks and log search found no synthetic credential
canary. Paths were disposable and peers local. Signal tests registered
production handlers with a synthetic site. Storage tests injected errors,
including EROFS and ENOSPC, without changing host mounts or filling a disk.

For both backup and primary, write, flush, file sync, close, verification,
rename and directory sync faults passed individually. Fifteen child
SIGKILL cases interrupted each install at those boundaries and after
durability. Fresh validated reads recovered complete old or new content
with damaged original primary and valid backup. This exercises process
death and recovery on Cloud. Physical power loss and SD flush reliability
remain unqualified.

## Continuity and 048

No architectural departure requested. Retain prior [Cloud lifecycle
evidence and limitations](046_APPLICATION_LIFECYCLE.md) and the historical
[Pi qualification](040_INTEGRATED.md#owner-qualification) of 297/297 at
fa6de6e and 25 live stages across revisions with synthetic controls.
No deployment, installation, equipment commands or physical interruption.

For 048 verify Pi runtime and dependencies, approve LAN binding and
trusted subnet for CONFIG on 9090, enforce the bounded flat editor
envelope and extract only revision. Check original visit identity after
body awaits, gate actions and reads during replacement, return detached
documents, and map outcomes outside storage. Preserve explicit uncertainty
and reload on lost replies. Verify listener drain and slow clients before
household use. Future GPIO must consume held edges through neutral.

<details>
<summary>Individual results for all 356 passing cases</summary>

Grouped by probe number and class. Each listed method passed. The common
`test_` prefix is omitted.

```text
PASS 010 Transport  churn late_full_send modes order_transfer pending pressure
         refusal_reset_and_cleanup reuse_replace_lost_reply
PASS 011 Comparison  admission_and_continuity idle persistent pressure_cancel_and_recover
         primary_send_failure receive_transition_failure restore_failure stale_readiness
PASS 014 Peer  burst cancel_and_expire default_unpaced disconnect mapping_and_reuse native
         replace replace_partial uncertain
PASS 014 Timing  curve routes
PASS 015 Qualification  ambiguous_baseline blocking_worker_requires_approval custom
         decline_restore disconnect formats guard_display interrupt missing
         no_compensation no_terminal options read_only_reuse steps switch volume_display
PASS 022 Qualification  admission contract denon owner_shutdown silent_connect unwind
PASS 023 Event  ambiguous_baseline cancel_wait decline_restore disconnect guard_display
         idle_report missing native_rejected no_compensation no_terminal pacing prompt
         read_only_reuse switch unexpected_during_prompt
PASS 023 Poll  ambiguous_baseline cancel_wait decline_restore disconnect guard_display
         idle_report missing native_rejected no_compensation no_terminal pacing prompt
         read_only_reuse switch unexpected_during_prompt
PASS 025 Qualification  cancellation connect_timeout cycles expiry failed_close framing
         integrity_recovery junk limits reject release_writer_stall retirement surplus
         timeouts upload
PASS 028 Roku  bounds check extended idle patterns peer refusal stop
PASS 030 Qualification  bounded_unsent brake_after_slow_ack cancel_down cancel_release
         confirmation extensions fence missing_down_ack missing_release_ack navigation
         pairs reverse status taps
PASS 031 Pacing  close default_immediate gesture uncertain_prefix
PASS 033 Schema  exact_keys http invalid_fields_and_values json_byte_boundary
         limits_and_independent_toggle_methods normalization published_recipes
PASS 033 Snapshot  missing_endpoint_and_blank_command
         nested_payload_and_snapshot_ownership selection_and_shared_targets
         wake_without_endpoint
PASS 033 Startup  candidate_validation_and_precedence
PASS 034 QueueTests  bypass clear_during_execution continuation_at_capacity
         delayed_continuation diagnostics empty full_fifo_and_recovery invalid_capacity
         invalid_transitions no_retained_items
PASS 035 Dispatch  active_barrier_and_selective_cancellation
         admission_saturation_and_fidget blank_direction_sticks
         busy_barrier_and_external_wake cancel_after_acceptance cancel_before_task_entry
         cleanup_failure_fences_only_unresolved_owner cleanup_preserves_primary
         deadline_from_acceptance_and_wait_bypass delayed_bypass_and_cancel_waiting_recipe
         eligibility_failure_does_not_strand_other_work
         explicit_recipe_command_is_not_a_toggle
         failure_and_uncertainty_abandon_only_recipe global_cancel_cleanup_and_recovery
         idle_cycles_and_shutdown invalid_and_incomplete_recipe
         nonvolume_recipe_does_not_reset_history
         rapid_toggles_without_adapter_serialization recipe_unmute_and_other_target
         room_history_native_toggle_and_reset same_room_unrelated_target
         scroll_and_original_targets_during_stall
         shared_toggle_targets_and_native_volume_down unmute_orders_across_groups
         unsuccessful_volume_preserves_history wake_without_endpoint_and_blank_off
         zero_wait_tail_same_group_at_capacity
PASS 036 Registry  catalog_and_unchanged_wire
PASS 036 Routing  cancel_after_complete_reply_during_injected_close_delay
         cancel_connect_and_partial_write cancel_during_pacing
         cancel_idle_handoff_then_shutdown cleanup_error_preserves_accepted_volume
         completed_write_survives_service_error_and_cancellation
         cross_protocol_order_and_independent_progress endpoint_free_udp_power_and_recipe
         fundamental_recipe_reuse_and_volume http_aliases_literal_paths_and_reuse
         http_idle_expiry_and_fresh_demand http_peer_close_and_incomplete_response
         http_status_lost_reply_and_recovery idle_reports_and_explicit_reconnect
         injected_slow_retirement_fences_then_wakes
         invalid_target_does_not_inherit_prior_send noop_and_deferred_adapters
         room_change_during_recipe selector_failure_fences_only_original_receiver
         simulated_tcp_failures_never_replay_or_reset
         two_receivers_and_shared_receiver_alias
PASS 037 Synthetic  blocked_peer_and_independent_room detents_and_accepted_mute_history
         failure_drop_and_unsupported fidget_empty_and_incomplete full_and_global_cancel
         injected_connection_and_retirement_gates invalid_input
         navigation_transport_and_shutdown nonfirst_selection power_wake
         selection_and_delayed_original_target
PASS 038 Integration  abandonment_and_shutdown accepted_literals_preserve_mute_history
         adaptive_and_discrete alias_priority_and_room_switch
         button_guards_and_independent_maintenance cancel_before_send
         cancel_idle_button_and_preserve_retry cancel_retired_holds_before_alias_traffic
         cancel_waiting_reversal_spares_release caps_expiry_and_restart
         complete_before_cancellation discrete_remap_reconciles_mute
         failed_retirement_preserves_debt failure_and_selective_cancel_leave_button_alone
         fenced_after_acceptance independent_progress literal_and_recipe_history
         lost_down_and_peer_retirement missing_observation_uses_service_clock
         pending_and_active_cancel recipe_fairness remap_reversal_extension_and_history
         reversal_after_retry shutdown slow_ack_saturation_detent_order taps_and_reuse
         two_rooms_one_hold_separate_history udp
PASS 038 Transfer  estimator recognition
PASS 039 Gestures  activate_recipe_and_mute cancel_in_down cancel_retired cancel_slow_tap
         cancel_timer_latches_and_recovers competing_same_key_and_volume
         distinct_competitor_cannot_stop_first failed_and_uncertain_taps
         fence_preserves_acceptance fidget full_release_and_repress global_cancel_deferred
         lost_down obsolete_callbacks_and_replacement pending_down_withdrawn rejected_down
         rejected_press release_before_capacity release_deferred release_in_exchange
         release_pending_tap_independent_denon release_same_turn remap_and_fallback
         resume_on_capacity retry_abandonment retry_preserves_deadline_and_gate
         selective_cancel shutdown six_short_duplicate_edges slow_tap tap_cleanup_failure
         threshold_and_original_selection
PASS 040 Integrated  abandoned_release accepted_cleanup_failure cancel_shutdown_overlap
         denon fidget_edges final_drain_cleanup_failure gestures idle local_failure
         mixed_and_fidget patterns rooms sustain taps uncertain_release
PASS 041 Cancellation  accepted_timer partial_body writer_done_before_waiter_resumes
PASS 042 Boundaries  before_send body_complete_but_stream_exit_pending
         cancelled_recipe_stays_stopped complete_rejection deadline_at_stream_exit
         delayed_retirement late_waiter_without_cancellation missed_window
         missed_window_with_debt missing_final_chunk no_reply
         original_owner_after_selection partial_head waiter_after_deadline
PASS 042 FailedClose  failed_retirement
PASS 046 Lifecycle  blocked_writer cancel_active cancel_closing cancel_overdue_cleanup
         cancel_starting canonical_overflow cycles exhaustion failed_dispatch_drain
         failed_start_fresh_config failed_start_last_run failed_start_no_retry
         failed_start_request_during_cleanup failed_start_reversal mode_owner_failure
         overdue_cleanup partial prediction_and_reuse recipe recovery
         release_during_dispatch_join release_during_drain release_during_router_close
         retirement_fence reverse_and_reenter reverse_twice_during_start
         shutdown_during_start signals start_failure_then_cleanup_failure
         stop_before_publication stop_wait_and_hold timeout
PASS 047 Saves  activation busy_disconnect_and_mode disconnect_before_gate disk
         failed_activation failed_retirement failed_write_preserves_session
         hold_and_recipe mode_owner_cancelled_during_save partial_preparation
         primary_sync_and_retirement_barriers primary_sync_failure_with_credentials
         recheck recovered_unchanged_and_changed rejections_and_equality
         release_during_write run_after_save sigint sigterm stop_at_publication
         stop_preparation stop_writer timeout uncertain_rename
PASS 047 Storage  faults interruption order_and_permissions
```

</details>

## PR #53 engineering review revision

Reviewed head `714e38f`. The preceding evidence and individual results cover
that version. Only [main](../../clonker/main.py) changed in production.

### Admission and settlement

- **Room at gate.** Successful construction runs synchronously through
  room selection and gate closure. The await in the construction failure
  path disposes partial resources. No capture change was needed.
  `test_room_at_gate` changes rooms during the disk check and schedules
  an observer at replacement selection. Admission was closed at its first
  opportunity to run. The original activation case retains fallback coverage.
- **Initial read.** Built-in TimeoutError inherits OSError. The existing
  handler returns failed/read without persistence uncertainty.
  `test_initial_read_timeout` expires the actual timeout while holding
  the worker, verifies admission and graph identity, then releases the
  worker and observes completion without any write.
- **Ownership.** A settlement timeout used to let outer cleanup proceed
  based only on the retirement flag. It now checks the save task's completion
  before taking the graph. Pending ownership at the outer deadline causes
  a nonzero exit with unresolved cleanup and requires inspection. There is
  no extra shutdown budget. `test_unsettled_save_deadline` exhausts the
  deadline before retirement and verifies neither close is attempted by
  the outer path. The fixture disposes the graph after the late read settles.
  `test_unsettled_retirement_deadline` pauses dispatcher close across the
  deadline and verifies single ordered closure and no late publication.
  The strengthened writer timeout case verifies graph retirement proceeds
  after save settlement while the isolated filesystem worker remains
  blocked. Observation retains the same writer reference across the await.

### Diagnostic identity

Requests owns a fresh UUID4 per run. Startup reads the kernel boot UUID
once off-loop before configuration recovery. It reports unavailable on
invalid or inaccessible input and logs only the error class. Initial and
replacement publication now use the same synchronous method. It increments
the run-local sequence with the graph assignment. No publication means
no increment. Exit logs the last published identity before clearing the
graph, even when another revision is durably inactive.

The immutable [identity snapshot](../../docs/ARCHITECTURE.md#diagnostic-identity)
provides correlation metadata for future Flight Recorder use alongside
permanent numeric message IDs. Full identifiers appear at startup, each
publication and shutdown. No new v5 fields, identity files or periodic writes.

`test_identity_publications` verifies one boot read, stable IDs through
mode changes, unchanged and failed submissions, and A to B to A with
sequences 1, 2, 3 and the original FNV revision restored.
`test_process_identity` verifies two production subprocesses have the
same kernel ID, distinct run UUIDs and independent counts.
`test_boot_unavailable` exercises invalid and unreadable boot IDs.
`test_startup_failure_identity` checks startup and exit around exhausted
recovery with no active revision and count zero. Existing cases now
check inactive, uncertain and shutdown outcomes against the sequence
and distinguish the persisted revision from the last published revision.

### Review verification

Same Cloud platform, installed versions and commands as above with loopback
enabled. All previously listed cases and the eight new cases above passed.

| Suite | Passed | Seconds |
|---|---:|---:|
| Regression | 297/297 | 176.662 |
| Lifecycle | 32/32 | 2.423 |
| Persistence and identity | 35/35 | 5.012 |

No credential canaries or ResourceWarning appeared in captured output.
The earlier isolated 367 ms observation did not recur in this run.
Cloud subprocesses share a Linux boot. No reboot, Pi timing, live equipment,
physical power interruption or media durability qualification was performed.
