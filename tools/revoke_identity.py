#!/usr/bin/env python3
"""Revoke identity: a decision can be changed; the lineage keeps the old one.

The assumed USRT-REAL-728 continues resolve_identity.py. In REAL-727 a tie on
part c (A has charlie-2, B has charlie-3) is decided by a person, and the
decision is stored as a resolve node in the lineage. Here a person changes
their mind:

  R1  choose B (charlie-3): the first decision.
  R2  choose A (charlie-2): a new resolve node. It supersedes R1 and points
      at R1's datum as a parent, so the old decision stays in the tree.
  RV  revoke: choose the stored ancestor value (charlie). Its record is the
      root record again. The decision is withdrawn, not erased.

  change    the newest node's record is the current one. A direct pick of A
            gives the same record as R2: the record forgets the path.
  history   the lineage keeps the path. Dropping R1 leaves R2's parent link
            dangling. An older lineage without R2 and RV still verifies, so
            only the outside datum names the current lineage.
  reopen    a revoke with no chosen value gives no record: the conflict on c
            returns and both merge rules refuse it again.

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
import resolve_identity as ri  # noqa: E402

SYS_A = ri.SYS_A
SYS_B = ri.SYS_B
REL_A = ri.REL_A
REL_B = ri.REL_B


def basis(choice, a, b, ancestor):
    """Say where each chosen value came from: A, B, ancestor, or new."""
    out = {}
    for name in sorted(choice):
        val = choice[name]
        if a.get(name) == val:
            out[name] = "A"
        elif b.get(name) == val:
            out[name] = "B"
        elif ancestor.get(name) == val:
            out[name] = "ancestor"
        else:
            out[name] = "new"
    return out


def decide(nid, choice, parents, supersedes=None):
    """Build one decision node. Return (node, unresolved)."""
    _, node, unp = ri.make_resolution(
        SYS_A, SYS_B, bi.COMPONENTS, choice, parents,
        [REL_A, REL_B, bi.RELATIONS])
    if unresolved_ok(unp):
        return None, unp
    node["id"] = nid
    node["basis"] = basis(choice, SYS_A, SYS_B, bi.COMPONENTS)
    if supersedes is not None:
        node["supersedes"] = supersedes
    return node, []


def unresolved_ok(unp):
    return bool(unp)


def build_chain():
    """Return (nodes, [r1, r2, rv]) for root, A, B and three decisions."""
    rec0, raw0, d0 = li.recover(bi.COMPONENTS, bi.RELATIONS)
    rec_a, raw_a, da = li.recover(SYS_A, REL_A)
    rec_b, raw_b, db = li.recover(SYS_B, REL_B)
    n0 = li.make_node("N0", "root", [], bi.COMPONENTS, bi.RELATIONS)
    na = li.make_node("NA", "split", [d0], SYS_A, REL_A)
    nb = li.make_node("NB", "split", [d0], SYS_B, REL_B)
    r1, u1 = decide("R1", {"c": b"charlie-3"}, [da, db])
    assert not u1
    r2, u2 = decide("R2", {"c": b"charlie-2"},
                    [r1["datum"], da, db], supersedes=r1["datum"])
    assert not u2
    rv, u3 = decide("RV", {"c": b"charlie"},
                    [r2["datum"], da, db], supersedes=r2["datum"])
    assert not u3
    return [n0, na, nb, r1, r2, rv], (d0, da, db)


def seal_lineage(nodes):
    raw = bi.canonical({"nodes": nodes})
    sealed = bi.ecc.encode_bytes64_raw_len(raw)
    return sealed, bi.sha(raw), raw


def run():
    nodes, (d0, da, db) = build_chain()
    n0, na, nb, r1, r2, rv = nodes
    print("root datum %s   A datum %s   B datum %s"
          % (d0[:8], da[:8], db[:8]))
    print("")

    # 1. A decision, a new decision, then a revoke.
    print("decisions: a tie on c (A charlie-2 vs B charlie-3)")
    for label, n in (("R1", r1), ("R2", r2), ("RV", rv)):
        sup = n.get("supersedes", "-")
        print("  %s  choose c = %-10r basis %-8s datum %s   supersedes %s"
              % (label, n["choice"]["c"], n["basis"]["c"], n["datum"][:8],
                 "-" if sup == "-" else sup[:8]))
    print("  R2 verifies against the root, A and B records: %s / %s / %s"
          % ("ZERO" if r2["datum"] == d0 else "MISMATCH",
             "ZERO" if r2["datum"] == da else "MISMATCH",
             "ZERO" if r2["datum"] == db else "MISMATCH"))
    print("  RV record equals the root record: %s (the ancestor value returns)"
          % (rv["datum"] == d0))
    print("")

    # 2. The record forgets the path; the lineage keeps it.
    direct, _ = decide("D", {"c": b"charlie-2"}, [da, db])
    print("path: a direct pick of A against [A, B]")
    print("  direct pick datum %s   R2 datum %s   same record: %s"
          % (direct["datum"][:8], r2["datum"][:8],
             direct["datum"] == r2["datum"]))
    sealed, dl, raw = seal_lineage(nodes)
    print("lineage: %d nodes, %d bytes, sealed %d bytes, datum %s"
          % (len(nodes), len(raw), len(sealed), dl[:16]))
    print("  verify clean tree: problems %s" % li.verify_nodes(nodes))

    dropped = [n for n in nodes if n["id"] != "R1"]
    print("  drop R1 from the lineage: problems %s" % li.verify_nodes(dropped))

    old_sealed, old_dl, old_raw = seal_lineage(nodes[:4])
    print("  older lineage (root, A, B, R1 only): problems %s, datum %s"
          % (li.verify_nodes(nodes[:4]), old_dl[:16]))
    print("    its datum equals the current lineage datum: %s (the outside"
          " datum names the current one)" % (old_dl == dl))
    print("")

    # 3. A quiet edit of the first decision.
    bad = copy.deepcopy(nodes)
    bad[3]["record"]["components"][2]["sha256"] = bi.sha(b"charlie-4")
    bad[3]["datum"] = bi.sha(bi.canonical(bad[3]["record"]))
    bad[3]["choice"] = {"c": "charlie-4"}
    bad[3]["basis"] = {"c": "new"}
    print("quiet edit of R1 to charlie-4, with its datum and R2's parent link"
          " moved:")
    print("  problems with the old parent link: %s"
          % li.verify_nodes(bad))
    bad[4]["parent_datums"][0] = bad[3]["datum"]
    print("  problems with the moved parent link: %s"
          % li.verify_nodes(bad))
    bad_sealed, bad_dl, _ = seal_lineage(bad)
    print("  sealed lineage datum still equals the stored outside datum: %s"
          % (bad_dl == dl))
    print("")

    # 4. A revoke with no chosen value: the conflict returns.
    _, unp = decide("RX", {}, [r2["datum"], da, db], supersedes=r2["datum"])
    _, conflicts_3, _ = li.three_way(SYS_A, SYS_B, bi.COMPONENTS)
    print("revoke with no chosen value: unresolved %s, three-way conflicts %s"
          % (unp, conflicts_3))
    print("  the branches did not change, so the tie is still there.")
    print("")
    print("a decision can be changed: each new node points at the old datum.")
    print("the record keeps the last pick; the lineage keeps every pick.")
    print("a revoke is a pick of the ancestor value, not a deletion.")
    print("the outside datum names the current lineage; an older one still"
          " verifies.")
    return 0


def selftest():
    nodes, (d0, da, db) = build_chain()
    n0, na, nb, r1, r2, rv = nodes

    # 1. The chain: R1 picks B, R2 picks A, RV restores the ancestor value.
    assert r1["choice"] == {"c": "charlie-3"} and r1["basis"] == {"c": "B"}
    assert r1["datum"] != d0 and r1["datum"] != da and r1["datum"] != db
    assert r2["choice"] == {"c": "charlie-2"} and r2["basis"] == {"c": "A"}
    assert r2["supersedes"] == r1["datum"]
    assert r1["datum"] in r2["parent_datums"]
    assert rv["choice"] == {"c": "charlie"}
    assert rv["basis"] == {"c": "ancestor"}
    assert rv["datum"] == d0
    assert rv["supersedes"] == r2["datum"]
    assert r2["datum"] in rv["parent_datums"]
    for n in (r1, r2, rv):
        assert bi.sha(bi.canonical(n["record"])) == n["datum"]
        assert len(n["record"]["relations"]) == 6

    # 2. A direct pick gives the same record as R2; the path is lost.
    direct, _ = decide("D", {"c": b"charlie-2"}, [da, db])
    assert direct["datum"] == r2["datum"]
    assert direct["parent_datums"] == [da, db]
    assert direct["datum"] != r1["datum"]

    # 3. History: clean, dropped R1, older lineage.
    sealed, dl, raw = seal_lineage(nodes)
    assert bi.ecc.decode_bytes64_raw_len(sealed) == raw
    assert bi.sha(raw) == dl
    assert li.verify_nodes(nodes) == []
    dropped = [n for n in nodes if n["id"] != "R1"]
    probs = li.verify_nodes(dropped)
    assert len(probs) == 1 and probs[0].startswith("missing parent datum at R2")
    old_sealed, old_dl, _ = seal_lineage(nodes[:4])
    assert li.verify_nodes(nodes[:4]) == []
    assert old_dl != dl
    assert bi.ecc.decode_bytes64_raw_len(bi.flip_bits(sealed, [0])) == raw

    # 4. A quiet edit passes after the parent link moves; the datum catches it.
    bad = copy.deepcopy(nodes)
    bad[3]["record"]["components"][2]["sha256"] = bi.sha(b"charlie-4")
    bad[3]["datum"] = bi.sha(bi.canonical(bad[3]["record"]))
    bad[3]["choice"] = {"c": "charlie-4"}
    bad[3]["basis"] = {"c": "new"}
    probs = li.verify_nodes(bad)
    assert len(probs) == 1
    assert probs[0].startswith("missing parent datum at R2")
    bad[4]["parent_datums"][0] = bad[3]["datum"]
    assert li.verify_nodes(bad) == []
    _, bad_dl, _ = seal_lineage(bad)
    assert bad_dl != dl

    # 5. A revoke with no chosen value leaves the tie unresolved.
    rx, unp = decide("RX", {}, [r2["datum"], da, db], supersedes=r2["datum"])
    assert rx is None and unp == ["c"]
    _, conflicts_3, _ = li.three_way(SYS_A, SYS_B, bi.COMPONENTS)
    assert conflicts_3 == ["c"]

    print("selftest PASS")
    print("  R1 picks B, R2 picks A and supersedes R1, RV restores the"
          " ancestor value")
    print("  a direct pick of A gives the same record as R2: the record"
          " forgets the path")
    print("  dropping R1 leaves a dangling parent link at R2")
    print("  an older lineage still verifies; the outside datum names the"
          " current one")
    print("  a quiet edit and new datum leave R2's parent link dangling;"
          " after the link moves only the outside datum catches it")
    print("  a revoke with no chosen value leaves the tie unresolved")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
