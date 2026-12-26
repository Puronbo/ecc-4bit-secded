#!/usr/bin/env python3
"""Triple identity: a merge node with three parents.

The assumed USRT-REAL-744 continues the merge question (REAL-725), the tie
question (REAL-727) and the diamond (REAL-741), and follows the idea map
(rank 1): a three-way merge with three parents.

Three branches share the root ancestor N0:

  A  a=alpha, b=bravo, c=charlie-2, d=delta
  B  c=charlie-3, d=delta, e=echo, f=foxtrot
  C  c=charlie, d=delta-2, e=echo, f=foxtrot, g=golf

The rule for three sides is the same as for two:

  - all sides agree: take the value;
  - one side differs from the ancestor: take that side's value;
  - several sides differ with one same value: take that value;
  - several sides differ with two or more values: conflict, a decision.

  merge     d changes only in C, so delta-2 is taken. g exists only in C.
            c has two changed values (A: charlie-2, B: charlie-3), so the
            rule refuses: c is a conflict and a decision node picks a value.
  majority  two sides with charlie-2 still conflict when the third side has
            charlie-3. A majority is not a merge rule; a decision records
            which sides hold the picked value (basis A+C).
  parents   the record does not hold the parent count: the merge node has
            the same record datum with 1, 2 or 3 parents. Dropping a parent
            link passes the node check, and only the outside datum catches
            it. Dropping the node C leaves a missing parent datum at R3.
  edit      an edit of the merge record with its datum passes the node check
            (it is a leaf); only the outside lineage datum catches it.
  limit     the merge rule picks a value only when one value is forced. It
            never picks between two changed values, even with a majority.

Commands:
  run       run the six cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import copy
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import branching_identity as bi  # noqa: E402
import lineage_identity as li  # noqa: E402
import resolve_identity as ri  # noqa: E402

LABELS = ("A", "B", "C")
SYS_C = {"c": b"charlie", "d": b"delta-2", "e": b"echo", "f": b"foxtrot",
         "g": b"golf"}
REL_C = bi.filter_relations(bi.RELATIONS, SYS_C)


def three_side(systems, ancestor):
    """Merge with three sides and a stored ancestor.

    Return (merged, conflicts, decisions)."""
    names = set()
    for s in systems:
        names |= set(s)
    merged = {}
    conflicts = []
    decisions = {}
    for name in sorted(names):
        present = [(LABELS[i], s[name]) for i, s in enumerate(systems)
                   if name in s]
        values = {v for _side, v in present}
        if len(values) == 1:
            merged[name] = present[0][1]
            continue
        anv = ancestor.get(name)
        changed = [(side, v) for side, v in present if v != anv]
        cvals = {v for _side, v in changed}
        if len(cvals) == 1:
            merged[name] = changed[0][1]
            sides = [side for side, v in present if v == changed[0][1]]
            decisions[name] = "changed by " + "+".join(sides)
        else:
            conflicts.append(name)
    return merged, sorted(conflicts), decisions


def basis(choice, systems, ancestor):
    """Which sides hold each picked value: A, B, C, A+C, ancestor, or new."""
    out = {}
    for name in sorted(choice):
        val = choice[name]
        sides = [LABELS[i] for i, s in enumerate(systems)
                 if s.get(name) == val]
        if sides:
            out[name] = "+".join(sides)
        elif ancestor.get(name) == val:
            out[name] = "ancestor"
        else:
            out[name] = "new"
    return out


def make_triple(systems, choice, parents):
    """Build the merged record and a three-parent decision node."""
    merged, conflicts, decisions = three_side(systems, bi.COMPONENTS)
    notes = dict(decisions)
    for name in conflicts:
        if name not in choice:
            return None, None, conflicts, notes
        merged[name] = choice[name]
        notes[name] = "decided"
    rels = li.restore_relations(
        set(merged),
        [bi.filter_relations(bi.RELATIONS, s) for s in systems]
        + [bi.RELATIONS])
    node = li.make_node("R3", "merge3", parents, merged, rels)
    node["choice"] = {k: v.decode() for k, v in sorted(choice.items())}
    node["basis"] = basis(choice, systems, bi.COMPONENTS)
    return merged, node, [], notes


def build(choice=None):
    """Return (nodes, node R3, notes, datums) for root and three branches."""
    choice = choice or {"c": b"charlie-4"}
    n0 = li.make_node("N0", "root", [], bi.COMPONENTS, bi.RELATIONS)
    na = li.make_node("NA", "split", [n0["datum"]], ri.SYS_A, ri.REL_A)
    nb = li.make_node("NB", "split", [n0["datum"]], ri.SYS_B, ri.REL_B)
    nc = li.make_node("NC", "split", [n0["datum"]], SYS_C, REL_C)
    _m, r3, unp, notes = make_triple(
        [ri.SYS_A, ri.SYS_B, SYS_C], choice,
        [na["datum"], nb["datum"], nc["datum"]])
    assert unp == []
    return [n0, na, nb, nc, r3], r3, notes, (n0, na, nb, nc)


def seal_lineage(nodes):
    raw = bi.canonical({"nodes": nodes})
    sealed = bi.ecc.encode_bytes64_raw_len(raw)
    return sealed, bi.sha(raw), raw


def run():
    nodes, r3, notes, (n0, na, nb, nc) = build()
    sealed, dl, raw = seal_lineage(nodes)
    merged, conflicts, decisions = three_side(
        [ri.SYS_A, ri.SYS_B, SYS_C], bi.COMPONENTS)
    print("root N0 %s   NA %s   NB %s   NC %s"
          % (n0["datum"][:8], na["datum"][:8], nb["datum"][:8],
             nc["datum"][:8]))
    print("three branches from N0; merge node R3 has parents NA, NB, NC")
    print("  auto decisions: %s" % decisions)
    print("  conflicts: %s" % conflicts)
    print("  merged: c=%r d=%r g=%r"
          % (merged.get("c"), merged.get("d"), merged.get("g")))
    print("  node check: %s" % (li.verify_nodes(nodes) or "none"))
    print("  lineage: %d nodes, %d raw bytes, %d blocks, %d sealed,"
          " datum %s" % (len(nodes), len(raw), len(sealed) // 9,
                         len(sealed), dl[:16]))
    print("")

    # 1. The three picks for the conflict on c.
    print("picks for the conflict on c (A: charlie-2, B: charlie-3,"
          " C: charlie):")
    for label, pick in (("A", b"charlie-2"), ("B", b"charlie-3"),
                        ("new", b"charlie-4")):
        _m, node, unp, _n = make_triple(
            [ri.SYS_A, ri.SYS_B, SYS_C], {"c": pick},
            [na["datum"], nb["datum"], nc["datum"]])
        assert unp == []
        print("  pick %-3s -> c = %-10r basis %-5s datum %s"
              % (label, pick, node["basis"]["c"], node["datum"][:8]))
    print("")

    # 2. Majority: A and C agree on charlie-2; the rule still refuses.
    sys_c2 = dict(SYS_C)
    sys_c2["c"] = b"charlie-2"
    _m, conf2, dec2 = three_side([ri.SYS_A, ri.SYS_B, sys_c2],
                                 bi.COMPONENTS)
    _m2, node2, unp2, _n2 = make_triple(
        [ri.SYS_A, ri.SYS_B, sys_c2], {"c": b"charlie-2"},
        [na["datum"], nb["datum"], nc["datum"]])
    assert unp2 == []
    print("majority: C also has c = charlie-2 (two sides against one)")
    print("  rule: conflicts %s, auto decisions %s" % (conf2, dec2))
    print("  a decision picks charlie-2: basis %r, datum %s"
          % (node2["basis"]["c"], node2["datum"][:8]))
    print("  the merge never picks a majority by itself: %s"
          % (conf2 == ["c"]))
    print("")

    # 3. The record does not hold the parent count.
    one = copy.deepcopy(nodes)
    one[4]["parent_datums"] = [na["datum"]]
    two = copy.deepcopy(nodes)
    two[4]["parent_datums"] = [na["datum"], nb["datum"]]
    _s1, d_one, _r1 = seal_lineage(one)
    _s2, d_two, _r2 = seal_lineage(two)
    print("parents: R3 with 3, 2 and 1 parent")
    print("  record datum same: %s   node checks: %s / %s"
          % (one[4]["datum"] == r3["datum"] == two[4]["datum"],
             li.verify_nodes(one) or "none",
             li.verify_nodes(two) or "none"))
    print("  sealed datum differs from the 3-parent line: %s"
          % (d_one != dl and d_two != dl))
    print("  the record still holds C's change d = delta-2: %s"
          % (r3["record"]["components"][3]["sha256"]
             == bi.sha(b"delta-2")))
    print("")

    # 4. Drop the branch node C from the list.
    no_c = [n for n in nodes if n["id"] != "NC"]
    print("cut: drop node NC from the lineage")
    print("  node check: %s" % li.verify_nodes(no_c))
    print("")

    # 5. Edit the merge record and its datum.
    bad = copy.deepcopy(nodes)
    i = 4
    bad[i]["record"]["components"][2]["sha256"] = bi.sha(b"charlie-x")
    bad[i]["datum"] = bi.sha(bi.canonical(bad[i]["record"]))
    bad[i]["choice"] = {"c": "charlie-x"}
    bad[i]["basis"] = {"c": "new"}
    _s3, d_bad, _r3 = seal_lineage(bad)
    print("edit: change the merge record at R3 and set its datum")
    print("  node check: %s" % (li.verify_nodes(bad) or "none"))
    print("  stored datum %s, edited datum %s, differs: %s"
          % (dl[:16], d_bad[:16], dl != d_bad))
    print("")

    # 6. A flip in the sealed triple lineage.
    ok = bi.ecc.decode_bytes64_raw_len(bi.flip_bits(sealed, [0])) == raw
    print("fault: one bit flipped in the sealed lineage")
    print("  repaired: %s   datum matches: %s   blocks: %d"
          % (ok, bi.sha(bi.ecc.decode_bytes64_raw_len(
              bi.flip_bits(sealed, [0]))) == dl, len(sealed) // 9))
    print("")
    print("a merge node with three parents works like a two-parent merge.")
    print("one-sided changes are taken from their side; two changed values")
    print("conflict and need a decision, even when two sides agree.")
    print("the record does not hold the parent count; only the outside")
    print("datum names the three-parent shape.")
    return 0


def selftest():
    nodes, r3, notes, (n0, na, nb, nc) = build()
    assert len(nodes) == 5 and len(r3["parent_datums"]) == 3
    assert li.verify_nodes(nodes) == []
    sealed, dl, raw = seal_lineage(nodes)
    assert bi.ecc.decode_bytes64_raw_len(sealed) == raw
    assert bi.ecc.decode_bytes64_raw_len(bi.flip_bits(sealed, [0])) == raw

    # 1. Auto decisions and conflicts for three sides.
    merged, conflicts, decisions = three_side(
        [ri.SYS_A, ri.SYS_B, SYS_C], bi.COMPONENTS)
    assert decisions == {"d": "changed by C"}, decisions
    assert conflicts == ["c"]
    assert merged["d"] == b"delta-2" and merged["g"] == b"golf"
    assert merged.get("c") is None
    assert r3["basis"] == {"c": "new"} and r3["choice"] == {"c": "charlie-4"}
    assert bi.sha(bi.canonical(r3["record"])) == r3["datum"]

    # 2. Three picks give three records; basis names the side or sides.
    datums = {}
    for pick, want in ((b"charlie-2", "A"), (b"charlie-3", "B"),
                       (b"charlie-4", "new")):
        _m, node, unp, _n = make_triple(
            [ri.SYS_A, ri.SYS_B, SYS_C], {"c": pick},
            [na["datum"], nb["datum"], nc["datum"]])
        assert unp == []
        assert node["basis"]["c"] == want
        datums[pick] = node["datum"]
    assert len(set(datums.values())) == 3

    # 3. A majority is not a rule; a decision stores basis A+C.
    sys_c2 = dict(SYS_C)
    sys_c2["c"] = b"charlie-2"
    _m, conf2, _d = three_side([ri.SYS_A, ri.SYS_B, sys_c2],
                               bi.COMPONENTS)
    assert conf2 == ["c"]
    _m2, node2, unp2, _n2 = make_triple(
        [ri.SYS_A, ri.SYS_B, sys_c2], {"c": b"charlie-2"},
        [na["datum"], nb["datum"], nc["datum"]])
    assert unp2 == [] and node2["basis"]["c"] == "A+C"
    assert node2["datum"] != r3["datum"]

    # 4. The record does not hold the parent count; links can be dropped.
    one = copy.deepcopy(nodes)
    one[4]["parent_datums"] = [na["datum"]]
    assert one[4]["datum"] == r3["datum"]
    assert li.verify_nodes(one) == []
    _s, d_one, _r = seal_lineage(one)
    assert d_one != dl
    assert r3["record"]["components"][3]["sha256"] == bi.sha(b"delta-2")

    # 5. Dropping the branch node leaves a missing parent datum at R3.
    no_c = [n for n in nodes if n["id"] != "NC"]
    probs = li.verify_nodes(no_c)
    assert len(probs) == 1
    assert probs[0].startswith("missing parent datum at R3: %s"
                               % nc["datum"][:16])

    # 6. An edit of the merge record with its datum passes the node check;
    # the outside datum differs.
    bad = copy.deepcopy(nodes)
    bad[4]["record"]["components"][2]["sha256"] = bi.sha(b"charlie-x")
    bad[4]["datum"] = bi.sha(bi.canonical(bad[4]["record"]))
    bad[4]["choice"] = {"c": "charlie-x"}
    bad[4]["basis"] = {"c": "new"}
    assert li.verify_nodes(bad) == []
    _s, d_bad, _r = seal_lineage(bad)
    assert d_bad != dl

    print("selftest PASS")
    print("  a merge node with three parents verifies as a 5-node lineage")
    print("  d changes only in C and is taken; g from C is taken")
    print("  c has two changed values and conflicts with three parents")
    print("  three picks give three records; basis is A, B, or new")
    print("  two sides with the same value still conflict; basis A+C")
    print("  the record holds with 1, 2 or 3 parents; links can be dropped")
    print("  dropping NC leaves one missing parent datum at R3")
    print("  an edit of R3 with its datum passes; the lineage datum differs")
    print("  the sealed triple lineage repairs a one-bit flip")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
