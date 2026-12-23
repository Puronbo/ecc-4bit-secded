#!/usr/bin/env python3
"""Lineage identity: a split and merge tree needs a stored ancestor.

The assumed USRT-REAL-726 continues REAL-724 (split) and REAL-725 (merge)
into a lineage: repeated splits and merges with a record at each node.
This tool uses the six-component system from branching_identity.py.

  partition   a disjoint split (a b c and d e f) covers the whole, but the
              re-merge loses the relation c-d that crosses the boundary.
              The stored ancestor record restores it, and the merge is ZERO
              against the pre-split datum.
  divergence  a shared part c changes in one branch. A union merge refuses
              the conflict. The stored ancestor shows which side changed:
              a one-sided change resolves, and the result needs a new datum.
              If both sides change c, the merge is refused.
  lineage     a tree of nodes (id, kind, parent datums, record, datum). The
              verify step checks each record hash and each parent link.
              A changed record is caught at its node. A changed record with
              a new datum leaves a dangling parent link at the child.

Commands:
  run       run the three cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import copy
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import branching_identity as bi  # noqa: E402
import merge_identity as mi  # noqa: E402


def recover(components, relations):
    """Return (record, raw, datum) for a components and relations pair."""
    rec = bi.make_record(components, relations)
    raw = bi.canonical(rec)
    return rec, raw, bi.sha(raw)


def restore_relations(names, rel_lists):
    """Union of relations that fit in names, taken from several records."""
    out = set()
    for rels in rel_lists:
        for r in bi.filter_relations(rels, names):
            out.add((r[0], r[1]))
    return sorted(out)


def three_way(a, b, ancestor):
    """Merge with a stored ancestor: a one-sided change wins, two refuse."""
    merged = {}
    conflicts = []
    decisions = {}
    for name in sorted(set(a) | set(b) | set(ancestor)):
        in_a, in_b = name in a, name in b
        if in_a and in_b:
            if a[name] == b[name]:
                merged[name] = a[name]
            else:
                av, bv, anv = a[name], b[name], ancestor.get(name)
                if bv == anv:
                    merged[name] = av
                    decisions[name] = "A changed, take A"
                elif av == anv:
                    merged[name] = bv
                    decisions[name] = "B changed, take B"
                else:
                    conflicts.append(name)
        elif in_a:
            merged[name] = a[name]
        else:
            merged[name] = b[name]
    return merged, sorted(conflicts), decisions


def make_node(nid, kind, parent_datums, components, relations):
    rec = bi.make_record(components, relations)
    raw = bi.canonical(rec)
    return {
        "id": nid,
        "kind": kind,
        "parent_datums": list(parent_datums),
        "record": rec,
        "datum": bi.sha(raw),
    }


def verify_nodes(nodes):
    """Check every record hash and every parent link. Return a problem list."""
    problems = []
    datums = {n["datum"] for n in nodes}
    for n in nodes:
        if bi.sha(bi.canonical(n["record"])) != n["datum"]:
            problems.append("record hash mismatch at %s" % n["id"])
    for n in nodes:
        for pd in n["parent_datums"]:
            if pd not in datums:
                problems.append("missing parent datum at %s: %s"
                                % (n["id"], pd[:16]))
    return problems


def run():
    rec0, raw0, d0 = recover(bi.COMPONENTS, bi.RELATIONS)
    print("root record: %d bytes, datum %s" % (len(raw0), d0[:16]))
    print("")

    # 1. A disjoint split is a partition. The re-merge still loses a relation.
    part_c = {k: bi.COMPONENTS[k] for k in ("a", "b", "c")}
    part_d = {k: bi.COMPONENTS[k] for k in ("d", "e", "f")}
    names_c, names_d = set(part_c), set(part_d)
    is_cover = (names_c | names_d) == set(bi.COMPONENTS)
    is_partition = is_cover and not (names_c & names_d)
    merged, conflicts = mi.merge_components(part_c, part_d)
    rels_naive = mi.merge_relations(
        bi.filter_relations(bi.RELATIONS, part_c),
        bi.filter_relations(bi.RELATIONS, part_d),
        set(merged))
    _, raw_naive, d_naive = recover(merged, rels_naive)
    lost = [r for r in bi.RELATIONS if r not in rels_naive]
    rels_restored = restore_relations(set(merged), [bi.RELATIONS])
    _, raw_rest, d_rest = recover(merged, rels_restored)
    print("partition: split into %s and %s" % (sorted(names_c), sorted(names_d)))
    print("  cover: %s   disjoint: %s   partition: %s"
          % (is_cover, not (names_c & names_d), is_partition))
    print("  conflicts: %s" % conflicts)
    print("  re-merge without the ancestor: %d of %d relations, lost %s"
          % (len(rels_naive), len(bi.RELATIONS), lost))
    print("  against the pre-split datum: %s" % (
        "ZERO" if raw_naive == raw0 else "MISMATCH"))
    print("  re-merge with the ancestor relations restored: %s"
          % ("ZERO" if raw_rest == raw0 else "MISMATCH"))
    print("")

    # 2. A shared part diverges in one branch.
    sys_a = {"a": b"alpha", "b": b"bravo", "c": b"charlie-2", "d": b"delta"}
    sys_b = {"c": b"charlie", "d": b"delta", "e": b"echo", "f": b"foxtrot"}
    rel_a = bi.filter_relations(bi.RELATIONS, sys_a)
    rel_b = bi.filter_relations(bi.RELATIONS, sys_b)
    _, conflicts_u = mi.merge_components(sys_a, sys_b)
    merged_t, conflicts_t, decisions_t = three_way(
        sys_a, sys_b, bi.COMPONENTS)
    rels_t = restore_relations(set(merged_t), [rel_a, rel_b, bi.RELATIONS])
    _, raw_t, d_t = recover(merged_t, rels_t)
    silent = dict(sys_a)
    silent.update(sys_b)  # B wins on the shared name
    _, raw_s, _ = recover(
        silent, restore_relations(set(silent), [rel_a, rel_b]))
    rec_a, raw_a, _ = recover(sys_a, rel_a)
    print("divergence: shared part c, A has %r, B has %r"
          % (sys_a["c"], sys_b["c"]))
    print("  union merge refused: conflicts %s" % conflicts_u)
    print("  three-way with the ancestor: decisions %s, conflicts %s"
          % (decisions_t, conflicts_t))
    print("  merged record: c = %r, datum %s" % (merged_t["c"], d_t[:16]))
    print("  against the pre-split datum: %s (the system changed, new datum)"
          % ("ZERO" if raw_t == raw0 else "MISMATCH"))
    print("  silent B-wins merge against the pre-split datum: %s (change lost)"
          % ("ZERO" if raw_s == raw0 else "MISMATCH"))
    print("  silent B-wins merge against A's record: %s"
          % ("ZERO" if raw_s == raw_a else "MISMATCH"))

    sys_b2 = dict(sys_b)
    sys_b2["c"] = b"charlie-3"
    _, conflicts_both, _ = three_way(sys_a, sys_b2, bi.COMPONENTS)
    print("  both branches change c (%r vs %r): conflicts %s, refused"
          % (sys_a["c"], sys_b2["c"], conflicts_both))
    print("")

    # 3. A lineage of nodes: record hash and parent link checks.
    n0 = make_node("N0", "root", [], bi.COMPONENTS, bi.RELATIONS)
    n1 = make_node("N1", "split", [n0["datum"]], part_c,
                   bi.filter_relations(bi.RELATIONS, part_c))
    n2 = make_node("N2", "split", [n0["datum"]], part_d,
                   bi.filter_relations(bi.RELATIONS, part_d))
    n3 = make_node("N3", "merge", [n1["datum"], n2["datum"]], merged,
                   rels_restored)
    nodes = [n0, n1, n2, n3]
    lineage = {"nodes": nodes}
    lineage_raw = bi.canonical(lineage)
    sealed = bi.ecc.encode_bytes64_raw_len(lineage_raw)
    lineage_datum = bi.sha(lineage_raw)
    print("lineage: %d nodes, %d bytes, sealed %d bytes, datum %s"
          % (len(nodes), len(lineage_raw), len(sealed), lineage_datum[:16]))
    print("  node datums: %s"
          % ", ".join("%s %s" % (n["id"], n["datum"][:8]) for n in nodes))
    print("  merge node equals the root record: %s"
          % (n3["datum"] == n0["datum"]))
    print("  verify clean tree: problems %s" % verify_nodes(nodes))

    bad_rec = copy.deepcopy(nodes)
    bad_rec[1]["record"]["components"][2]["sha256"] = bi.sha(b"charlie-2")
    print("  tamper record at N1: problems %s" % verify_nodes(bad_rec))

    bad_link = copy.deepcopy(bad_rec)
    bad_link[1]["datum"] = bi.sha(bi.canonical(bad_link[1]["record"]))
    print("  tamper record and datum at N1: problems %s"
          % verify_nodes(bad_link))

    flipped = bi.flip_bits(sealed, [0])
    repaired = bi.ecc.decode_bytes64_raw_len(flipped) == lineage_raw
    print("  sealed lineage, 1 bit flipped: repaired %s, datum match %s"
          % (repaired, bi.sha(bi.ecc.decode_bytes64_raw_len(flipped))
             == lineage_datum))
    print("")
    print("a partition does not keep the relations that cross the split.")
    print("a stored ancestor restores them and decides a one-sided change.")
    print("each node's record is exact for its own datum; the lineage is a")
    print("decision tree of records, and identity beyond them stays a rhyme.")
    return 0


def selftest():
    rec0, raw0, d0 = recover(bi.COMPONENTS, bi.RELATIONS)

    # 1. Partition split loses the crossing relation; ancestor restores it.
    part_c = {k: bi.COMPONENTS[k] for k in ("a", "b", "c")}
    part_d = {k: bi.COMPONENTS[k] for k in ("d", "e", "f")}
    assert set(part_c) | set(part_d) == set(bi.COMPONENTS)
    assert not (set(part_c) & set(part_d))
    merged, conflicts = mi.merge_components(part_c, part_d)
    assert conflicts == []
    rels_naive = mi.merge_relations(
        bi.filter_relations(bi.RELATIONS, part_c),
        bi.filter_relations(bi.RELATIONS, part_d), set(merged))
    assert ("c", "d") not in rels_naive and len(rels_naive) == 5
    _, raw_naive, _ = recover(merged, rels_naive)
    assert raw_naive != raw0
    rels_restored = restore_relations(set(merged), [bi.RELATIONS])
    assert len(rels_restored) == 6
    _, raw_rest, _ = recover(merged, rels_restored)
    assert raw_rest == raw0

    # 2. One-sided change: three-way resolves, silent B-wins loses it.
    sys_a = {"a": b"alpha", "b": b"bravo", "c": b"charlie-2", "d": b"delta"}
    sys_b = {"c": b"charlie", "d": b"delta", "e": b"echo", "f": b"foxtrot"}
    rel_a = bi.filter_relations(bi.RELATIONS, sys_a)
    rel_b = bi.filter_relations(bi.RELATIONS, sys_b)
    _, conflicts_u = mi.merge_components(sys_a, sys_b)
    assert conflicts_u == ["c"]
    merged_t, conflicts_t, decisions_t = three_way(
        sys_a, sys_b, bi.COMPONENTS)
    assert conflicts_t == []
    assert decisions_t == {"c": "A changed, take A"}
    assert merged_t["c"] == b"charlie-2"
    _, raw_t, d_t = recover(
        merged_t, restore_relations(set(merged_t),
                                    [rel_a, rel_b, bi.RELATIONS]))
    assert raw_t != raw0 and d_t != d0
    silent = dict(sys_a)
    silent.update(sys_b)
    assert silent["c"] == b"charlie"
    _, raw_s, _ = recover(
        silent, restore_relations(set(silent), [rel_a, rel_b]))
    assert raw_s == raw0
    rec_a, raw_a, _ = recover(sys_a, rel_a)
    assert raw_s != raw_a
    sys_b2 = dict(sys_b)
    sys_b2["c"] = b"charlie-3"
    _, conflicts_both, _ = three_way(sys_a, sys_b2, bi.COMPONENTS)
    assert conflicts_both == ["c"]

    # 3. Lineage verification catches record and link tampering.
    n0 = make_node("N0", "root", [], bi.COMPONENTS, bi.RELATIONS)
    n1 = make_node("N1", "split", [n0["datum"]], part_c,
                   bi.filter_relations(bi.RELATIONS, part_c))
    n2 = make_node("N2", "split", [n0["datum"]], part_d,
                   bi.filter_relations(bi.RELATIONS, part_d))
    n3 = make_node("N3", "merge", [n1["datum"], n2["datum"]], merged,
                   rels_restored)
    nodes = [n0, n1, n2, n3]
    assert n3["datum"] == n0["datum"] == d0
    assert verify_nodes(nodes) == []
    lineage_raw = bi.canonical({"nodes": nodes})
    sealed = bi.ecc.encode_bytes64_raw_len(lineage_raw)
    assert bi.ecc.decode_bytes64_raw_len(sealed) == lineage_raw
    assert bi.ecc.decode_bytes64_raw_len(bi.flip_bits(sealed, [0])) \
        == lineage_raw

    bad_rec = copy.deepcopy(nodes)
    bad_rec[1]["record"]["components"][2]["sha256"] = bi.sha(b"charlie-2")
    probs = verify_nodes(bad_rec)
    assert probs == ["record hash mismatch at N1"]

    bad_link = copy.deepcopy(bad_rec)
    bad_link[1]["datum"] = bi.sha(bi.canonical(bad_link[1]["record"]))
    probs = verify_nodes(bad_link)
    assert len(probs) == 1 and probs[0].startswith("missing parent datum at N3")

    print("selftest PASS")
    print("  a partition split loses the crossing relation; the ancestor restores it")
    print("  a one-sided change resolves by the ancestor; both sides refuse")
    print("  a silent overwrite loses the change and matches the old datum")
    print("  the lineage catches a changed record and a dangling parent link")
    print("  the sealed lineage repairs a 1-bit flip")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
