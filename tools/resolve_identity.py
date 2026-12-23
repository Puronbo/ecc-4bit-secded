#!/usr/bin/env python3
"""Resolve identity: a tie is a decision, stored as a node in the lineage.

The assumed USRT-REAL-727 continues lineage_identity.py. In REAL-726 a
shared part changed in one branch and the stored ancestor resolved it. Here
both branches change the same part:

  A has c = charlie-2, B has c = charlie-3.

No record can choose between them: a union merge refuses the conflict, and
a three-way merge with the ancestor also refuses it. A person must decide.
The decision is stored as a resolution node in the lineage:

  - the two parent datums (A and B);
  - the chosen bytes for the conflicting part;
  - the basis: which side the chosen bytes came from, or "new";
  - the record of the merged system after the choice.

The node is exact for its own record. The record says what was chosen.
It cannot say that the choice was correct.

  tie           three-way refuses the conflict: the tie is a decision
  choice        a pick from A, from B, or a new value: three allowed picks
  anchor        verify catches a changed record at the node; a changed
                record with a new datum and choice passes the node check,
                so the sealed lineage needs its own outside datum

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
import lineage_identity as li  # noqa: E402

SYS_A = {"a": b"alpha", "b": b"bravo", "c": b"charlie-2", "d": b"delta"}
SYS_B = {"c": b"charlie-3", "d": b"delta", "e": b"echo", "f": b"foxtrot"}
REL_A = bi.filter_relations(bi.RELATIONS, SYS_A)
REL_B = bi.filter_relations(bi.RELATIONS, SYS_B)


def resolve(a, b, ancestor, choice):
    """Merge with one choice per conflicting name. Return (merged, unresolved)."""
    merged, conflicts, _ = li.three_way(a, b, ancestor)
    for name in conflicts:
        if name in choice:
            merged[name] = choice[name]
    return merged, [n for n in conflicts if n not in choice]


def basis_of(choice, a, b):
    """Say where each chosen value came from: A, B, or new."""
    out = {}
    for name in sorted(choice):
        val = choice[name]
        if a.get(name) == val:
            out[name] = "A"
        elif b.get(name) == val:
            out[name] = "B"
        else:
            out[name] = "new"
    return out


def make_resolution(a, b, ancestor, choice, parents, rel_sources):
    """Build the merged system and a resolution node for it."""
    merged, unresolved = resolve(a, b, ancestor, choice)
    if unresolved:
        return None, None, unresolved
    rels = li.restore_relations(set(merged), rel_sources)
    node = li.make_node("R", "resolve", parents, merged, rels)
    node["choice"] = {k: v.decode() for k, v in sorted(choice.items())}
    node["basis"] = basis_of(choice, a, b)
    return merged, node, []


def seal_lineage(nodes):
    raw = bi.canonical({"nodes": nodes})
    sealed = bi.ecc.encode_bytes64_raw_len(raw)
    return sealed, bi.sha(raw), raw


def run():
    rec0, raw0, d0 = li.recover(bi.COMPONENTS, bi.RELATIONS)
    rec_a, raw_a, da = li.recover(SYS_A, REL_A)
    rec_b, raw_b, db = li.recover(SYS_B, REL_B)
    print("root datum %s   A datum %s   B datum %s"
          % (d0[:8], da[:8], db[:8]))
    print("")

    # 1. A tie: union merge and three-way merge both refuse.
    _, conflicts_u = li.mi.merge_components(SYS_A, SYS_B)
    _, conflicts_3, _ = li.three_way(SYS_A, SYS_B, bi.COMPONENTS)
    _, unresolved = resolve(SYS_A, SYS_B, bi.COMPONENTS, {})
    print("tie: A has c = %r, B has c = %r" % (SYS_A["c"], SYS_B["c"]))
    print("  union merge: conflicts %s" % conflicts_u)
    print("  three-way with the ancestor: conflicts %s" % conflicts_3)
    print("  no choice given: unresolved %s" % unresolved)
    print("  no record can pick a value: the tie is a decision from outside.")
    print("")

    # 2. Three allowed picks: A's value, B's value, or a new value.
    picks = {
        "A": {"c": b"charlie-2"},
        "B": {"c": b"charlie-3"},
        "new": {"c": b"charlie-4"},
    }
    print("choice: three allowed picks")
    datums = {}
    for label, choice in picks.items():
        _, node, unp = make_resolution(
            SYS_A, SYS_B, bi.COMPONENTS, choice, [da, db],
            [REL_A, REL_B, bi.RELATIONS])
        assert unp == []
        datums[label] = node["datum"]
        own = bi.sha(bi.canonical(node["record"]))
        print("  pick %-3s -> c = %-10r basis %-5s datum %s   own check %s"
              % (label, choice["c"], node["basis"]["c"], node["datum"][:8],
                 "ZERO" if own == node["datum"] else "MISMATCH"))
    print("  three picks give three different records: %s"
          % (len(set(datums.values())) == 3))
    print("")

    # 3. Anchor: the node check and the outside lineage datum.
    _, node_b, _ = make_resolution(
        SYS_A, SYS_B, bi.COMPONENTS, {"c": b"charlie-3"}, [da, db],
        [REL_A, REL_B, bi.RELATIONS])
    n0 = li.make_node("N0", "root", [], bi.COMPONENTS, bi.RELATIONS)
    na = li.make_node("NA", "split", [d0], SYS_A, REL_A)
    nb = li.make_node("NB", "split", [d0], SYS_B, REL_B)
    nodes = [n0, na, nb, node_b]
    sealed, dl, raw = seal_lineage(nodes)
    print("lineage: %d nodes (root, A, B, resolve), %d bytes, sealed %d bytes,"
          " datum %s" % (len(nodes), len(raw), len(sealed), dl[:16]))
    print("  resolve against A datum: %s   against B datum: %s"
          % ("ZERO" if node_b["datum"] == da else "MISMATCH",
             "ZERO" if node_b["datum"] == db else "MISMATCH"))
    print("  resolve against root datum: %s"
          % ("ZERO" if node_b["datum"] == d0 else "MISMATCH"))
    print("  verify clean tree: problems %s" % li.verify_nodes(nodes))

    bad = copy.deepcopy(nodes)
    bad[3]["record"]["components"][2]["sha256"] = bi.sha(b"charlie-2")
    print("  change resolve record only (c -> charlie-2): problems %s"
          % li.verify_nodes(bad))

    swap = copy.deepcopy(bad)
    swap[3]["datum"] = bi.sha(bi.canonical(swap[3]["record"]))
    swap[3]["choice"] = {"c": "charlie-2"}
    swap[3]["basis"] = {"c": "A"}
    sealed_s, dl_s, raw_s = seal_lineage(swap)
    decoded = bi.ecc.decode_bytes64_raw_len(sealed_s)
    print("  change record, datum, choice and basis to charlie-2 / A:")
    print("    node and parent checks: problems %s" % li.verify_nodes(swap))
    print("    sealed lineage datum equals the stored sidecar datum: %s"
          % (bi.sha(decoded) == dl))
    print("    so the outside datum is the anchor that catches a changed"
          " decision.")
    print("")
    print("a tie is a decision. the resolver can pick A, B, or a new value.")
    print("each pick gives one exact record for the chosen bytes.")
    print("the record says what was chosen. it cannot say the choice was right.")
    return 0


def selftest():
    rec0, raw0, d0 = li.recover(bi.COMPONENTS, bi.RELATIONS)
    rec_a, raw_a, da = li.recover(SYS_A, REL_A)
    rec_b, raw_b, db = li.recover(SYS_B, REL_B)

    # 1. The tie is refused by both merge rules without a choice.
    _, conflicts_u = li.mi.merge_components(SYS_A, SYS_B)
    assert conflicts_u == ["c"]
    _, conflicts_3, decisions_3 = li.three_way(SYS_A, SYS_B, bi.COMPONENTS)
    assert conflicts_3 == ["c"] and decisions_3 == {}
    incoming = copy.deepcopy(SYS_A)
    incoming.update(SYS_B)
    assert incoming["c"] == b"charlie-3"
    _, unresolved = resolve(SYS_A, SYS_B, bi.COMPONENTS, {})
    assert unresolved == ["c"]

    # 2. Three picks are allowed; each gives one exact record.
    picks = {
        "A": ({"c": b"charlie-2"}, b"charlie-2"),
        "B": ({"c": b"charlie-3"}, b"charlie-3"),
        "new": ({"c": b"charlie-4"}, b"charlie-4"),
    }
    got = {}
    for label, (choice, value) in picks.items():
        merged, node, unp = make_resolution(
            SYS_A, SYS_B, bi.COMPONENTS, choice, [da, db],
            [REL_A, REL_B, bi.RELATIONS])
        assert unp == [] and merged["c"] == value
        assert node["basis"] == {"c": label}
        assert node["choice"] == {"c": value.decode()}
        assert set(merged) == set(bi.COMPONENTS)
        assert len(node["record"]["relations"]) == 6
        assert bi.sha(bi.canonical(node["record"])) == node["datum"]
        assert node["datum"] not in (d0, da, db)
        got[label] = node["datum"]
    assert len(set(got.values())) == 3

    # 3. Node check, parent links, and the outside lineage datum.
    _, node_b, _ = make_resolution(
        SYS_A, SYS_B, bi.COMPONENTS, {"c": b"charlie-3"}, [da, db],
        [REL_A, REL_B, bi.RELATIONS])
    n0 = li.make_node("N0", "root", [], bi.COMPONENTS, bi.RELATIONS)
    na = li.make_node("NA", "split", [d0], SYS_A, REL_A)
    nb = li.make_node("NB", "split", [d0], SYS_B, REL_B)
    nodes = [n0, na, nb, node_b]
    sealed, dl, raw = seal_lineage(nodes)
    assert bi.ecc.decode_bytes64_raw_len(sealed) == raw
    assert bi.sha(raw) == dl
    assert li.verify_nodes(nodes) == []
    assert bi.ecc.decode_bytes64_raw_len(bi.flip_bits(sealed, [0])) == raw

    bad = copy.deepcopy(nodes)
    bad[3]["record"]["components"][2]["sha256"] = bi.sha(b"charlie-2")
    assert li.verify_nodes(bad) == ["record hash mismatch at R"]

    swap = copy.deepcopy(bad)
    swap[3]["datum"] = bi.sha(bi.canonical(swap[3]["record"]))
    swap[3]["choice"] = {"c": "charlie-2"}
    swap[3]["basis"] = {"c": "A"}
    assert li.verify_nodes(swap) == []
    sealed_s, dl_s, _ = seal_lineage(swap)
    decoded = bi.ecc.decode_bytes64_raw_len(sealed_s)
    assert bi.sha(decoded) == dl_s and dl_s != dl
    assert bi.sha(decoded) != dl

    print("selftest PASS")
    print("  both merge rules refuse a tie; a choice is needed")
    print("  picks from A, B, and a new value each give one exact record")
    print("  the node check catches a changed record")
    print("  a changed record with a new datum and choice passes the node")
    print("  check, but the outside lineage datum no longer matches")
    print("  the sealed lineage repairs a 1-bit flip")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
