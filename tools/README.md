# Tools

Each tool is a standalone Python script. Run `python3 tools/NAME.py selftest`
first; every tool has one.

| Tool | Question it answers |
| --- | --- |
| `repair_ledger.py` | seal/verify/flip a file; measure repair rate and limits |
| `adversary.py` | exhaustive worst-case search by bit weight |
| `checker_ledger.py` | exact negative vs weak positive of a real checker |
| `contract_ledger.py` | output-as-datum checker and its blind spot |
| `price_of_zero.py` | cost of the block; crossover with repetition |
| `selfhash_demo.py` | why the datum is a sidecar, not a self-hash |
| `audit_chain.py` | hash-chained log; first broken link |
| `cost_of_error.py` | cost of a false accept vs a false refuse |
| `one_datum.py` | one datum decoded by several bindings |
| `keep_or_discard.py` | correct-and-keep vs detect-and-discard |
| `file_flip_curve.py` | formula checked against a real file |
| `selection_trial.py` | selection is not repair (synthetic model) |
| `derived_datum.py` | the datum cannot be a function of the data |
| `two_channel.py` | the datum needs a separate failure domain |
| `redundant_datum.py` | copies of the datum and a majority vote |
| `partial_repair.py` | per-block report: keep the good blocks |
| `position_heatmap.py` | which bit positions are in the wrong patterns |
| `code_compare.py` | no code vs SECDED vs 3x repetition |
| `repair_count.py` | trust decay with file block count |
| `corpus_policy.py` | pack size for a corpus of small files |
| `branching_identity.py` | a split copies a record: cover vs partition, pre-split datum |
| `merge_identity.py` | a merge needs its own datum; conflict and re-merge cases |
| `lineage_identity.py` | split and merge tree: ancestor decides; lineage verify |
| `resolve_identity.py` | a tie is a decision: a resolve node and its anchor |
| `revoke_identity.py` | a later decision supersedes an earlier one; the lineage keeps both |
| `history_identity.py` | two histories can end in one record; the lineage datum names the path |
| `fork_identity.py` | the same tie decided twice: two leaves, a head pointer, a join node |
| `decision_cost.py` | the price of one decision: bytes, blocks, and a modeled survival chance |
| `authority_identity.py` | who decided: an actor field, an allow list, and what neither proves |
| `chain_identity.py` | order of decisions: a tree keeps parents, a prev-hash chain keeps order |
| `budget_identity.py` | how many bit flips a sealed tree takes: one per block, measured |
| `channel_identity.py` | the REAL-731 survival model against a simulated channel |
| `depth_identity.py` | a long line of decisions: record, cost, cut, and tail |
| `width_identity.py` | a wide tree: record, cost, cut, and fan-in |
| `checkpoint_identity.py` | checkpoints on a long line: cost, tail loss, local edit |
| `path_identity.py` | one node of a long line: Merkle path, anchor, parent links |
| `signature_identity.py` | who decided: a demo RSA signature, public keys in the anchor |
| `diamond_identity.py` | a shared ancestor: two paths, cut, criss-cross bases |
| `git_identity.py` | this repo's real git history: seal, cut, edit, merge, head path |
| `prune_identity.py` | prune a long line: kept suffix, boundary paths, saves 73% |
| `triple_identity.py` | merge with three parents: rule, majority, basis |
| `theorem_identity.py` | seven general claims checked by exhaustion, with case counts |
| `application_identity.py` | an approval ledger for three real docs: merge, tie, anchor, audit |
| `shape_identity.py` | width in the anchor: shape header, dropped link, cost |
| `signed_ledger_identity.py` | signed release: anchor and head proof under an RSA key |
| `general_identity.py` | merge rule for all sides, repair bound for all codewords |
| `rotation_identity.py` | key chain per actor: rotation note, release number, retired key |
| `revocation_identity.py` | recovery root key and revocation list stop a stolen old key |
| `quorum_identity.py` | recovery by k of n root keys: threshold, signers, stolen roots |
| `c_audit_identity.py` | C tables and code against SPEC.md; generator check |
| `root_rotation_identity.py` | root set change by k of the old roots; old roots stop signing |
| `generator_identity.py` | the table generator against the header; 1088 entries, drift |
| `compiled_identity.py` | build src/ecc.c and test the binary against SPEC.md |
| `outside_domain_identity.py` | the outside datum in its own failure domain; 6 tree links, 10 outside claims |
| `base_choice_identity.py` | base chosen in a criss-cross merge; two bases, two results |
| `tip_anchor_identity.py` | several branch tips under one anchor; the anchor names the set |
| `checkpoint_identity.py` | checkpoint at every step; 348.33% extra bytes on 8 nodes |
| `merkle_path_identity.py` | Merkle path for a parent, child, or range; dedup saves bytes |
| `archive_prefix_identity.py` | archive the pruned prefix under its own anchor; rebuilds full |
| `two_structure_identity.py` | tree for parents plus chain for order; same set; cost doubles |
| `policy_check_identity.py` | policy check for why beside the record; rule on basis |
| `n_branch_merge_identity.py` | merge generalized to N branches; conflict count grows |
| `redundant_vote_identity.py` | redundant copies repair and vote; majority wins |
| `merkle_prefix_identity.py` | Merkle prefix multi-proof for outside claims; dedup saves bytes |
| `reason_string_identity.py` | reason string beside the policy; checked for presence and length |
| `rotation_walk_identity.py` | rotation walk verifies a key rotation chain end to end in one pass |
| `cost_meter_identity.py` | cost meter records bytes read, written and calls per repair |
| `quiet_window_identity.py` | quiet window collapses repeated observations inside a time window |
| `interruption_counter_identity.py` | interruption counter counts human touches per case and tags causes |
| `cost_noise_rank_identity.py` | cost-noise ranker scores open items as cost divided by signals |
| `fix_lifetime_identity.py` | fix-lifetime tracker reports days held per problem class |
| `forge_quote_identity.py` | forge quote tabulates the dollar cost of forging an identity |
| `timestamp_bind_identity.py` | timestamp bind checks that signing time sits in signed bytes |
| `key_custody_identity.py` | key custody tracks holders, issue and revoke |
| `coercion_scope_identity.py` | coercion scope lists attacks a signature cannot see |
| `evidence_subrecord_identity.py` | evidence sub-record attaches proof to a claim |
| `provenance_envelope_identity.py` | provenance envelope records who asserted a claim and when |
| `lifecycle_audit_identity.py` | lifecycle audit links status changes with reason and hash |
| `rollback_raid_identity.py` | rollback raid shows in-place backdate breaks the chain |
| `takedown_map_identity.py` | takedown map maps who may suppress, revoke or erase |
| `wait_time_identity.py` | wait time sums human minutes across repair steps |
| `uid_coverage_identity.py` | UID coverage audits replay rows and tool calls for UIDs |
| `commit_proof_lint_identity.py` | commit-proof lint checks proof fields and digest |
| `rotation_lineage_identity.py` | rotation lineage audits session chains across rotation |
| `replay_drift_identity.py` | replay drift compares UID and tuple matching |
| `ledger_integrity_identity.py` | ledger integrity audits links and digests |
| `event_chain_identity.py` | event chain audits seqs, ids, links and digests |
| `did_lint_identity.py` | DID lint checks DID document fields |
| `key_lifecycle_identity.py` | key lifecycle checks key states and rotation |
| `canonical_serial_identity.py` | canonical serial gives a stable digest |
| `bundle_audit_identity.py` | bundle audit checks proofs against keys |
| `frontier_lineage_identity.py` | frontier lineage audits frontier ownership |
| `commit_proof_verify_identity.py` | commit-proof verify checks digest, count, version |
| `uid_binding_identity.py` | UID binding audits consistent bindings |
| `rollover_carry_identity.py` | rollover carry tracks carried commits |
| `uid_ingest_identity.py` | UID ingest audits ingest invariants |
| `append_only_identity.py` | append-only audits seqs and links |
| `signed_ledger_identity.py` | signed ledger audits signatures too |
| `key_rotation_sim_identity.py` | key rotation sim simulates time-bound keys |
| `roundtrip_canonical_identity.py` | round-trip canonical checks export/import |
| `ecc_fuzz_identity.py` | ECC fuzz builds adversarial vectors |
| `shadow_triage_identity.py` | shadow triage groups UID/content mismatches |
| `inventory_drift_identity.py` | inventory drift checks rule ids and totals |
| `replay_diff_identity.py` | replay diff compares planners |
| `store_lineage_identity.py` | store lineage audits the graph |
| `merkle_snapshot_identity.py` | Merkle snapshot commits leaves to a root |
| `replay_cursor_identity.py` | replay cursor audits positional cursors |
| `ledger_replay_identity.py` | ledger replay rebuilds state from entries |
| `key_timeline_identity.py` | key timeline audits lifecycle event order |
| `key_ref_identity.py` | key ref audits key references |
| `pubkey_fingerprint_identity.py` | pubkey fingerprint lints keys |
| `snapshot_manifest_identity.py` | snapshot manifest protects exports |
| `legacy_census_identity.py` | legacy census counts legacy records |
| `proof_timeline_identity.py` | proof timeline audits proofs over time |
| `schema_audit_identity.py` | schema audit checks record fields |
| `ref_integrity_identity.py` | ref integrity checks references |
| `hash_link_audit_identity.py` | hash link audit checks chains |
| `ec_point_identity.py` | EC point validates curve points |
| `order_audit_identity.py` | order audit checks event order |
| `lifecycle_anomaly_identity.py` | lifecycle anomaly checks sequences |
| `revocation_impact_identity.py` | revocation impact lists affected records |
| `ledger_consistency_identity.py` | ledger consistency checks records |
| `snapshot_audit_identity.py` | snapshot audit checks snapshots |
| `continuity_audit_identity.py` | continuity audit checks chains |
| `invariant_audit_identity.py` | invariant audit checks invariants |
| `tamper_audit_identity.py` | tamper audit checks tampering |
| `jsonl_chain_identity.py` | JSONL chain checks JSONL |
| `scalar_range_identity.py` | scalar range checks scalars |
| `state_machine_identity.py` | state machine checks transitions |
| `history_audit_identity.py` | history audit checks revocation finality |
| `merkle_proof_identity.py` | Merkle proof verifies inclusion |
| `append_audit_identity.py` | append audit validates appends |
| `fixture_runner_identity.py` | fixture runner runs fixtures |
| `replay_diff_harness_identity.py` | replay diff harness compares replays |
| `evidence_bundle_identity.py` | evidence bundle audits bundles |
| `malformed_fixture_identity.py` | malformed fixture generates fixtures |
| `rotation_timeline_identity.py` | rotation timeline checks intervals |
| `uid_coverage_audit_identity.py` | UID coverage audit checks UIDs |
| `merkle_root_identity.py` | Merkle root builds roots |
| `snapshot_diff_identity.py` | snapshot diff compares snapshots |
| `checkpoint_audit_identity.py` | checkpoint audit verifies checkpoints |
| `run_all_selftests.py` | run selftest for every tool that has one |
| `erasure_rank_identity.py` | erasure rank audits recoverability |
| `repair_set_diversity_identity.py` | repair-set diversity audits groups |
| `repair_window_provenance_audit_identity.py` | repair-window provenance audits windows |
| `identity_alias_confusable_audit_identity.py` | identity alias confusable audits handles |
| `identity_number_theory_payload_scan_identity.py` | identity number-theory payload scans identifiers |
| `issuer_subject_namespace_audit_identity.py` | issuer-subject namespace audits keys |
| `jwt_algorithm_policy_identity.py` | JWT algorithm policy audits verifier rules |
| `oidc_nonce_policy_identity.py` | OIDC nonce policy audits login nonces |
| `dpop_proof_policy_identity.py` | DPoP proof policy audits proof claims |
| `identity_token_time_policy_identity.py` | token time-claim policy audits expiry |
| `identity_map_consistency_identity.py` | identity map consistency audits repo drift |
| `combined_identity_audit_pipeline_identity.py` | combined identity audit runs fourteen audits |
| `oidc_redirect_uri_policy_identity.py` | OIDC redirect URI policy audits exact matches |
| `oidc_state_policy_identity.py` | OIDC state policy audits session and URI binding |
| `oidc_pkce_policy_identity.py` | OIDC PKCE policy audits code binding |
| `id_token_binding_identity.py` | ID token binding audits issuer, audience, azp, nonce |
| `refresh_token_rotation_reuse_identity.py` | Refresh token rotation audit checks reuse and family |
| `oidc_backchannel_logout_identity.py` | Back-channel logout audit checks session termination |
| `fixture_corpus_identity.py` | Fixture corpus locks the identity audit set |
| `anchor_problem_severity_identity.py` | Anchor problem severity audit checks id, kind, severity and triage order |
| `oidc_scope_consent_policy_identity.py` | OIDC scope and consent policy audits scopes and consent |
| `policy_table_check_identity.py` | Policy table check audits policy tables |
| `tls_channel_binding_identity.py` | TLS channel binding audits cnf and jkt |
| `oidc_rp_initiated_logout_identity.py` | RP-initiated logout audits client, redirect, hint, session |
| `oidc_audience_restriction_identity.py` | Audience restriction audits aud and resource server |
| `perspective_gap_finder_identity.py` | Perspective gap finder lists empty and weak matrix cells |
| `anchor_diff_report_identity.py` | Anchor diff report flags added removed and changed anchors |
| `open_question_recurrence_counter_identity.py` | Open question recurrence counter counts recurring questions |
| `client_auth_method_audit_identity.py` | Client auth method audit validates method use |
| `pkce_state_combined_binding_identity.py` | PKCE and state combined binding audit |
| `fixture_corpus_completeness_audit_identity.py` | Fixture corpus completeness audit |
| `h_perspective_audit_identity.py` | H perspective audit lists weak H cells |

