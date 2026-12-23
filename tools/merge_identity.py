#!/usr/bin/env python3
"""Merging identity: two systems merge into a new system with a new datum.

USRT-REAL-725 asks the reverse of REAL-724: can two systems merge and keep
an identity? This tool applies the same record test to four cases, using the
six-component system from branching_identity.py:

  re-merge   the two halves of a split cover the original and agree on shared
             parts, so the merged record equals the pre-split record (ZERO)
  conflict   same part name with different bytes: the merge is refused; a
             silent overwrite matches neither input record
  union      two different systems merge into a new record; it matches
             neither input, so it needs its own datum
  copy       two identical copies merge to the same record (idempotent)

Commands:
  run       run the four cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import hashlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import branching_identity as bi  # noqa: E402


def merge_components(a, b):
    """Union by part name. Same name with different bytes is a conflict."""
    merged = dict(a)
    conflicts = []
    for name, val in b.items():
        if name in merged and merged[name] != val:
            conflicts.append(name)
        else:
            merged.setdefault(name, val)
    return merged, sorted(conflicts)


def merge_relations(rels_a, rels_b, names):
    """Union of relations that fit inside the merged system."""
    out = set()
    for r in list(rels_a) + list(rels_b):
        if r[0] in names and r[1] in names:
            out.add((r[0], r[1]))
    return sorted(out)


def check(record, datum, expected):
    sealed, _, _ = bi.seal_record(record)
    return bi.verify_record(sealed, datum, expected)[0]


def run():
    rec0 = bi.make_record(bi.COMPONENTS, bi.RELATIONS)
    sealed0, datum0, raw0 = bi.seal_record(rec0)
    print("original record: %d bytes, %d components, datum %s"
          % (len(raw0), len(bi.COMPONENTS), datum0[:16]))
    print("")

    # 1. Split, then re-merge: the two halves cover the original.
    part_a = {k: bi.COMPONENTS[k] for k in ("a", "b", "c", "d")}
    part_b = {k: bi.COMPONENTS[k] for k in ("c", "d", "e", "f")}
    rel_a = bi.filter_relations(bi.RELATIONS, part_a)
    rel_b = bi.filter_relations(bi.RELATIONS, part_b)
    merged, conflicts = merge_components(part_a, part_b)
    merged_rels = merge_relations(rel_a, rel_b, set(merged))
    rec_m = bi.make_record(merged, merged_rels)
    v_m = check(rec_m, datum0, raw0)
    print("re-merge: the two halves of the split")
    print("  parts: %s   conflicts: %s" % (sorted(merged), conflicts))
    print("  merged record equals the original record: %s"
          % (bi.canonical(rec_m) == raw0))
    print("  against the pre-split datum: %s" % v_m)
    print("")

    # 2. Name conflict: silent overwrite loses one input's record.
    sys1 = {"a": b"alpha", "b": b"bravo"}
    rels1 = [("a", "b")]
    sys2 = {"b": b"BRAVO", "e": b"echo"}
    rels2 = [("b", "e")]
    rec1 = bi.make_record(sys1, rels1)
    rec2 = bi.make_record(sys2, rels2)
    _, datum1, raw1 = bi.seal_record(rec1)
    _, datum2, raw2 = bi.seal_record(rec2)
    merged_c, conflicts_c = merge_components(sys1, sys2)
    silent = dict(sys1)
    silent.update(sys2)  # B wins on the shared name
    rec_s = bi.make_record(
        silent, merge_relations(rels1, rels2, set(silent)))
    v_s1 = check(rec_s, datum1, raw1)
    v_s2 = check(rec_s, datum2, raw2)
    print("conflict: part b differs (%r vs %r)" % (sys1["b"], sys2["b"]))
    print("  union merge refused: conflicts %s" % conflicts_c)
    print("  silent B-wins merge against input 1: %s" % v_s1)
    print("  silent B-wins merge against input 2: %s" % v_s2)
    print("")

    # 3. Union of two different systems: a new system with a new record.
    sys3 = {"g": b"golf"}
    rec3 = bi.make_record(sys3, [])
    _, datum3, raw3 = bi.seal_record(rec3)
    merged_u, conflicts_u = merge_components(bi.COMPONENTS, sys3)
    rec_u = bi.make_record(
        merged_u,
        merge_relations(bi.RELATIONS, [], set(merged_u)))
    v_u0 = check(rec_u, datum0, raw0)
    v_u3 = check(rec_u, datum3, raw3)
    _, datum_u, raw_u = bi.seal_record(rec_u)
    print("union: original (a..f) plus a second system (g)")
    print("  parts: %s   conflicts: %s" % (sorted(merged_u), conflicts_u))
    print("  contains all parts of both inputs: %s"
          % (set(merged_u) == set(bi.COMPONENTS) | set(sys3)))
    print("  against input 1 datum: %s   against input 2 datum: %s"
          % (v_u0, v_u3))
    print("  input records differ: %s" % (raw0 != raw3))
    print("  merged record needs its own datum: %s" % (datum_u[:16],))
    print("  strict identity with both inputs is impossible: the inputs")
    print("  are not identical, and strict identity is transitive.")
    print("")

    # 4. Two identical copies merge to the same record.
    merged_i, conflicts_i = merge_components(bi.COMPONENTS, bi.COMPONENTS)
    rec_i = bi.make_record(
        merged_i,
        merge_relations(bi.RELATIONS, bi.RELATIONS, set(merged_i)))
    v_i = check(rec_i, datum0, raw0)
    print("copy: merge of two identical full copies")
    print("  conflicts: %s   against the datum: %s" % (conflicts_i, v_i))
    print("")

    print("a merge is a new system unless the inputs re-cover a stored record.")
    print("the merged system needs its own datum, made after the merge and")
    print("before damage. identity beyond that record stays a rhyme.")
    return 0


def selftest():
    rec0 = bi.make_record(bi.COMPONENTS, bi.RELATIONS)
    _, datum0, raw0 = bi.seal_record(rec0)

    # 1. Re-merge of the two split halves recovers the original record.
    part_a = {k: bi.COMPONENTS[k] for k in ("a", "b", "c", "d")}
    part_b = {k: bi.COMPONENTS[k] for k in ("c", "d", "e", "f")}
    rel_a = bi.filter_relations(bi.RELATIONS, part_a)
    rel_b = bi.filter_relations(bi.RELATIONS, part_b)
    merged, conflicts = merge_components(part_a, part_b)
    assert conflicts == []
    rec_m = bi.make_record(
        merged, merge_relations(rel_a, rel_b, set(merged)))
    assert bi.canonical(rec_m) == raw0
    assert check(rec_m, datum0, raw0) == "ZERO"

    # 2. A name conflict is refused; a silent overwrite matches neither input.
    sys1 = {"a": b"alpha", "b": b"bravo"}
    rels1 = [("a", "b")]
    sys2 = {"b": b"BRAVO", "e": b"echo"}
    rels2 = [("b", "e")]
    rec1 = bi.make_record(sys1, rels1)
    rec2 = bi.make_record(sys2, rels2)
    _, datum1, raw1 = bi.seal_record(rec1)
    _, datum2, raw2 = bi.seal_record(rec2)
    _, conflicts_c = merge_components(sys1, sys2)
    assert conflicts_c == ["b"]
    silent = dict(sys1)
    silent.update(sys2)
    rec_s = bi.make_record(
        silent, merge_relations(rels1, rels2, set(silent)))
    assert check(rec_s, datum1, raw1) == "MISMATCH"
    assert check(rec_s, datum2, raw2) == "MISMATCH"

    # 3. A union of two different systems matches neither input record.
    sys3 = {"g": b"golf"}
    rec3 = bi.make_record(sys3, [])
    _, datum3, raw3 = bi.seal_record(rec3)
    merged_u, conflicts_u = merge_components(bi.COMPONENTS, sys3)
    assert conflicts_u == []
    rec_u = bi.make_record(
        merged_u, merge_relations(bi.RELATIONS, [], set(merged_u)))
    assert check(rec_u, datum0, raw0) == "MISMATCH"
    assert check(rec_u, datum3, raw3) == "MISMATCH"
    assert raw0 != raw3
    assert hashlib.sha256(bi.canonical(rec_u)).hexdigest() not in (
        datum0, datum3)

    # 4. Merging identical copies is idempotent.
    merged_i, conflicts_i = merge_components(bi.COMPONENTS, bi.COMPONENTS)
    assert conflicts_i == []
    rec_i = bi.make_record(
        merged_i, merge_relations(bi.RELATIONS, bi.RELATIONS, set(merged_i)))
    assert bi.canonical(rec_i) == raw0
    assert check(rec_i, datum0, raw0) == "ZERO"

    print("selftest PASS")
    print("  re-merging a split recovers the pre-split record (ZERO)")
    print("  a name conflict is refused; overwrite matches neither input")
    print("  a union of two systems matches neither input; needs a new datum")
    print("  merging identical copies gives the same record")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
