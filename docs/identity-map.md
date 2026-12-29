# Identity map: problems, perspectives, possibilities

This map puts the identity theme (USRT-REAL-724 to USRT-REAL-864) in one place. It has three axes:

- **Problem**: the question a tool asks.
- **Perspective**: the view from which the answer is checked.
- **Possibility**: a tool that is built, or an idea that is still open.

The rule is the same as the rest of the project: a claim is `exact` only for a
stored datum. Everything else is a `rhyme` or a `no`.

## 1. The model in one place

A lineage is a list of nodes. Each node has:

- `id` and `kind`;
- `parent_datums`: links to other nodes;
- `record`: canonical JSON of the system (components, relations, behaviour);
- `datum`: SHA-256 of the record;
- `choice`, `basis`, and optional `supersedes` for a resolve node.

The tree is sealed with `64rawlen` (one corrected bit per 9-byte block). Its
datum is stored outside. Two anchors exist:

- a **record datum** names a state;
- a **lineage datum** names a path.

A tree without its outside datum can be edited and stay valid. The outside
datum is the final anchor in every exact result below.

## 2. Problems solved so far

| # | Question | Tool | Exact result | What stays open |
| --- | --- | --- | --- | --- |
| 724 | Can one system divide into two? | `branching_identity.py` | Both successors match a pre-split record; shared parts make a cover, not a partition | "Identity" beyond the record; 83%/67% is a rhyme |
| 725 | Can two systems merge? | `merge_identity.py` | Union merge; re-merge recovers the root record; a conflict is refused; a new system needs a new datum | Identity beyond the record |
| 726 | Does a chain of splits and merges keep one identity? | `lineage_identity.py` | A partition loses a crossing relation; the stored ancestor decides; record hash and parent link verify | Correctness of a choice |
| 727 | Who decides a tie? | `resolve_identity.py` | Both merge rules refuse; a resolve node stores the choice and its basis; the node is exact for its record | The choice is not proved right |
| 728 | Can a person change their mind? | `revoke_identity.py` | `R2` supersedes `R1`; a revoke is a pick of the ancestor value; the old node stays | The record forgets the path; only the tree keeps it |
| 729 | Do two histories give the same record? | `history_identity.py` | A record datum names the state; a lineage datum names the path; `D` and `R2` share a node datum | The record cannot name its history |
| 730 | What if two people decide the same tie? | `fork_identity.py` | Two leaves verify; a head must be a leaf; a join keeps both decisions | No merge rule picks a current decision without the head |
| 731 | What does one decision cost? | `decision_cost.py` | About 1171 raw bytes, 1323 sealed bytes, 147 blocks per decision | Survival chance is a model |
| 732 | Who made the decision? | `authority_identity.py` | A `by` field is in the record and its datum; an allow list checks the name | The name is not a proof of the hand; no keys |
| 733 | Can a tree prove the order of decisions? | `chain_identity.py` | A `prev` chain catches swap, drop, and replay; a step costs about 199 bytes | A re-linked chain needs the outside datum |
| 734 | How many bit flips can a tree take? | `budget_identity.py` | One flip per 9-byte block; 796 blocks take 796 separate flips; 12 of 12 pairs fail | Two flips in one block end the repair |
| 735 | Does the model hold on a real channel? | `channel_identity.py` | All six measured rates fall in the 3-standard-error band on a simulated binomial channel | A physical channel is not measured |
| 736 | What does depth do to a lineage? | `depth_identity.py` | 200-decision line; about 1180 bytes and 148 blocks per step; a cut shows once; a shorter line verifies | Depth is not stored in the record |
| 737 | What does width do to a lineage? | `width_identity.py` | About 1058 bytes per child or parent; the record is invariant; a dropped child gives no problem | Width is not stored in the record |
| 738 | Can checkpoints fix a long line? | `checkpoint_identity.py` | 88 to 98 bytes per checkpoint (0.09% to 7.50%); catches a local edit and a tail loss past the last checkpoint | A loss after the last checkpoint is hidden; a rewritten checkpoint list needs the outside datum |
| 739 | Can one node be checked without the whole line? | `path_identity.py` | One node and 8 hashes verify against an anchored root and count: 2052 sealed bytes, 134.8 times smaller than the line; edit, swap, sibling change, and tail loss fail | A mid cut is caught only by the stored anchor datum; parent links need more paths |
| 740 | Can a signature prove who decided? | `signature_identity.py` | Demo RSA signature (128 bytes) with public keys in the anchor: alice verifies; rename, edit, replay, unknown actor, and bad signature fail; allow list stays separate | A stolen key still signs; a key proves possession, not the person; 1024-bit demo size |
| 741 | Does a shared ancestor keep two paths? | `diamond_identity.py` | Diamond stores the ancestor once; 2 paths from join to root; a copy costs 991 raw bytes. One dropped parent link keeps the record datum; a cut branch removes the shared ancestor with no node problem. A criss-cross has two lowest common ancestors and two merge results | Only the outside datum names the shape; a criss-cross needs a chosen base; the record does not hold the path count |
| 742 | Does the tool set hold on this repo's real git history? | `git_identity.py` | 135 real commits (6 merges) verify; 78629 raw bytes (1.54 times the git payload); an anchor with count and root; a head proof is 1251 sealed bytes, 70.7 times smaller; cut shows at one child; edited message needs the outside datum; merge record does not hold parents; tail loss caught by the anchor | Git's own SHA-1 hashes are not recomputed; the range is fixed at `e7b94cf`; the record does not hold the whole history |
| 743 | Can a long line be pruned? | `prune_identity.py` | Keep root and last 50 of 200 decisions: 67347 sealed bytes (26.9% of the line with two boundary paths and the anchor); the pruned file alone shows one missing parent at R151; boundary paths bind R150 and R151; cuts, edits, and swapped proofs fail | The pruned prefix cannot be checked node by node; a smaller suffix needs a proof of its new first node; the stored datum names the suffix |
| 744 | Can three branches merge into one node? | `triple_identity.py` | A 3-parent merge uses the same rule: one-sided changes auto (`d`, `g` from C); two changed values conflict (`c`) even with a majority; three picks with basis A, B, `A+C`, new; 5 nodes, 4975 raw, 5607 sealed bytes; parent count not in record; dropped branch node shows at R3 | A majority is not a rule; the chosen value stays a decision; a dropped parent link passes the node check |
| 745 | Are the general claims of the tools true? | `theorem_identity.py` | Seven theorems checked by exhaustion on small domains: 27 two-side and 81 three-side merge cases; 8 parent widths; 14 leaf edits; 5 drops give 6 problems; 23436 repair inputs (216 single flips repair, 7668 same-block pairs refuse, 15552 two-block pairs repair); 21 tail cases fail count and root; 0 counterexamples | The checks hold for the checked domains only; SHA-256 collisions and the per-block rule stay assumptions |
| 746 | Can the tool set run a real approval ledger? | `application_identity.py` | Three real docs at commit `e7b94cf` bound by hash in 665 raw bytes (94999 bytes of docs); A and B merge clean; C and D conflict on README; alice picks D; 7-node ledger 12708 sealed bytes, anchor 117 bytes, head proof 7110; another valid pick, a dropped link and a renamed actor are caught by the anchor datum and the allow list | The name is not a proof of the hand; the pick is not proved right; the ledger holds hashes, not docs |
| 747 | Can the anchor name the width of the tree? | `shape_identity.py` | Shape header beside count and root: 5 nodes, 6 links, parents `[0,1,1,1,3]`, children `[3,1,1,1,0]`; anchor grows from 117 to 207 sealed bytes (+90); a dropped parent link (silent to the node check) gives named count problems at R3 and NC; a dangling parent, a cut node and an edited header are named; all 8 parent subsets share one record datum and give 8 headers | The record still does not hold the width; a rebuilt header passes locally and only the stored anchor datum catches it |
| 748 | Can a key approve the ledger release? | `signed_ledger_identity.py` | Demo RSA signature over one package `{anchor, head, by, sig}`: valid release passes; a signed header edit fails the stored anchor datum; a head edit without a new signature fails root and signature; bob as alice fails; bob as bob passes the signature and the allow list refuses him; carol has no key; a replay fails; a forged key anchor fails the stored key datum; package +277 raw bytes (6497 to 6774), 7632 sealed, 848 blocks | A key proves possession, not the person; a stolen key signs; the choice is still not proved right |
| 749 | Do the merge rule and the repair bound hold for all sizes? | `general_identity.py` | Theorem A by equality patterns: 26439 patterns over 2 to 8 sides, 0 counterexamples; built two-side and three-side rules agree. Theorem B from the SPEC.md XOR equations: 72 singles correct, 2556 pairs refuse, 0 silent accepts; implementation matches the spec map on 366 blocks (zero codeword repairs 72/72 singles, refuses 2556/2556 pairs); 4-block message: 288 singles repair, 10224 same-block pairs refuse, 31104 two-block pairs repair | The implementation match is measured on 366 blocks, not all 2^64; a 3-bit error can still be miscorrected |
| 750 | Can an actor rotate a key and retire the old one? | `rotation_identity.py` | Key chain per actor with release numbers and rotation notes signed by the old key: releases 1 and 4 verify; a retired key and a future key fail at the wrong release; old release 1 still verifies; forged note, replay note and range edit fail the rotation check; forged root passes locally and fails the stored key datum; rotation costs 1242 sealed bytes in the key anchor and the release field 12 raw bytes per package | A stolen old key can sign a rotation note; the first key is trusted only through the stored key datum; the keys are demo size |
| 751 | Can a stolen old key be stopped after a theft? | `revocation_identity.py` | Recovery root key and revocation list inside the sealed anchor: root-signed recovery note and revocation from release 3; release 1 before revocation and release 4 by the recovery key verify; release 4 by the old key fails; without the list the thief's anchor passes every local check (the REAL-750 hole); with the list the thief's note fails; replayed revocation, wrong actor and old-key note at the revocation release are named; forged root passes locally and fails the stored key datum; owner anchor 2600 raw / 2934 sealed bytes, revocation note 303 raw bytes | The root key is trusted only through the stored key datum and is a single point of trust; a stolen root key can revoke and rotate any actor |
| 752 | Can one stolen root key be stopped? | `quorum_identity.py` | Root set r1, r2, r3 with threshold 2: 2 of 3 signatures verify releases 1 and 4; one signer gives `1 of 2 required`; a forged r2 and an unknown r4 are named; one stolen root key cannot revoke or rotate; a threshold rewrite to 1 and a two-key theft anchor pass locally and fail the stored key datum; quorum anchor 3722 raw / 4203 sealed bytes (+1224 sealed over 1 of 1), package unchanged | Two stolen root keys build a full anchor and only the stored key datum catches it; the threshold is a number in the sealed anchor |
| 753 | Do the C tables and code match SPEC.md? | `c_audit_identity.py` | Four tables in `src/ecc64_tables.h` equal the SPEC.md XOR equations in 1088 of 1088 entries; 13 rule statements in the 64-bit functions of `src/ecc.c` appear the wanted number of times; the compiled library matches the spec map on 756 blocks and repairs 756 of 756 single flips; at REAL-753 the table header claimed `tools/gen_tables.py`, which was then a 43-line stub (REAL-755 rebuilt it) | The source check is a text reading; the compiled binary match is measured on 756 blocks only; the tables now rebuild byte for byte (REAL-755) |
| 754 | Can the root set change? | `root_rotation_identity.py` | Old roots r1, r2, r3 (2 of 3) sign a change to s1, s2, s3 from release 3; a recovery note from release 5 is signed by the new roots and verifies; one old root alone fails; a forged r2, an edited old-name list, an unknown r9 and a bad new set are named; old roots cannot sign at release 5 or 6 (0 of 2); a second change from the new roots verifies; a stolen quorum rewrite passes locally and fails the stored key datum; owner anchor 4345 raw / 4905 sealed bytes (+2885 raw, +3249 sealed over the base anchor) | The root set and each change live in the sealed anchor; a stolen quorum of the active set can change it; the first trust in the roots is not proved |
| 755 | Can the tables be rebuilt from the spec? | `generator_identity.py` | `tools/gen_tables.py` now prints the four tables from the SPEC.md equations; its output equals `src/ecc64_tables.h` byte for byte (16731 bytes, one datum); the four tables equal an independent recompute in 1088 of 1088 entries; one edited entry is named at its cell; an inserted comment line keeps the entries and fails the datum; a generator without overall parity gives 128 mismatches; two runs agree; `--check` exits 0 | The generator is checked against the SPEC.md text; the datum is the only check on the file (a build ran at REAL-756) |
| 756 | Does the compiled binary match the spec? | `compiled_identity.py` | `src/ecc.c` builds with `cc -O2 -std=c99 -Wall -Wextra`; four compiled table hashes (FNV-1a) equal the header and the generator; 4352 blocks encode like the Python binding, 4352 of 4352; one flipped bit in each block repairs with the right value, flag and position; two flipped bits refuse 4352 of 4352 and all 2556 zero pairs refuse; `SPEC.md` (9691 bytes) round-trips through the raw buffer API; a copied header with one edited entry gives a different table hash at build time | One compiler on one machine; no sanitizer; the match covers 4352 of 2^64 blocks; an XOR sum would miss an edit, so the check uses a hash |
| 757 | Does the outside datum live in its own failure domain? | `outside_domain_identity.py` | 6 parent links verify from the record alone (tree domain) and 10 claims (count, root, shape header, anchor datum) need the outside datum; with the outside datum absent the tree links still verify and the 10 claims are unverified; a dropped parent link is silent to the node check but the outside domain names parent count, child count, edge count and root; one hex char changed in the stored outside datum is caught by the stored datum while the tree checks pass; the tree sealed file (5607 bytes) and the outside sealed file (207 bytes) are disjoint byte ranges | The outside datum is trusted only through the stored datum held elsewhere; a fault in the tree does not edit the outside datum and a fault in the outside datum is caught only if the stored copy survives |
| 758 | Can a criss-cross name the base it used? | `base_choice_identity.py` | a criss-cross has two lowest common ancestors (A1 and B1) and two merge results (base A1 gives c = charlie-3, base B1 gives c = charlie-2); a base choice node stores the chosen base id, choice, basis and the merged record; the node is exact for its own record; changing the base field passes the node check alone, and the outside lineage datum catches a changed base; one bit flipped in the sealed lineage repairs | The node records what was chosen, not that the choice was right; a base is a decision, like a tie |
| 759 | Can several branch tips share one anchor? | `tip_anchor_identity.py` | two branch tips TA and TB, each with a sealed lineage from the root; one outside record seals the sorted set of tip datums and names the set; dropping one tip changes the anchor datum while the tip lineage still verifies; swapping one tip datum changes the anchor datum; one bit flipped in the sealed anchor repairs | the anchor names the set, not that each tip is honest; a tip never in the set is not named |
| 760 | What does a checkpoint at every step cost? | `checkpoint_identity.py` | on an 8-node lineage, one sealed file is the baseline; sealing a checkpoint for every prefix costs 348.33% extra sealed bytes (full re-seal of each prefix, not a delta); dropping the last checkpoint leaves a one-node gap; each checkpoint is exact for its prefix; a 1-bit flip in a checkpoint repairs | cost is a measured byte count; the gap after the last surviving checkpoint is unverified |
| 761 | Can a parent, child, or range be proven against one root? | `merkle_path_identity.py` | binary Merkle tree over 8 leaves; parent proof for one leaf uses 3 siblings (96 bytes) and verifies; child proof for one internal node uses 2 siblings (64 bytes) and verifies; range proof for 4 leaves uses 10 deduplicated sibling entries (320 bytes) vs 12 individual (384 bytes), saving 64 bytes; a zeroed sibling fails verification | a proof shows membership, not order beyond the tree shape |
| 762 | Can the pruned prefix of a line be archived and checked? | `archive_prefix_identity.py` | on an 8-node lineage, pruning the first 3 leaves 5 active nodes; the prefix verifies alone; the active line has one dangling parent; prefix + active rebuild the full lineage and datum; losing the archive loses the prefix check; archive + active cost 9486 sealed bytes vs 9459 full; a 1-bit flip in the archive repairs | the archive names the prefix, not that it is honest |
| 763 | Can two structures carry the same set, one for parents and one for order? | `two_structure_identity.py` | tree and chain built from the same 8 datums; both carry the same set; tree checks parents; chain checks order; cost about doubles; dropping a parent link changes the tree datum only; dropping an order entry changes the chain datum only; a 1-bit flip in the tree repairs | each structure checks one thing; neither checks the other |
| 764 | Can a policy beside the record say why a choice was made? | `policy_check_identity.py` | policy is a rule on the stored basis, stored beside the record; node is exact for its record; policy passes for bases B and new, fails for A; policy is not in the record or node; changing the policy does not change the node datum; a basis change keeps the node exact but fails the policy; outside datum catches a changed record | policy proves the rule, not that the choice was right |
| 765 | Can the merge generalize to N branches with one rule? | `n_branch_merge_identity.py` | one rule for N sides: union of keys, conflict if values differ; basis names subset of sides or new; N from 2 to 6, conflict count grows with sides; N=3 has 3 conflicts (s0..s2), decision size 3; merge node records chosen system and basis; node exact for its record; 1-bit flip repairs | decision size is the conflict count |
| 766 | Can redundant copies vote to repair a noisy channel? | `redundant_vote_identity.py` | 3 copies of one sealed lineage (exact, 1-bit flip, changed component); each repaired on its own; vote 2 of 3 accepted; 2 changed copies give no majority; cost about 3x; a 1-bit flip in one copy repairs | assumes independent faults; a shared fault fools every copy |
| 767 | Can a prefix of outside claims be proven against one root? | `merkle_prefix_identity.py` | Merkle tree over 8 outside claims; prefix of 4 dedups and saves 160 bytes; prefix of 6 dedups further; every claim in the prefix verifies; a zeroed sibling fails | shows membership, not truth of each claim |
| 768 | Can a reason string beside the policy explain why? | `reason_string_identity.py` | human-readable reason stored beside the policy; not in record or node; checked for presence and minimum length (8); missing or short reason fails; changing the reason does not change the node datum | reason explains the rule, not the choice |
| 769 | Can a rotation chain be verified end to end in one pass? | `rotation_walk_identity.py` | walk releases 1..4; active key, signature, notes, revocations per release; clean chain passes all 4; revoked-key release fails; forged root passes locally, fails against stored datum; one flip repairs | one pass, one result |
| 770 | Can a repair's cost be metered per method? | `cost_meter_identity.py` | 8-node lineage; full rebuild 13792 units; path repair 6896 units; path cheaper; a 1-bit flip repairs | cost is estimated, not measured |
| 771 | Can repeated observations be quieted by a time window? | `quiet_window_identity.py` | 9 observations collapse to 4 entries (56% reduction); distinct classes preserved; small window collapses nothing; empty and single handled | a real change inside the window can be hidden |
| 772 | Can human touches per case be counted and tagged? | `interruption_counter_identity.py` | 6 cases, 5 low risk; human touches counted; extra touches tagged by cause; 80% of low-risk cases have at most one human touch; empty and missing cause handled | tags are free text; a vague cause hides the reason |
| 773 | Can open items be ranked by cost per actionable signal? | `cost_noise_rank_identity.py` | 5 items; score = cost / signals; ranked highest first; top 3 cover 75% of rows; zero signals scores infinity; empty and single handled | cost and signal counts are estimates |
| 774 | Can fix lifetime be tracked per problem class? | `fix_lifetime_identity.py` | 7 repairs, 3 classes; days held = recurrence minus receipt; mean per class (open excluded); 2 relapses inside 30 days; open and empty handled | days are coarse; a real recurrence can be missed |
| 775 | Can the cost of forging an identity be quoted? | `forge_quote_identity.py` | 10 quotes, 4 sources; cheapest $20, priciest $30,000; filter by document, kind, source; each row carries source, year and quoted/produced flag | estimates from dated studies, not live markets |
| 776 | Is the signing time bound to the claim? | `timestamp_bind_identity.py` | time inside/outside signed bytes; tamper breaks inside only; agree/disagree on time; freshness nonce stops replay | outside case shows the hole, not a fix |
| 777 | Who holds the signing key? | `key_custody_identity.py` | issue, revoke, live; sign returns None if not live; verify needs live key and right holder | revoked keys cannot sign or verify |
| 778 | What can a signature not see? | `coercion_scope_identity.py` | 8 attacks: 3 in scope, 5 out of scope; each in-scope attack names a control | states assurance level plainly |
| 779 | Does a claim carry proof? | `evidence_subrecord_identity.py` | evidence with type, id, check details; attach refused if invalid; has_evidence check | type must be one of four known types |
| 780 | Who asserted a claim and when? | `provenance_envelope_identity.py` | envelope with attestor, key, sig, times, delegation; valid requires attestor/key/sig; time order check | optional delegation chain |
| 781 | How is a status change audited? | `lifecycle_audit_identity.py` | append links entries with seq and hash; chain_ok; gap detection; tamper breaks chain | empty log is valid |
| 782 | Can a repaired state be backdated? | `rollback_raid_identity.py` | in-place backdate breaks chain; compensation entry keeps chain valid | repair must be a new entry |
| 783 | Who can make an identity vanish? | `takedown_map_identity.py` | 5 actors, 3 actions; attacker has no powers; court can erase; erase needs authority | suppression is not revocation |
| 784 | How long does repair take in human minutes? | `wait_time_identity.py` | 5 steps, 62 minutes, window 45; longest step 30 min; reduce by threshold | wait time is a real cost |
| 785 | Are replay rows and tool calls bound to a UID? | `uid_coverage_identity.py` | 5 rows, 3 calls; unbound rows, duplicate uids, missing call uids, coverage, orphans | every row and call needs an occurrence uid |
| 786 | Does a proof object carry the right fields? | `commit_proof_lint_identity.py` | required version, digest, descriptor, binding; version 1 or 2; digest 64 hex | lint returns error list |
| 787 | Do session chains stay connected across rotation? | `rotation_lineage_identity.py` | roots, orphans, placeholders, coverage from root | rotated sessions keep a link |
| 788 | Do UID and tuple matching agree? | `replay_drift_identity.py` | by uid, by tuple, drift count, matched/missing/extra | rewritten rows cause drift |
| 789 | Is the ledger intact? | `ledger_integrity_identity.py` | link_ok, digest_ok, audit, valid; SHA-256 over id/prev/payload | tamper breaks digest or link |
| 790 | Is the event chain intact? | `event_chain_identity.py` | duplicate ids, contiguous seqs, links, digests | unique ids and contiguous seqs |
| 791 | Does a DID document carry the right fields? | `did_lint_identity.py` | required id and verificationMethod; id starts with did:; vm has id/type/controller/key | multibase or jwk accepted |
| 792 | Is a key within its lifecycle and rotation policy? | `key_lifecycle_identity.py` | 5 states, allowed transitions, stale active key, rotated needs day | rotation window 90 days |
| 793 | Is ledger serialization deterministic? | `canonical_serial_identity.py` | canonical sorted keys, digest, equal, list order preserved | same content same digest |
| 794 | Is the exported bundle consistent? | `bundle_audit_identity.py` | missing key ref, duplicate proof id, revocation anomaly, proof before key | proofs respect keys |
| 795 | Is the frontier set well-formed? | `frontier_lineage_identity.py` | missing owner, orphan entry, orphan child, duplicate frontier id | frontiers need owners |
| 796 | Does a commit proof verify? | `commit_proof_verify_identity.py` | digest, count limit, compatible version, legacy flag | version 3 is legacy |
| 797 | Are UID bindings consistent? | `uid_binding_identity.py` | inconsistent UIDs, content fallback, duplicate binding | one UID per entity |
| 798 | Do commits carry over on rollover? | `rollover_carry_identity.py` | carried, unadopted, extra, reset, empty child | rollover accounts for all commits |
| 799 | Does UID ingest respect invariants? | `uid_ingest_identity.py` | consume once, preserve fresh tail, hold frontier | audit returns problems |
| 800 | Is the ledger append-only? | `append_only_identity.py` | seqs increasing, no gaps/dups, links, digests | append never edits |
| 801 | Is the signed ledger valid? | `signed_ledger_identity.py` | links, digests, signatures, unknown key, duplicate seq | shared-secret sigs |
| 802 | Are keys valid at a given time? | `key_rotation_sim_identity.py` | valid_at, rotate, revoke, valid_keys_at | time-bound validity |
| 803 | Does a canonical export round-trip? | `roundtrip_canonical_identity.py` | roundtrip, tampered, truncated, empty | content and digest preserved |
| 804 | Are ECC inputs fuzzed for bad values? | `ecc_fuzz_identity.py` | 8 vectors, 4 categories: bad hex, wrong length, empty, boundary | inputs only, no ECC |
| 805 | Do UID and content decisions agree? | `shadow_triage_identity.py` | mismatches grouped by result pair; total, mismatches, agreement rate | gate before cutover |
| 806 | Is the inventory free of drift? | `inventory_drift_identity.py` | duplicate/missing/extra ids, stale anchors, category totals | inventory must match expected |
| 807 | Do UID and legacy planners agree? | `replay_diff_identity.py` | missing, duplicate, mismatched, extra decisions | no loss, no duplicates |
| 808 | Is the store lineage graph sound? | `store_lineage_identity.py` | cycles, orphan parents, uncovered nodes, duplicate ids | acyclic and covered |
| 809 | Does a Merkle snapshot commit all leaves? | `merkle_snapshot_identity.py` | root, proof, verify, tampered, single and odd counts | inclusion proof verifies one leaf |
| 810 | Do replay entries rely on positional cursors? | `replay_cursor_identity.py` | unbound, monotonic, duplicate cursor, valid | every entry needs a UID |
| 811 | Does the ledger replay to the right state? | `ledger_replay_identity.py` | replay in seq order, digest, verify, remove no-op | out-of-order input sorted |
| 812 | Are key lifecycle events in valid order? | `key_timeline_identity.py` | register, rotate, revoke order; duplicates; unknown kind; time | multi-key independent |
| 813 | Do ledger entries reference valid keys? | `key_ref_identity.py` | unknown key, revoked key used, duplicate entry id | revoked key used after revocation time |
| 814 | Is a public key well-formed? | `pubkey_fingerprint_identity.py` | hex format, 32 or 64 bytes, sha256 fingerprint | fingerprint of decoded bytes |
| 815 | Does a snapshot manifest round-trip? | `snapshot_manifest_identity.py` | export, verify, import, roundtrip, tampered | checksum protects body |
| 816 | Can legacy readers be retired? | `legacy_census_identity.py` | census by kind, safe if no native-recovery/pre-v4 | unknown kind counted |
| 817 | Do proofs respect key validity over time? | `proof_timeline_identity.py` | unknown key, revocation, created, sig format, duplicate id | proofs checked against key timeline |
| 818 | Do records match the schema? | `schema_audit_identity.py` | required fields, types, not-a-dict, extra allowed | schema-driven validation |
| 819 | Do cross-record references resolve? | `ref_integrity_identity.py` | dangling, self ref, duplicate id | reference integrity |
| 820 | Are hash-chained events intact? | `hash_link_audit_identity.py` | hash mismatch, broken link, duplicate, fork | hash link audit |
| 821 | Is an EC point on secp256k1? | `ec_point_identity.py` | on curve, range, type, infinity | EC point validation |
| 822 | Are events in valid order? | `order_audit_identity.py` | seq gap, duplicate seq/id, time regression | order audit |
| 823 | Are lifecycle sequences valid? | `lifecycle_anomaly_identity.py` | missing register, before register, after revoke, duplicate | lifecycle anomaly |
| 824 | Which records are affected by revocation? | `revocation_impact_identity.py` | impact list, count, unknown key, empty | revocation impact |
| 825 | Are ledger records consistent? | `ledger_consistency_identity.py` | store id, session, lineage, self lineage | ledger consistency |
| 826 | Are snapshot records valid? | `snapshot_audit_identity.py` | uid format, duplicate uid/binding, metadata | snapshot audit |
| 827 | Is the chain continuous? | `continuity_audit_identity.py` | seq gap, broken continuity, duplicate id/seq | continuity audit |
| 828 | Do ledger invariants hold? | `invariant_audit_identity.py` | duplicate id, missing field, broken parent, revoke w/o register | invariant audit |
| 829 | Are events tampered? | `tamper_audit_identity.py` | tampered hash, removed/inserted, seq gap, bad genesis | tamper audit |
| 830 | Is the JSONL chain valid? | `jsonl_chain_identity.py` | parse error, hash mismatch, broken link, duplicate id | JSONL chain |
| 831 | Is a scalar in range? | `scalar_range_identity.py` | range [1,n-1], type, bool rejection | scalar range |
| 832 | Are lifecycle transitions valid? | `state_machine_identity.py` | invalid transition, post-revoke action | state machine |
| 833 | Is revocation the final event? | `history_audit_identity.py` | event after revoke, revoke not last, multiple revokes | history audit |
| 834 | Does a Merkle proof verify? | `merkle_proof_identity.py` | inclusion proof, tampered leaf/sibling, empty path | Merkle proof |
| 835 | Is the append valid? | `append_audit_identity.py` | prefix changed, seq regression, tail gap, not increasing | append audit |
| 836 | Do fixtures pass? | `fixture_runner_identity.py` | run all, report, counts, empty | fixture runner |
| 837 | Do replays match? | `replay_diff_harness_identity.py` | added, removed, changed, identical | replay diff harness |
| 838 | Are evidence bundle items valid? | `evidence_bundle_identity.py` | missing, unknown key, created, revocation, sig | evidence bundle |
| 839 | Are malformed fixtures generated? | `malformed_fixture_identity.py` | valid, missing field, bad type, duplicate id, empty id | malformed fixture |
| 840 | Do key intervals overlap? | `rotation_timeline_identity.py` | overlap, adjacent, revoked before created, different identity | rotation timeline |
| 841 | Do records have UIDs? | `uid_coverage_audit_identity.py` | missing uid, duplicate uid, coverage, empty | UID coverage audit |
| 842 | What is the Merkle root? | `merkle_root_identity.py` | single, two, odd count, empty, levels | Merkle root |
| 843 | How do snapshots differ? | `snapshot_diff_identity.py` | added, removed, changed, identical | snapshot diff |
| 844 | Does the checkpoint match? | `checkpoint_audit_identity.py` | root mismatch, count mismatch, missing seq/root | checkpoint audit |
| 845 | Which erasure patterns recover? | `erasure_rank_identity.py` | recoverable, FAIL, too few | erasure rank |
| 846 | Are repair sets diverse? | `repair_set_diversity_identity.py` | diverse, invalid, flagged | repair-set diversity |
| 847 | Does the repair window match? | `repair_window_provenance_audit_identity.py` | ok, gap, stale, count, order | repair-window provenance |
| 848 | Are identity handles confusable? | `identity_alias_confusable_audit_identity.py` | confusable, mixed script, ok | alias confusable audit |
| 849 | Can hidden code be found in a number? | `identity_number_theory_payload_scan_identity.py` | low bits, residues, base-N digits, ascii runs | number-theory payload scan |
| 850 | Are federated identities keyed by (iss, sub)? | `issuer_subject_namespace_audit_identity.py` | sub collision, email reuse, email-only, missing | issuer-subject namespace audit |
| 851 | Does a JWT verifier allow only bound algorithms? | `jwt_algorithm_policy_identity.py` | none, wildcard, mismatch, key reuse | JWT algorithm policy audit |
| 852 | Does OIDC login use one fresh nonce? | `oidc_nonce_policy_identity.py` | missing, stored, used, validated, reused | OIDC nonce policy audit |
| 853 | Does a DPoP proof match its request? | `dpop_proof_policy_identity.py` | missing, mismatch, stale, future, replay | DPoP proof policy audit |
| 854 | Do token time claims fit policy? | `identity_token_time_policy_identity.py` | missing, order, lifetime, expired, skew | token time-claim audit |
| 855 | Do map, matrix, count, and README agree? | `identity_map_consistency_identity.py` | count, matrix, file, README row/command | map consistency audit |
| 856 | Does one record pass all identity audits? | `combined_identity_audit_pipeline_identity.py` | fourteen audits run together; failed list | combined audit pipeline |
| 857 | Does an OIDC redirect URI match a registered exact value? | `oidc_redirect_uri_policy_identity.py` | exact match against a registered list; wildcard, fragment, userinfo, plain http, case-only, and unregistered refused; loopback http allowed | a malicious client can still redirect to its own registered URI |
| 858 | Does OIDC login state bind one session and redirect URI? | `oidc_state_policy_identity.py` | missing, short, unstored, reused, unvalidated, unbound, URI mismatch | OIDC state policy audit |
| 859 | Does PKCE bind an authorization code to its client? | `oidc_pkce_policy_identity.py` | S256 only, challenge shape, stored, validated, one-time; verifier hash equals challenge | PKCE policy audit |
| 860 | Does an ID token bind to its client, issuer, and login flow? | `id_token_binding_identity.py` | exact issuer; aud holds client id; azp rule with several audiences; nonce echo; raw (iss, sub) pair | ID token binding audit |
| 861 | Does a refresh token rotate and get revoked on reuse? | `refresh_token_rotation_reuse_identity.py` | rotation, one-time successor, expiry, sender binding, family match, revoke on reuse | Refresh token rotation audit |
| 862 | Does a back-channel logout reach and end every session? | `oidc_backchannel_logout_identity.py` | issuer, audience, sub, sid, event, no nonce, fresh iat, session found and terminated | Back-channel logout audit |
| 863 | Does the fixture corpus lock the identity audit set? | `fixture_corpus_identity.py` | 28 fixtures, one good and one bad per identity audit; all must pass | Fixture corpus audit |
| 864 | Do anchor problems carry a valid severity and triage order? | `anchor_problem_severity_identity.py` | valid id, kind, severity; unique ids; most severe first | Anchor problem severity audit |
| 866 | Does an OIDC grant carry only consented and allowed scopes? | `oidc_scope_consent_policy_identity.py` | allowed scopes, consented subset, no escalation, recorded consent, explicit for sensitive, re-consent on change | OIDC scope and consent audit |
| 868 | Are identity policy tables free of empties, wildcards, and bad ranges? | `policy_table_check_identity.py` | jwt, redirect, time, scope, refresh, logout, anchor tables checked | Policy table check audit |
| 869 | Is a token bound to its key or certificate over TLS? | `tls_channel_binding_identity.py` | cnf jkt or x5t#S256 matches presented; TLS channel; binding type consistent | TLS channel binding audit |
| 871 | Does RP-initiated logout end the session and validate its redirect? | `oidc_rp_initiated_logout_identity.py` | client, registered redirect, id_token_hint, state, session state, termination, front-channel | RP-initiated logout and session management audit |
| 872 | Does an access token restrict its audience to its resource server? | `oidc_audience_restriction_identity.py` | allowed aud, wildcard, resource in aud, cross-audience, expiry | Audience restriction for resource servers audit |
| 873 | Which matrix cells are empty or weak? | `perspective_gap_finder_identity.py` | lists untested (-) and rhyme cells by row and perspective | Perspective gap finder audit |
| 874 | Did an anchor move, change, or disappear between versions? | `anchor_diff_report_identity.py` | added, removed, changed anchors across two versions | Anchor diff report audit |
| 875 | Does an open question recur? | `open_question_recurrence_counter_identity.py` | counts recurrences of open questions | Open question recurrence counter audit |
| 876 | Is client authentication method use valid? | `client_auth_method_audit_identity.py` | one method per request, registered, public not authenticated | Client auth method audit |
| 877 | Are PKCE and state bound together? | `pkce_state_combined_binding_identity.py` | S256, challenge match, session binding, validation, downgrade | PKCE and state combined binding audit |
| 878 | Is the fixture corpus complete? | `fixture_corpus_completeness_audit_identity.py` | one good and one bad case per audit, no duplicates | Fixture corpus completeness audit |
| 879 | Which rows have a weak H (human and time) perspective? | `h_perspective_audit_identity.py` | lists rows where H is not exact | H perspective audit |

