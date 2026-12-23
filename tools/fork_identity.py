#!/usr/bin/env python3
"""Fork identity: the same tie decided twice gives two current leaves.

The assumed USRT-REAL-730 continues history_identity.py. In REAL-727 a tie
on part c (A has charlie-2, B has charlie-3) is decided by a person. Here two
people decide the same tie at the same time:

  RA  picks A (charlie-2), parents [A, B]   datum 10ff2ead...
  RB  picks B (charlie-3), parents [A, B]   datum db98cfe7...

  two heads   both resolve nodes are leaves of the tree, and both verify.
              The tree alone cannot say which decision is current.
  no merge    a union merge and a three-way merge (root ancestor) both
              refuse the conflict on c: no rule picks one of the decisions.
  head        the sealed tree stores one head datum. A head check needs the
              head to be in the tree and to be a leaf. Change the head from
              RA to RB: the check passes, and only the outside datum of the
              sealed tree catches it.
  join        a new decision node with both decisions as parents joins them.
              RA and RB stay in the tree as parents, and the tree has one
              leaf again.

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
import revoke_identity as rvi  # noqa: E402

SYS_A = ri.SYS_A
SYS_B = ri.SYS_B
REL_A = ri.REL_A
REL_B = ri.REL_B


def heads_of(nodes):
    """Return the nodes that are not a parent of any node (the leaves)."""
    parents = set()
    for n in nodes:
        parents.update(n["parent_datums"])
    return [n for n in nodes if n["datum"] not in parents]


def verify_tree(payload):
    """Check the nodes and the head datum. Return a problem list."""
    nodes = payload["nodes"]
    problems = li.verify_nodes(nodes)
    head = payload.get("head")
    datums = {n["datum"] for n in nodes}
    if head not in datums:
        problems.append("head datum not in the tree")
    elif head not in [n["datum"] for n in heads_of(nodes)]:
        problems.append("head is not a leaf")
    return problems


def seal_tree(payload):
    raw = bi.canonical(payload)
    sealed = bi.ecc.encode_bytes64_raw_len(raw)
    return sealed, bi.sha(raw), raw


def build():
    """Return (base_nodes, ra, rb, (d0, da, db))."""
    _, (d0, da, db) = rvi.build_chain()
    n0 = li.make_node("N0", "root", [], bi.COMPONENTS, bi.RELATIONS)
    na = li.make_node("NA", "split", [d0], SYS_A, REL_A)
    nb = li.make_node("NB", "split", [d0], SYS_B, REL_B)
    ra, ua = rvi.decide("RA", {"c": b"charlie-2"}, [da, db])
    rb, ub = rvi.decide("RB", {"c": b"charlie-3"}, [da, db])
    assert not ua and not ub
    return [n0, na, nb, ra, rb], (d0, da, db)


def run():
    nodes, (d0, da, db) = build()
    n0, na, nb, ra, rb = nodes
    print("root datum %s   A datum %s   B datum %s"
          % (d0[:8], da[:8], db[:8]))
    print("")

    # 1. Two people decide the same tie.
    print("fork: the same tie decided twice")
    for n in (ra, rb):
        print("  %s picks c = %-10r basis %-2s parents [A, B]   datum %s"
              % (n["id"], n["choice"]["c"], n["basis"]["c"],
                 n["datum"][:8]))
    print("  node checks: %s   both nodes are roots of their own record: %s"
          % (li.verify_nodes(nodes),
             ra["datum"] != rb["datum"]))
    leaves = heads_of(nodes)
    print("  leaves: %s (%d heads)"
          % ([n["id"] for n in leaves], len(leaves)))
    print("  the tree cannot say which leaf is current.")
    print("")

    # 2. No merge rule picks one of the two decisions.
    _, cu = li.mi.merge_components(
        {"c": b"charlie-2"}, {"c": b"charlie-3"})
    a_state = {k: (b"charlie-2" if k == "c" else bi.COMPONENTS[k])
               for k in bi.COMPONENTS}
    b_state = {k: (b"charlie-3" if k == "c" else bi.COMPONENTS[k])
               for k in bi.COMPONENTS}
    _, dc3, _ = li.three_way(a_state, b_state, bi.COMPONENTS)
    print("merge of the two decisions:")
    print("  union merge on c: conflicts %s" % cu)
    print("  three-way with the ancestor record: conflicts %s"
          % dc3)
    print("  no merge rule picks one of the two decisions.")
    print("")

    # 3. A head pointer in the sealed tree, and the outside datum.
    payload = {"nodes": nodes, "head": ra["datum"]}
    sealed, dl, raw = seal_tree(payload)
    print("head: the sealed tree names one leaf")
    print("  head RA: %d nodes, %d bytes, sealed %d bytes, datum %s"
          % (len(nodes), len(raw), len(sealed), dl[:16]))
    print("  tree check: %s" % verify_tree(payload))
    print("  record at the head: datum %s"
          % ra["datum"][:8])

    swap = copy.deepcopy(payload)
    swap["head"] = rb["datum"]
    swap_seal, swap_dl, _ = seal_tree(swap)
    print("  change the head to RB:")
    print("    tree check: %s" % verify_tree(swap))
    print("    record at the head: datum %s" % rb["datum"][:8])
    print("    sealed tree datum equals the stored outside datum: %s"
          % (swap_dl == dl))
    print("  so the head pointer names the current leaf, and the outside"
          " datum anchors it.")
    print("")

    # 4. A join node: both decisions become parents, one leaf remains.
    join, uj = rvi.decide("J", {"c": b"charlie-4"},
                          [ra["datum"], rb["datum"], da, db])
    assert not uj
    joined = nodes + [join]
    payload_j = {"nodes": joined, "head": join["datum"]}
    j_seal, j_dl, j_raw = seal_tree(payload_j)
    print("join: a new decision with both decisions as parents")
    print("  J picks c = %-10r basis %-3s datum %s   parents [RA, RB, A, B]"
          % (join["choice"]["c"], join["basis"]["c"], join["datum"][:8]))
    print("  leaves now: %s (%d head)"
          % ([n["id"] for n in heads_of(joined)], len(heads_of(joined))))
    print("  tree check: %s" % verify_tree(payload_j))
    print("  RA and RB still in the tree: %s   both are still parents: %s"
          % (all(n in joined for n in (ra, rb)),
             ra["datum"] in join["parent_datums"]
             and rb["datum"] in join["parent_datums"]))
    print("  sealed tree: %d nodes, %d bytes, sealed %d bytes, datum %s"
          % (len(joined), len(j_raw), len(j_seal), j_dl[:16]))
    print("  the sealed tree repairs a 1-bit flip: %s"
          % (bi.ecc.decode_bytes64_raw_len(bi.flip_bits(j_seal, [0]))
             == j_raw))
    print("")
    print("a tie decided twice gives two leaves, and both verify.")
    print("no merge rule chooses between them. a head pointer does.")
    print("the outside datum of the sealed tree anchors the head.")
    print("a join node with both parents keeps both decisions and one head.")
    return 0


def selftest():
    nodes, (d0, da, db) = build()
    n0, na, nb, ra, rb = nodes

    # 1. Two decisions from the same tie, both valid, two leaves.
    assert ra["datum"] == bi.sha(bi.canonical(ra["record"]))
    assert rb["datum"] == bi.sha(bi.canonical(rb["record"]))
    assert ra["datum"].startswith("10ff2ead")
    assert rb["datum"].startswith("db98cfe7")
    assert ra["datum"] != rb["datum"]
    assert ra["parent_datums"] == [da, db]
    assert rb["parent_datums"] == [da, db]
    assert li.verify_nodes(nodes) == []
    leaves = heads_of(nodes)
    assert sorted(n["id"] for n in leaves) == ["RA", "RB"]

    # 2. No merge rule picks one of the two decisions.
    _, cu = li.mi.merge_components(
        {"c": b"charlie-2"}, {"c": b"charlie-3"})
    assert cu == ["c"]
    a_state = {k: (b"charlie-2" if k == "c" else bi.COMPONENTS[k])
               for k in bi.COMPONENTS}
    b_state = {k: (b"charlie-3" if k == "c" else bi.COMPONENTS[k])
               for k in bi.COMPONENTS}
    _, dc3, _ = li.three_way(a_state, b_state, bi.COMPONENTS)
    assert dc3 == ["c"]

    # 3. The head pointer and the outside datum.
    payload = {"nodes": nodes, "head": ra["datum"]}
    sealed, dl, raw = seal_tree(payload)
    assert bi.ecc.decode_bytes64_raw_len(sealed) == raw
    assert bi.sha(raw) == dl
    assert verify_tree(payload) == []
    assert verify_tree({"nodes": nodes}) == [
        "head datum not in the tree"]
    assert verify_tree({"nodes": nodes, "head": d0}) == [
        "head is not a leaf"]
    assert verify_tree({"nodes": nodes, "head": da}) == [
        "head is not a leaf"]
    swap = copy.deepcopy(payload)
    swap["head"] = rb["datum"]
    assert verify_tree(swap) == []
    assert swap["head"] != payload["head"]
    _, swap_dl, _ = seal_tree(swap)
    assert swap_dl != dl
    assert bi.ecc.decode_bytes64_raw_len(bi.flip_bits(sealed, [0])) == raw

    # 4. The join node keeps both decisions and leaves one head.
    join, uj = rvi.decide("J", {"c": b"charlie-4"},
                          [ra["datum"], rb["datum"], da, db])
    assert not uj
    assert join["basis"] == {"c": "new"}
    joined = nodes + [join]
    payload_j = {"nodes": joined, "head": join["datum"]}
    assert verify_tree(payload_j) == []
    assert [n["id"] for n in heads_of(joined)] == ["J"]
    assert ra["datum"] in join["parent_datums"]
    assert rb["datum"] in join["parent_datums"]
    assert ra in joined and rb in joined
    j_seal, j_dl, j_raw = seal_tree(payload_j)
    assert bi.ecc.decode_bytes64_raw_len(j_seal) == j_raw
    assert bi.sha(j_raw) == j_dl
    assert bi.ecc.decode_bytes64_raw_len(bi.flip_bits(j_seal, [0])) \
        == j_raw
    assert j_dl != dl and join["datum"] not in (ra["datum"], rb["datum"])

    print("selftest PASS")
    print("  two people decide the same tie: two leaves, both verify")
    print("  both merge rules refuse the two decisions")
    print("  a head pointer names one leaf; a missing, bad, or non-leaf"
          " head is a problem")
    print("  changing the head passes the check; the outside datum catches"
          " it")
    print("  a join node keeps both decisions as parents and leaves one head")
    print("  the sealed trees repair a 1-bit flip")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
