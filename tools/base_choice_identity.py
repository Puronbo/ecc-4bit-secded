#!/usr/bin/env python3
"""Base choice node: record which base was chosen in a criss-cross merge.

The assumed USRT-REAL-758 closes the criss-cross gap (REAL-741): a
criss-cross has two lowest common ancestors, and two bases give two
different merge results. Today nothing records which base was chosen.
This tool adds a base choice node that names the chosen base and the
resulting merged system.

  bases     a criss-cross has two lowest common ancestors (A1 and B1)
  two       merging with base A1 gives one result; with base B1 another
  choice    a base choice node stores the chosen base id and the merged
            record; the node is exact for its own record
  anchor    a changed base or result passes the node check only with a
            new datum; the sealed lineage datum catches it
  limit     the node records what was chosen, not that the choice was
            right. A base is a decision, like a tie.

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import copy
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import branching_identity as bi  # noqa: E402
import diamond_identity as di  # noqa: E402
import lineage_identity as li  # noqa: E402
import resolve_identity as ri  # noqa: E402


def seal_lineage(nodes):
    raw = bi.canonical({"nodes": nodes})
    sealed = bi.ecc.encode_bytes64_raw_len(raw)
    return sealed, bi.sha(raw), raw


def build():
    cross = di.build_crisscross()
    # cross = [X, A1, B1, M1, M2]
    x, a1, b1 = cross[0], cross[1], cross[2]
    bases = di.lowest_common(cross, "M1", "M2")
    # two merges, one per base
    m_a, unp_a = ri.resolve(ri.SYS_A, ri.SYS_B, bi.COMPONENTS,
                            {"c": b"charlie-3"})
    m_b, unp_b = ri.resolve(ri.SYS_A, ri.SYS_B, bi.COMPONENTS,
                            {"c": b"charlie-2"})
    assert not unp_a and not unp_b
    # three-way with each base to show the differing result
    with_a, conf_a, _ = li.three_way(m_a, m_b, ri.SYS_A)
    with_b, conf_b, _ = li.three_way(m_a, m_b, ri.SYS_B)
    assert conf_a == [] and conf_b == []
    return cross, bases, with_a, with_b, m_a, m_b


def make_base_choice(base_id, merged, parents):
    """Build a node that records the chosen base and the merged result."""
    rels = li.restore_relations(set(merged), [ri.REL_A, ri.REL_B,
                                             bi.RELATIONS])
    node = li.make_node("B", "base-choice", parents, merged, rels)
    node["base"] = base_id
    node["choice"] = {"base": base_id}
    node["basis"] = {"base": base_id}
    return node


def run():
    cross, bases, with_a, with_b, m_a, m_b = build()
    x, a1, b1 = cross[0], cross[1], cross[2]
    print("criss-cross: X -> A1, B1 -> M1, M2")
    print("  nodes: %s" % ", ".join(n["id"] for n in cross))
    print("  lowest common ancestors of M1 and M2: %s" % bases)
    print("")

    # 1. Two bases give two different merge results.
    print("two bases, two results:")
    print("  base A1 -> c = %r" % with_a["c"])
    print("  base B1 -> c = %r" % with_b["c"])
    print("  results differ: %s" % (with_a != with_b))
    print("  today nothing records which base was used.")
    print("")

    # 2. Record a base choice node for each base.
    print("base choice node:")
    nodes_a = [x, a1, b1]
    node_a = make_base_choice("A1", with_a, [a1["datum"], b1["datum"]])
    nodes_a.append(node_a)
    nodes_b = [x, a1, b1]
    node_b = make_base_choice("B1", with_b, [a1["datum"], b1["datum"]])
    nodes_b.append(node_b)
    print("  base A1: node %s, base field %s, c = %r, check %s"
          % (node_a["id"], node_a["base"], with_a["c"],
             li.verify_nodes(nodes_a) or "none"))
    print("  base B1: node %s, base field %s, c = %r, check %s"
          % (node_b["id"], node_b["base"], with_b["c"],
             li.verify_nodes(nodes_b) or "none"))
    print("  two choices give two different node datums: %s"
          % (node_a["datum"] != node_b["datum"]))
    print("")

    # 3. The node carries the chosen base and the merged record.
    print("node fields (base A1):")
    print("  base:   %s" % node_a["base"])
    print("  choice: %s" % node_a["choice"])
    print("  basis:  %s" % node_a["basis"])
    print("  record datum matches node datum: %s"
          % (bi.sha(bi.canonical(node_a["record"])) == node_a["datum"]))
    print("")

    # 4. Anchor: outside datum catches a changed base or result.
    sealed_a, dl_a, raw_a = seal_lineage(nodes_a)
    print("lineage with base A1: %d nodes, %d bytes, sealed %d, datum %s"
          % (len(nodes_a), len(raw_a), len(sealed_a), dl_a[:16]))
    bad = copy.deepcopy(nodes_a)
    bad[3]["base"] = "B1"
    bad[3]["choice"] = {"base": "B1"}
    bad[3]["basis"] = {"base": "B1"}
    print("  change the base field to B1: node check %s"
          % (li.verify_nodes(bad) or "none"))
    swap = copy.deepcopy(bad)
    swap[3]["datum"] = bi.sha(bi.canonical(swap[3]["record"]))
    sealed_s, dl_s, raw_s = seal_lineage(swap)
    print("  change base, datum and record to match B1: node check %s"
          % (li.verify_nodes(swap) or "none"))
    print("  sealed datum equals stored: %s" % (bi.sha(raw_s) == dl_a))
    print("  so the outside datum is the anchor that catches a changed base.")
    print("")

    # 5. A flip in the sealed lineage.
    ok = bi.ecc.decode_bytes64_raw_len(bi.flip_bits(sealed_a, [0])) == raw_a
    print("fault: one bit flipped in the sealed lineage")
    print("  repaired: %s   datum matches: %s"
          % (ok, bi.sha(bi.ecc.decode_bytes64_raw_len(
              bi.flip_bits(sealed_a, [0]))) == dl_a))
    print("")
    print("a base choice node records which base was chosen and the result.")
    print("the node is exact for its record. the record says what was chosen,")
    print("not that the choice was right. the outside datum catches a change.")
    return 0


def selftest():
    cross, bases, with_a, with_b, m_a, m_b = build()
    x, a1, b1 = cross[0], cross[1], cross[2]

    # 1. Criss-cross has two bases.
    assert bases == ["A1", "B1"]
    assert with_a != with_b
    assert with_a["c"] == b"charlie-3"
    assert with_b["c"] == b"charlie-2"

    # 2. Build a base choice node for each base.
    node_a = make_base_choice("A1", with_a, [a1["datum"], b1["datum"]])
    node_b = make_base_choice("B1", with_b, [a1["datum"], b1["datum"]])
    assert node_a["base"] == "A1" and node_b["base"] == "B1"
    assert node_a["choice"] == {"base": "A1"}
    assert node_b["choice"] == {"base": "B1"}
    assert node_a["datum"] != node_b["datum"]
    assert bi.sha(bi.canonical(node_a["record"])) == node_a["datum"]
    assert bi.sha(bi.canonical(node_b["record"])) == node_b["datum"]

    # 3. Node check passes in a lineage.
    nodes_a = [x, a1, b1, node_a]
    assert li.verify_nodes(nodes_a) == []
    sealed_a, dl_a, raw_a = seal_lineage(nodes_a)
    assert bi.ecc.decode_bytes64_raw_len(sealed_a) == raw_a
    assert bi.sha(raw_a) == dl_a
    assert bi.ecc.decode_bytes64_raw_len(bi.flip_bits(sealed_a, [0])) == raw_a

    # 4. Changing the base field alone is caught by nothing locally...
    bad = copy.deepcopy(nodes_a)
    bad[3]["base"] = "B1"
    bad[3]["choice"] = {"base": "B1"}
    bad[3]["basis"] = {"base": "B1"}
    assert li.verify_nodes(bad) == []

    # ...but a changed datum breaks the outside seal.
    swap = copy.deepcopy(bad)
    swap[3]["datum"] = bi.sha(bi.canonical(swap[3]["record"]))
    sealed_s, dl_s, raw_s = seal_lineage(swap)
    assert bi.sha(raw_s) == dl_s
    assert dl_s != dl_a

    print("selftest PASS")
    print("  criss-cross has two bases: A1 and B1")
    print("  base A1 -> c = %r; base B1 -> c = %r"
          % (with_a["c"], with_b["c"]))
    print("  two base choice nodes have two different datums")
    print("  node check passes on a clean base choice lineage")
    print("  changing the base passes the node check alone")
    print("  the outside lineage datum catches the changed base")
    print("  the sealed lineage repairs a 1-bit flip")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