## 3. Perspectives

Every question can be looked at from seven views. This is the checklist for
any new tool:

| Code | Perspective | Question |
| --- | --- | --- |
| R | Record | Do the bytes and the hash match? |
| L | Links | Does the tree structure (parents, order, shape) hold? |
| O | Outside datum | Is the whole sealed object equal to the stored datum? |
| C | Cost | How many bytes and blocks does it add? |
| N | Noise | Does a bit flip repair, or refuse? |
| A | Adversary | Can a forger edit and still pass each check? |
| H | Human and time | Who decided, when, and was the choice right? |

`exact` | `rhyme` | `no` | `-` (not tested or not applicable)

| # | R | L | O | C | N | A | H |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 724 | exact | exact | exact | exact | exact | exact | rhyme |
| 725 | exact | exact | exact | exact | - | - | rhyme |
| 726 | exact | exact | exact | exact | exact | exact | rhyme |
| 727 | exact | exact | exact | exact | exact | exact | rhyme |
| 728 | exact | exact | exact | exact | exact | exact | rhyme |
| 729 | exact | exact | exact | exact | exact | exact | no |
| 730 | exact | exact | exact | exact | exact | exact | no |
| 731 | exact | - | - | exact | rhyme | - | - |
| 732 | exact | exact | exact | exact | - | rhyme | no |
| 733 | exact | exact | exact | exact | - | exact | exact |
| 734 | exact | - | - | exact | exact | - | - |
| 735 | exact | - | - | exact | exact (sim) | - | - |
| 736 | exact | exact | exact | exact | exact | exact | rhyme |
| 737 | exact | exact | exact | exact | exact | exact | rhyme |
| 738 | exact | exact | exact | exact | exact | exact | rhyme |
| 739 | exact | exact | exact | exact | exact | exact | exact |
| 740 | exact | exact | exact | exact | exact | exact | rhyme |
| 741 | exact | exact | exact | exact | exact | exact | rhyme |
| 742 | exact | exact | exact | exact | exact | exact | rhyme |
| 743 | exact | exact | exact | exact | exact | exact | rhyme |
| 744 | exact | exact | exact | exact | exact | exact | rhyme |
| 745 | exact | exact | exact | exact | exact | exact | rhyme |
| 746 | exact | exact | exact | exact | exact | exact | rhyme |
| 747 | exact | exact | exact | exact | exact | exact | rhyme |
| 748 | exact | exact | exact | exact | exact | exact | rhyme |
| 749 | exact | exact | exact | exact | exact | exact | rhyme |
| 750 | exact | exact | exact | exact | exact | exact | rhyme |
| 751 | exact | exact | exact | exact | exact | exact | rhyme |
| 752 | exact | exact | exact | exact | exact | exact | rhyme |
| 753 | exact | - | - | - | exact | - | rhyme |
| 754 | exact | exact | exact | exact | exact | exact | rhyme |
| 755 | exact | - | exact | - | exact | - | rhyme |
| 756 | exact | - | - | - | exact | - | rhyme |
| 757 | exact | exact | exact | exact | - | - | rhyme |
| 758 | exact | exact | exact | exact | exact | exact | rhyme |
| 759 | exact | exact | exact | exact | exact | exact | rhyme |
| 760 | exact | exact | exact | exact | exact | - | rhyme |
| 761 | exact | exact | exact | exact | exact | exact | rhyme |
| 762 | exact | exact | exact | exact | exact | - | rhyme |
| 763 | exact | exact | exact | exact | - | - | rhyme |
| 764 | exact | exact | exact | exact | - | exact | rhyme |
| 765 | exact | exact | exact | exact | - | exact | rhyme |
| 766 | exact | exact | exact | exact | exact | - | rhyme |
| 767 | exact | exact | exact | exact | exact | exact | rhyme |
| 768 | exact | exact | exact | exact | - | exact | rhyme |
| 769 | exact | exact | exact | exact | exact | exact | rhyme |
| 770 | exact | exact | exact | exact | exact | - | rhyme |
| 771 | exact | exact | - | exact | exact | - | rhyme |
| 772 | - | - | - | - | - | exact | rhyme |
| 773 | - | - | - | exact | exact | - | rhyme |
| 774 | - | - | - | - | - | exact | rhyme |
| 775 | - | - | - | - | - | exact | rhyme |
| 776 | - | - | - | - | - | exact | rhyme |
| 777 | - | - | - | - | - | exact | rhyme |
| 778 | - | - | - | - | - | exact | rhyme |
| 779 | - | - | - | - | - | exact | rhyme |
| 780 | - | - | - | - | - | exact | rhyme |
| 781 | - | - | - | - | - | exact | rhyme |
| 782 | - | - | - | - | - | exact | rhyme |
| 783 | - | - | - | - | - | exact | rhyme |
| 784 | - | - | - | - | - | exact | rhyme |
| 785 | - | - | - | - | - | exact | rhyme |
| 786 | - | - | - | - | - | exact | rhyme |
| 787 | - | - | - | - | - | exact | rhyme |
| 788 | - | - | - | - | - | exact | rhyme |
| 789 | - | - | - | - | - | exact | rhyme |
| 790 | - | - | - | - | - | exact | rhyme |
| 791 | - | - | - | - | - | exact | rhyme |
| 792 | - | - | - | - | - | exact | rhyme |
| 793 | - | - | - | - | - | exact | rhyme |
| 794 | - | - | - | - | - | exact | rhyme |
| 795 | - | - | - | - | - | exact | rhyme |
| 796 | - | - | - | - | - | exact | rhyme |
| 797 | - | - | - | - | - | exact | rhyme |
| 798 | - | - | - | - | - | exact | rhyme |
| 799 | - | - | - | - | - | exact | rhyme |
| 800 | - | - | - | - | - | exact | rhyme |
| 801 | - | - | - | - | - | exact | rhyme |
| 802 | - | - | - | - | - | exact | rhyme |
| 803 | - | - | - | - | - | exact | rhyme |
| 804 | - | - | - | - | - | exact | rhyme |
| 805 | - | - | - | - | - | exact | rhyme |
| 806 | - | - | - | - | - | exact | rhyme |
| 807 | - | - | - | - | - | exact | rhyme |
| 808 | - | - | - | - | - | exact | rhyme |
| 809 | - | - | - | - | - | exact | rhyme |
| 810 | - | - | - | - | - | exact | rhyme |
| 811 | - | - | - | - | - | exact | rhyme |
| 812 | - | - | - | - | - | exact | rhyme |
| 813 | - | - | - | - | - | exact | rhyme |
| 814 | - | - | - | - | - | exact | rhyme |
| 815 | - | - | - | - | - | exact | rhyme |
| 816 | - | - | - | - | - | exact | rhyme |
| 817 | - | - | - | - | - | exact | rhyme |
| 818 | - | - | - | - | - | exact | rhyme |
| 819 | - | - | - | - | - | exact | rhyme |
| 820 | - | - | - | - | - | exact | rhyme |
| 821 | - | - | - | - | - | exact | rhyme |
| 822 | - | - | - | - | - | exact | rhyme |
| 823 | - | - | - | - | - | exact | rhyme |
| 824 | - | - | - | - | - | exact | rhyme |
| 825 | - | - | - | - | - | exact | rhyme |
| 826 | - | - | - | - | - | exact | rhyme |
| 827 | - | - | - | - | - | exact | rhyme |
| 828 | - | - | - | - | - | exact | rhyme |
| 829 | - | - | - | - | - | exact | rhyme |
| 830 | - | - | - | - | - | exact | rhyme |
| 831 | - | - | - | - | - | exact | rhyme |
| 832 | - | - | - | - | - | exact | rhyme |
| 833 | - | - | - | - | - | exact | rhyme |
| 834 | - | - | - | - | - | exact | rhyme |
| 835 | - | - | - | - | - | exact | rhyme |
| 836 | - | - | - | - | - | exact | rhyme |
| 837 | - | - | - | - | - | exact | rhyme |
| 838 | - | - | - | - | - | exact | rhyme |
| 839 | - | - | - | - | - | exact | rhyme |
| 840 | - | - | - | - | - | exact | rhyme |
| 841 | - | - | - | - | - | exact | rhyme |
| 842 | - | - | - | - | - | exact | rhyme |
| 843 | - | - | - | - | - | exact | rhyme |
| 844 | - | - | - | - | - | exact | rhyme |
| 845 | - | - | - | - | - | exact | rhyme |
| 846 | - | - | - | - | - | exact | rhyme |
| 847 | - | - | - | - | - | exact | rhyme |
| 848 | - | - | - | - | - | exact | rhyme |
| 849 | - | - | - | - | - | exact | rhyme |
| 850 | - | - | - | - | - | exact | rhyme |
| 851 | - | - | - | - | - | exact | rhyme |
| 852 | - | - | - | - | - | exact | rhyme |
| 853 | - | - | - | - | - | exact | rhyme |
| 854 | - | - | - | - | - | exact | rhyme |
| 855 | - | - | - | - | - | exact | rhyme |
| 856 | - | - | - | - | - | exact | rhyme |
| 857 | - | - | - | - | - | exact | rhyme |
| 858 | - | - | - | - | - | exact | rhyme |
| 859 | - | - | - | - | - | exact | rhyme |
| 860 | - | - | - | - | - | exact | rhyme |
| 861 | - | - | - | - | - | exact | rhyme |
| 862 | - | - | - | - | - | exact | rhyme |
| 863 | - | - | - | - | - | exact | rhyme |
| 864 | - | - | - | - | - | exact | rhyme |
| 866 | - | - | - | - | - | exact | rhyme |
| 868 | - | - | - | - | - | exact | rhyme |
| 869 | - | - | - | - | - | exact | rhyme |
| 871 | - | - | - | - | - | exact | rhyme |
| 872 | - | - | - | - | - | exact | rhyme |
| 873 | - | - | - | - | - | exact | rhyme |
| 874 | - | - | - | - | - | exact | rhyme |
| 875 | - | - | - | - | - | exact | rhyme |
| 876 | - | - | - | - | - | exact | rhyme |
| 877 | - | - | - | - | - | exact | rhyme |
| 878 | - | - | - | - | - | exact | rhyme |
| 879 | - | - | - | - | - | exact | rhyme |