The identity tools (REAL-724 to REAL-863) are mapped by problem, perspective,
and open possibility in `docs/identity-map.md`.

Commands:

```sh
python3 tools/repair_ledger.py selftest
python3 tools/repair_ledger.py seal FILE
python3 tools/repair_ledger.py verify FILE.ecc
python3 tools/adversary.py block
python3 tools/adversary.py file 16 3
python3 tools/checker_ledger.py run bindings/python/ecc.py 4000
python3 tools/contract_ledger.py run 400 1
python3 tools/price_of_zero.py table 1e-4
python3 tools/price_of_zero.py crossover
python3 tools/price_of_zero.py target 1e-9 4096
python3 tools/selfhash_demo.py demo
python3 tools/audit_chain.py build 10 chain.json
python3 tools/audit_chain.py verify chain.json
python3 tools/cost_of_error.py compare 1000 1 1e-4
python3 tools/one_datum.py run
python3 tools/keep_or_discard.py compare 1e-4 256
python3 tools/file_flip_curve.py curve 256 1e-4 300
python3 tools/derived_datum.py demo
python3 tools/two_channel.py demo
python3 tools/redundant_datum.py demo
python3 tools/partial_repair.py demo
python3 tools/position_heatmap.py run
python3 tools/code_compare.py table
python3 tools/repair_count.py curve 1e-3
python3 tools/corpus_policy.py plan 1e-4
python3 tools/branching_identity.py run
python3 tools/merge_identity.py run
python3 tools/lineage_identity.py run
python3 tools/resolve_identity.py run
python3 tools/revoke_identity.py run
python3 tools/history_identity.py run
python3 tools/fork_identity.py run
python3 tools/decision_cost.py run
python3 tools/authority_identity.py run
python3 tools/chain_identity.py run
python3 tools/budget_identity.py run
python3 tools/channel_identity.py run
python3 tools/depth_identity.py run
python3 tools/width_identity.py run
python3 tools/checkpoint_identity.py run
python3 tools/path_identity.py run
python3 tools/signature_identity.py run
python3 tools/diamond_identity.py run
python3 tools/git_identity.py run
python3 tools/prune_identity.py run
python3 tools/triple_identity.py run
python3 tools/theorem_identity.py run
python3 tools/application_identity.py run
python3 tools/shape_identity.py run
python3 tools/signed_ledger_identity.py run
python3 tools/general_identity.py run
python3 tools/rotation_identity.py run
python3 tools/revocation_identity.py run
python3 tools/quorum_identity.py run
python3 tools/c_audit_identity.py run
python3 tools/root_rotation_identity.py run
python3 tools/generator_identity.py run
python3 tools/compiled_identity.py run
python3 tools/outside_domain_identity.py run
python3 tools/base_choice_identity.py run
python3 tools/tip_anchor_identity.py run
python3 tools/checkpoint_identity.py run
python3 tools/merkle_path_identity.py run
python3 tools/archive_prefix_identity.py run
python3 tools/two_structure_identity.py run
python3 tools/policy_check_identity.py run
python3 tools/n_branch_merge_identity.py run
python3 tools/redundant_vote_identity.py run
python3 tools/merkle_prefix_identity.py run
python3 tools/reason_string_identity.py run
python3 tools/rotation_walk_identity.py run
python3 tools/cost_meter_identity.py run
python3 tools/quiet_window_identity.py run
python3 tools/interruption_counter_identity.py run
python3 tools/cost_noise_rank_identity.py run
python3 tools/fix_lifetime_identity.py run
python3 tools/forge_quote_identity.py run
python3 tools/timestamp_bind_identity.py run
python3 tools/key_custody_identity.py run
python3 tools/coercion_scope_identity.py run
python3 tools/evidence_subrecord_identity.py run
python3 tools/provenance_envelope_identity.py run
python3 tools/lifecycle_audit_identity.py run
python3 tools/rollback_raid_identity.py run
python3 tools/takedown_map_identity.py run
python3 tools/wait_time_identity.py run
python3 tools/uid_coverage_identity.py run
python3 tools/commit_proof_lint_identity.py run
python3 tools/rotation_lineage_identity.py run
python3 tools/replay_drift_identity.py run
python3 tools/ledger_integrity_identity.py run
python3 tools/event_chain_identity.py run
python3 tools/did_lint_identity.py run
python3 tools/key_lifecycle_identity.py run
python3 tools/canonical_serial_identity.py run
python3 tools/bundle_audit_identity.py run
python3 tools/frontier_lineage_identity.py run
python3 tools/commit_proof_verify_identity.py run
python3 tools/uid_binding_identity.py run
python3 tools/rollover_carry_identity.py run
python3 tools/uid_ingest_identity.py run
python3 tools/append_only_identity.py run
python3 tools/signed_ledger_identity.py run
python3 tools/key_rotation_sim_identity.py run
python3 tools/roundtrip_canonical_identity.py run
python3 tools/ecc_fuzz_identity.py run
python3 tools/shadow_triage_identity.py run
python3 tools/inventory_drift_identity.py run
python3 tools/replay_diff_identity.py run
python3 tools/store_lineage_identity.py run
python3 tools/merkle_snapshot_identity.py run
python3 tools/replay_cursor_identity.py run
python3 tools/ledger_replay_identity.py run
python3 tools/key_timeline_identity.py run
python3 tools/key_ref_identity.py run
python3 tools/pubkey_fingerprint_identity.py run
python3 tools/snapshot_manifest_identity.py run
python3 tools/legacy_census_identity.py run
python3 tools/proof_timeline_identity.py run
python3 tools/schema_audit_identity.py run
python3 tools/ref_integrity_identity.py run
python3 tools/hash_link_audit_identity.py run
python3 tools/ec_point_identity.py run
python3 tools/order_audit_identity.py run
python3 tools/lifecycle_anomaly_identity.py run
python3 tools/revocation_impact_identity.py run
python3 tools/ledger_consistency_identity.py run
python3 tools/snapshot_audit_identity.py run
python3 tools/continuity_audit_identity.py run
python3 tools/invariant_audit_identity.py run
python3 tools/tamper_audit_identity.py run
python3 tools/jsonl_chain_identity.py run
python3 tools/scalar_range_identity.py run
python3 tools/state_machine_identity.py run
python3 tools/history_audit_identity.py run
python3 tools/merkle_proof_identity.py run
python3 tools/append_audit_identity.py run
python3 tools/fixture_runner_identity.py run
python3 tools/replay_diff_harness_identity.py run
python3 tools/evidence_bundle_identity.py run
python3 tools/malformed_fixture_identity.py run
python3 tools/rotation_timeline_identity.py run
python3 tools/uid_coverage_audit_identity.py run
python3 tools/merkle_root_identity.py run
python3 tools/snapshot_diff_identity.py run
python3 tools/checkpoint_audit_identity.py run
python3 tools/erasure_rank_identity.py run
python3 tools/repair_set_diversity_identity.py run
python3 tools/repair_window_provenance_audit_identity.py run
python3 tools/identity_alias_confusable_audit_identity.py run
python3 tools/identity_number_theory_payload_scan_identity.py run
python3 tools/issuer_subject_namespace_audit_identity.py run
python3 tools/jwt_algorithm_policy_identity.py run
python3 tools/oidc_nonce_policy_identity.py run
python3 tools/dpop_proof_policy_identity.py run
python3 tools/identity_token_time_policy_identity.py run
python3 tools/identity_map_consistency_identity.py run
python3 tools/combined_identity_audit_pipeline_identity.py run
python3 tools/oidc_redirect_uri_policy_identity.py run
python3 tools/oidc_state_policy_identity.py run
python3 tools/oidc_pkce_policy_identity.py run
python3 tools/id_token_binding_identity.py run
python3 tools/refresh_token_rotation_reuse_identity.py run
python3 tools/oidc_backchannel_logout_identity.py run
python3 tools/fixture_corpus_identity.py run
python3 tools/anchor_problem_severity_identity.py run
python3 tools/oidc_scope_consent_policy_identity.py run
python3 tools/policy_table_check_identity.py run
python3 tools/tls_channel_binding_identity.py run
python3 tools/oidc_rp_initiated_logout_identity.py run
python3 tools/oidc_audience_restriction_identity.py run
python3 tools/perspective_gap_finder_identity.py run
python3 tools/anchor_diff_report_identity.py run
python3 tools/open_question_recurrence_counter_identity.py run
python3 tools/client_auth_method_audit_identity.py run
python3 tools/pkce_state_combined_binding_identity.py run
python3 tools/fixture_corpus_completeness_audit_identity.py run
python3 tools/h_perspective_audit_identity.py run
```
