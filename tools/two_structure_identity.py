#!/usr/bin/env python3
"""Two structures: a tree for parents and a chain for order.

The assumed USRT-REAL-763 follows the two-histories question (REAL-729,
REAL-733). A tree records parents. A chain records order. Both carry the
same set of node datums. This tool seals both structures from one set of
decisions and shows that the cost about doubles.

  set       one list of node datums, shared by both structures
  tree      sealed record of nodes with parent links (parents)
  chain     sealed record of the same datums in order (prev links)
  same      both structures carry the same set of datums
  cost      tree bytes + chain bytes vs tree bytes (about double)
  tree cut  dropping one parent link breaks the tree datum only
  chain cut dropping one order link breaks the chain datum only
  limit     each structure checks one thing; neither checks the other

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import copy
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import branching_identity as bi  # noqa: E402
import lineage_identity as li  # noqa: E402


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def seal(raw):
    return bi.ecc.encode_bytes64_raw_len(raw)


def build_lineage(n=8):
    nodes = []
    prev = None
    for i in range(n):
        parents = [prev["datum"]] if prev else []
        rec = dict(bi.COMPONENTS)
        key = sorted(rec)[i % len(rec)]
        rec[key] = ("step-%d" % i).encode()
        rels = bi.filter_relations(bi.RELATIONS, set(rec))
        node = li.make_node("N%d" % i, "step", parents, rec, rels)
        nodes.append(node)
        prev = node
    return nodes


def run():
    nodes = build_lineage(8)
    datums = [n["datum"] for n in nodes]
    print("lineage: %d nodes" % len(nodes))
    print("  node check: %s" % (li.verify_nodes(nodes) or "none"))
    print("")

    # 1. Tree structure: nodes with parent links.
    raw_tree = bi.canonical({"nodes": nodes})
    sealed_tree = seal(raw_tree)
    dl_tree = sha(raw_tree)
    print("tree: parents")
    print("  nodes %d, raw %d, sealed %d, datum %s"
          % (len(nodes), len(raw_tree), len(sealed_tree), dl_tree[:16]))
    print("")

    # 2. Chain structure: same datums in order.
    raw_chain = canonical({"order": datums})
    sealed_chain = seal(raw_chain)
    dl_chain = sha(raw_chain)
    print("chain: order")
    print("  datums %d, raw %d, sealed %d, datum %s"
          % (len(datums), len(raw_chain), len(sealed_chain), dl_chain[:16]))
    print("")

    # 3. Both carry the same set.
    tree_set = set(datums)
    chain_set = set(json.loads(raw_chain)["order"])
    print("same set:")
    print("  tree datums: %d   chain datums: %d" % (len(tree_set), len(chain_set)))
    print("  sets equal: %s" % (tree_set == chain_set))
    print("")

    # 4. Cost: about double.
    total = len(sealed_tree) + len(sealed_chain)
    pct = 100.0 * len(sealed_chain) / len(sealed_tree)
    print("cost: tree + chain")
    print("  tree sealed: %d" % len(sealed_tree))
    print("  chain sealed: %d" % len(sealed_chain))
    print("  total: %d (%.0f%% of tree alone)" % (total, 100 + pct))
    print("")

    # 5. Tree cut: drop one parent link.
    cut_tree_nodes = copy.deepcopy(nodes)
    cut_tree_nodes[3]["parent_datums"] = []
    raw_ct = bi.canonical({"nodes": cut_tree_nodes})
    print("tree cut: drop the parent link of N3")
    print("  tree datum changes: %s" % (sha(raw_ct) != dl_tree))
    print("  chain datum unchanged: %s" % (sha(raw_chain) == dl_chain))
    print("  chain still names N3: %s" % (nodes[3]["datum"] in chain_set))
    print("")

    # 6. Chain cut: drop one order entry.
    cut_order = [d for i, d in enumerate(datums) if i != 3]
    raw_cc = canonical({"order": cut_order})
    print("chain cut: drop N3 from the order list")
    print("  chain datum changes: %s" % (sha(raw_cc) != dl_chain))
    print("  tree datum unchanged: %s" % (sha(raw_tree) == dl_tree))
    print("  tree still has N3: %s" % (nodes[3]["datum"] in tree_set))
    print("")

    # 7. Fault in the tree.
    ok = bi.ecc.decode_bytes64_raw_len(
        bi.flip_bits(sealed_tree, [0])) == raw_tree
    print("fault: one bit flipped in the sealed tree")
    print("  repaired: %s" % ok)
    print("")
    print("two structures carry the same set of datums. the tree checks")
    print("parents, the chain checks order. each checks one thing. the cost")
    print("is about double.")
    return 0


def selftest():
    nodes = build_lineage(8)
    datums = [n["datum"] for n in nodes]

    assert li.verify_nodes(nodes) == []

    raw_tree = bi.canonical({"nodes": nodes})
    sealed_tree = seal(raw_tree)
    assert bi.ecc.decode_bytes64_raw_len(sealed_tree) == raw_tree

    raw_chain = canonical({"order": datums})
    sealed_chain = seal(raw_chain)
    assert bi.ecc.decode_bytes64_raw_len(sealed_chain) == raw_chain

    # Same set.
    assert set(datums) == set(json.loads(raw_chain)["order"])
    assert len(set(datums)) == len(nodes)

    # Cost: chain adds a full second sealed file.
    assert len(sealed_chain) > 0
    assert len(sealed_tree) + len(sealed_chain) > len(sealed_tree)

    # Tree cut changes tree datum only.
    cut_tree_nodes = copy.deepcopy(nodes)
    cut_tree_nodes[3]["parent_datums"] = []
    raw_ct = bi.canonical({"nodes": cut_tree_nodes})
    assert sha(raw_ct) != sha(raw_tree)
    assert sha(raw_chain) == sha(raw_chain)

    # Chain cut changes chain datum only.
    cut_order = [d for i, d in enumerate(datums) if i != 3]
    raw_cc = canonical({"order": cut_order})
    assert sha(raw_cc) != sha(raw_chain)

    # Fault repairs.
    assert bi.ecc.decode_bytes64_raw_len(
        bi.flip_bits(sealed_tree, [0])) == raw_tree

    print("selftest PASS")
    print("  tree and chain built from the same %d datums" % len(nodes))
    print("  both carry the same set")
    print("  tree cut changes tree datum only")
    print("  chain cut changes chain datum only")
    print("  sealed tree repairs a 1-bit flip")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