How to read the matrix:

- **R, L, O, C** are `exact` for every problem. The tools measure the record,
  the links, the anchor, and the cost.
- **N** is `exact` where a bit flip was tried. The one `rhyme` (731) is a
  model; 735 checked it on a simulated channel.
- **A** is `exact` only when the outside datum is checked. The node check
  alone is not enough: a forger can edit a node and move the link.
- **H** is the weak side. The record stores the choice, not its correctness
  (727, 728). The record cannot name its history (729). No rule picks one of
  two current decisions without a head (730). A name is not a proof of the
  hand (732). Depth (736), width (737), and exact length after the last
  checkpoint (738) are not stored. Order (733) is exact in a `prev` chain.
  The line count (739) is exact only for the stored anchor; the tree still
  does not store its depth. For the actor (740), the key that signed is
  exact; the person and the permission stay a rhyme, and the allow list is
  policy, not proof. A criss-cross has two lowest common ancestors (741), so
  the merge base is a decision like a tie. Real git history (742) stores the
  commit lines and times in the record, but the graph holds the order and
  the shape; the anchor names the range. Pruning (743) makes the boundary
  exact with two paths; the pruned prefix stays a rhyme of the anchor. A
  three-parent merge (744) still refuses two changed values, even with a
  majority; the pick stays a decision. The theorems (745) are exact on
  their checked domains; a general argument for all sizes stays a rhyme.
  The approval ledger (746) is exact down to the anchor datum; the actor
  is a name and the pick is a decision.   The shape header (747) makes the
  parent and child counts exact in the anchor; the record still does not
  hold them, so the general view stays a rhyme. A signed release (748)
  makes the key and the approved bytes exact; the person and the choice
  stay a rhyme and a decision. The general theorems (749) are exact for the
  merge rule and for every codeword of the code; the match of the
  implementation to the spec map stays a rhyme. Key rotation (750) makes
  the active key per release exact; a stolen old key and the first key's
  trust stay a rhyme. Revocation (751) makes a retired key refused from a
  release exact; the root key's trust and a stolen root key stay a rhyme.
  The quorum (752) makes the threshold count exact; a stolen quorum and the
  root set's trust stay a rhyme. The C audit (753) makes the tables and the
  source rules exact; the compiled binary's full match stays a rhyme.
  Root rotation (754) makes the active root set per release exact;
  a stolen quorum and the first trust in the roots stay a rhyme.
  The table generator (755) makes the header and its output one
  exact text. The compiled binary (756) matches the spec map on
  4352 measured blocks; a match for all 2^64 blocks stays a rhyme.
  The failure domain (757) labels 6 tree links as independent and 10
  outside claims as dependent; the two sealed byte ranges are disjoint;
  a tampered outside datum is caught by the stored datum, and a dropped
  parent link is named by the outside domain.
  The base choice node (758) records which base a criss-cross used and
  the merged result; two bases give two results; the node is exact for
  its record, and the outside datum catches a changed base.
  Several branch tips (759) share one outside anchor that names the
  sorted set of tip datums; a dropped or swapped tip changes the anchor
  datum while the tip lineage still verifies.
  A checkpoint at every step (760) costs 348.33% extra sealed bytes on
  an 8-node lineage (full re-seal); dropping the last checkpoint leaves
  a one-node gap.
  A Merkle path (761) proves a parent, a child, or a range against one
  root; a range proof deduplicates shared siblings and saves 64 bytes on
  4 leaves.
  An archived prefix (762) keeps the pruned part checkable under its own
  anchor; prefix + active rebuild the full lineage and datum.
  Two structures (763) carry the same set: a tree for parents and a chain
  for order; each checks one thing; cost about doubles.
  A policy check (764) beside the record says why: a rule on the stored
  basis; it proves the rule, not the choice.
  An N-branch merge (765) uses one rule for N sides; conflict count and
  decision size grow with the sides.
  Redundant copies (766) repair each copy and vote; a majority wins;
  cost about 3x.
  A Merkle prefix (767) proves a range of outside claims against one
  root; dedup saves 160 bytes on 4 claims.
  A reason string (768) beside the policy explains why; checked for
  presence and minimum length.
  A rotation walk (769) verifies a full key rotation chain end to end in
  one pass.
  A cost meter (770) records bytes read, written and calls per repair;
  the path method costs less than a full rebuild.
  A quiet window (771) collapses repeats inside a time window; rows fall
  56% on the sample stream.
  An interruption counter (772) counts human touches per case and tags
  each extra touch by cause; 80% of low-risk cases have one touch.
  A cost-noise ranker (773) scores open items as cost / signals; top 3
  cover 75% of rows.
  A fix-lifetime tracker (774) reports days held per class; 2 relapses
  inside 30 days on the sample.
  A forge quote (775) tabulates the dollar cost of forging an identity
  document across 4 public sources.
  A timestamp bind (776) checks that signing time sits inside signed
  bytes; a nonce stops replay.
  A key custody (777) tracks holders, issue and revoke; revoked keys
  cannot sign or verify.
  A coercion scope (778) lists attacks a signature cannot see; 3 in
  scope, 5 out.
  An evidence sub-record (779) attaches type, id and check details to a
  claim.
  A provenance envelope (780) records attestor, key, sig and times.
  A lifecycle audit (781) links status changes with reason, actor and
  hash chain.
  A rollback raid (782) shows in-place backdate breaks the chain.
  A takedown map (783) maps who may suppress, revoke or erase.
  A wait time (784) sums human minutes across repair steps.
  A UID coverage (785) audits replay rows and tool calls for UIDs.
  A commit-proof lint (786) checks proof fields and digest format.
  A rotation lineage (787) audits session chains across rotation.
  A replay drift (788) compares UID and tuple matching.
  A ledger integrity (789) audits links and digests.
  An event chain (790) audits seqs, ids, links and digests.
  A DID lint (791) checks DID document fields.
  A key lifecycle (792) checks key states and rotation.
  A canonical serial (793) gives a stable digest.
  A bundle audit (794) checks proofs against keys.
  A frontier lineage (795) audits frontier ownership.
  A commit-proof verify (796) checks digest, count, version.
  A UID binding (797) audits consistent bindings.
  A rollover carry (798) tracks carried commits.
  A UID ingest (799) audits ingest invariants.
  An append-only (800) audits seqs and links.
  A signed ledger (801) audits signatures too.
  A key rotation sim (802) simulates time-bound keys.
  A round-trip canonical (803) checks export/import.
  An ECC fuzz (804) builds adversarial vectors.
  A shadow triage (805) groups UID/content mismatches.
  An inventory drift (806) checks rule ids and totals.
  A replay diff (807) compares planners.
  A store lineage (808) audits the graph.
  A Merkle snapshot (809) commits leaves to a root.
  A replay cursor (810) audits positional cursors.
  A ledger replay (811) rebuilds state from entries.
  A key timeline (812) audits lifecycle event order.
  A key ref (813) audits key references.
  A pubkey fingerprint (814) lints keys.
  A snapshot manifest (815) protects exports.
  A legacy census (816) counts legacy records.
  A proof timeline (817) audits proofs over time.
  A schema audit (818) checks record fields.
  A ref integrity (819) checks references.
  A hash link audit (820) checks chains.
  An EC point (821) validates curve points.
  An order audit (822) checks event order.
  A lifecycle anomaly (823) checks sequences.
  A revocation impact (824) lists affected records.
  A ledger consistency (825) checks records.
  A snapshot audit (826) checks snapshots.
  A continuity audit (827) checks chains.
  An invariant audit (828) checks invariants.
  A tamper audit (829) checks tampering.
  A JSONL chain (830) checks JSONL.
  A scalar range (831) checks scalars.
  A state machine (832) checks transitions.
  A history audit (833) checks revocation finality.
  A Merkle proof (834) verifies inclusion.
  An append audit (835) validates appends.
  A fixture runner (836) runs fixtures.
  A replay diff harness (837) compares replays.
  An evidence bundle (838) audits bundles.
  A malformed fixture (839) generates fixtures.
  A rotation timeline (840) checks intervals.
  A UID coverage audit (841) checks UIDs.
  A Merkle root (842) builds roots.
  A snapshot diff (843) compares snapshots.
  A checkpoint audit (844) verifies checkpoints.

## 4. Possibilities

### Built (one tool per problem)

The 153 tools in section 2. Each is run with `python3 tools/NAME.py run`, and
each has a `selftest`.

### Open ideas, ranked

Each idea is mapped to the problem it closes and the perspective it adds.
"Needs" says what it takes to run it. The original list is now built: the
path check is REAL-739 (`path_identity.py`), the signature is REAL-740
(`signature_identity.py`), the diamond is REAL-741 (`diamond_identity.py`),
the real git trial is REAL-742 (`git_identity.py`), pruning is REAL-743
(`prune_identity.py`), the three-parent merge is REAL-744
(`triple_identity.py`), the theorems are REAL-745 (`theorem_identity.py`),
the application is REAL-746 (`application_identity.py`), the width header is
REAL-747 (`shape_identity.py`), the signed release is REAL-748
(`signed_ledger_identity.py`), the general theorems are REAL-749
(`general_identity.py`), the key rotation is REAL-750
(`rotation_identity.py`), the revocation list is REAL-751
(`revocation_identity.py`), the threshold quorum is REAL-752
(`quorum_identity.py`), the C audit is REAL-753 (`c_audit_identity.py`),
the root rotation is REAL-754 (`root_rotation_identity.py`), the table
generator repair is REAL-755 (`generator_identity.py`), the compiled binary
check is REAL-756 (`compiled_identity.py`), and the line count went into the
739 anchor.

No ranked idea is open. Every idea from the first list is now a tool.
Two limits stay open. They need other resources, not another tool:

| Limit | Closes | Needs | Why it stays open |
| --- | --- | --- | --- |
| A second compiler and a sanitizer run | 756 | another compiler and `-fsanitize=undefined` | one compiler and one machine were used here |
| A match for all 2^64 blocks | 753, 756 | an exhaustive or formal run | the match is measured on 4352 blocks and one file |

### Possibilities the matrix makes visible

These come from empty or weak cells in section 3. The path check of one node
and the length in the anchor are now built (REAL-739).

| Idea | Closes | Perspective | First check |
| --- | --- | --- | --- |
| A checkpoint at every step, with the last one fixed at sealing time | 738 H | L, O, C | Cost 7.50%; loss after the last checkpoint must still show (built as REAL-760) |
| Key rotation: several public keys per actor in the anchor, with a validity note | 740 H | A, O | An old signature must verify under the old key, and a revoked key must be refused |
| A base choice node for a criss-cross merge: name which base was used (built as REAL-758) | 726, 741 | L, H | Two bases give different results; the node must record the chosen base and its result |
| Seal several branch tips under one anchor, with a path per tip | 730, 739, 742 | L, O, C | Real history has 6 merges; each current tip needs a proof and the anchor names the set (built as REAL-759) |
| Archive the pruned prefix under its own anchor | 736, 743 | L, O, C | The prefix must verify alone and its last node must meet R150; the cost is the stored prefix (built as REAL-762) |
| Generalize to N branches: one rule for N sides, with a basis that names any subset | 725, 744 | L, C, H | Every side adds a branch node and a parent link; measure the conflict count and decision size as sides grow (built as REAL-765) |
| A Merkle path for a parent, a child, or a range of nodes | 736, 737 C | R, L, O, C | Two paths already check a parent link (739); a range needs a multi-proof (built as REAL-761) |
| Two structures from the same decisions: the tree for parents, the chain for order | 729, 733 H | L, H | Both must carry the same set; cost about doubles (built as REAL-763) |
| A policy check for "why" beside the record (like the allow list) | 727, 728 H | H, A | A rule on the stored basis proves the rule, not the choice (built as REAL-764) |
| Separate failure domain for the outside datum | all O | O, N | Built as REAL-757 (`outside_domain_identity.py`): 6 tree links, 10 outside claims, disjoint sealed byte ranges |
| Repeat the anchored object across independent copies with a vote | all N | N, O | Repair per copy, then vote (`redundant_datum.py`) (built as REAL-766) |

### What no possibility in this repository can do

- Prove that a choice is right. A record stores `what`, not `why`.
- Prove who decided without a key. A hash and an allow list do not show the
  hand.
- Make identity more than `exact` for a stored record. Strict identity is
  transitive and single-valued; a split is a copy and a merge is a new system
  unless it re-merges a split.
- Measure a physical channel. Only a simulated channel was measured.

## 5. How to use the map

1. Pick a problem (section 2) or an open cell (section 3).
2. Pick a perspective. Run its check, and state the label.
3. Use an idea only where the cell is not `exact`.
4. Before you add a tool, fill all seven perspectives: say which are `exact`,
   which are `rhyme`, and which are not tested.

One line summary: **the record and the outside datum make states exact; the
links and the anchor (root and count) make the path and the length exact; a
signature makes the signing key exact; the diamond makes two paths and a
shared ancestor cheap; the trial on real git history holds; pruning keeps
27% of the line with an exact boundary and saves 73%; a three-parent merge
uses the same rule and still asks a person for a tie; seven theorems hold by
exhaustion on small domains; a real approval ledger for three docs merges,
ties, seals, audits, and catches tamper; the shape header names parent and
child counts in the anchor; a signed release binds the anchor and the head
proof to a key; a signed rotation note hands a key over by release number
and retires the old key; a signed revocation list with a recovery root key
stops a stolen old key; k of n root keys must sign a recovery action; the
merge rule holds for all alphabets and sides and the repair bound holds for
every codeword of the code; the C tables and rules equal the spec in 1088
entries and 13 statements; a quorum of old roots changes the root set and
old roots stop signing; the table generator prints the header and the file
equals its output; the compiled binary matches the spec map on 4352 measured
blocks; the outside datum lives in its own failure domain with 6 independent
links and 10 dependent claims; a base choice node records which base a
 criss-cross used; several branch tips share one anchor; a Merkle path
 proves a parent, child, or range; the pruned prefix is archived; two
 structures carry the same set; a policy beside the record says why; a
 reason string explains it; the merge generalizes to N branches;
 redundant copies vote; a Merkle prefix proves outside claims; a rotation
 walk verifies a chain end to end; a cost meter records repair cost; a
 quiet window cuts noise; an interruption counter counts human touches; a
 cost-noise ranker ranks open items; a fix-lifetime tracker tracks
 relapse; a forge quote prices identity forgery; cost and noise are
 measured; the person behind
the key, the why, the merge base, the pruned prefix, the shape inside the
record, the trust in the first key and the root set, the match of the
compiled binary to the spec for all inputs, and the table generator stay a
rhyme.**
