#!/usr/bin/env python3
"""Width identity: how wide can a lineage be?

The assumed USRT-REAL-737 follows the depth question (REAL-736). That tool
built one deep line: 200 decisions in a row. This tool builds wide trees
instead: one parent with many children, and one node with many parents. It
asks what width does:

  record    a node's record does not hold its width. A parent's datum is the
            same with 0, 1 or 50 children. A child's datum is the same with
            1 or 8 parents. Width lives in the links, not in the records.
  cost      each child or parent adds a fixed number of bytes and blocks.
            The tree grows by a list, not by a square.
  cut       dropping a child leaves the parent and the other children valid.
            A child is not named by its parent, so there is no cascade.
  edit      a child can be edited without the parent noticing. Only the
            outside datum catches it. Fan-out children are unguarded by the
            parent they point at.

Commands:
  run       run the four cases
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


def make_child(i, parent_datum):
    comps = {k: v for k, v in bi.COMPONENTS.items()}
    comps["c"] = ("charlie-%d" % i).encode()
    return li.make_node("C%d" % i, "child", [parent_datum], comps, bi.RELATIONS)


def fanout_tree(width):
    """Return a list: one root plus `width` children, each pointing at root."""
    root = li.make_node("R", "root", [], bi.COMPONENTS, bi.RELATIONS)
    dr = root["datum"]
    nodes = [root]
    for i in range(1, width + 1):
        nodes.append(make_child(i, dr))
    return nodes, dr


def fanin_tree(parents_count):
    """Return (nodes, join): `parents_count` distinct parents plus one join."""
    parents = []
    for i in range(parents_count):
        comps = {k: v for k, v in bi.COMPONENTS.items()}
        comps["c"] = ("parent-%d" % i).encode()
        pn = li.make_node("P%d" % i, "parent", [], comps, bi.RELATIONS)
        parents.append(pn)
    join = li.make_node("J", "join",
                        [p["datum"] for p in parents],
                        bi.COMPONENTS, bi.RELATIONS)
    return parents + [join], join


def seal(nodes):
    raw = bi.canonical({"nodes": nodes})
    return bi.ecc.encode_bytes64_raw_len(raw), bi.sha(raw), raw


def run():
    print("fan-out: one parent, many children")
    print("width  nodes  raw     blocks  sealed  bytes/child")
    for w in (0, 1, 2, 5, 10, 50):
        nodes, dr = fanout_tree(w)
        sealed, dl, raw = seal(nodes)
        blocks = len(sealed) // 9
        per = (len(raw) - (len(seal(fanout_tree(0)[0])[2]))) / w if w else 0.0
        print("%5d  %5d  %6d  %6d  %6d  %11.1f"
              % (w, len(nodes), len(raw), blocks, len(sealed), per))
    print("")

    # 1. The parent's record does not hold its width.
    root0 = fanout_tree(0)[0][0]
    wide = fanout_tree(50)[0]
    root50 = [n for n in wide if n["id"] == "R"][0]
    print("record: parent R")
    print("  with 0 children:  datum %s" % root0["datum"][:16])
    print("  with 50 children: datum %s" % root50["datum"][:16])
    print("  the same record: %s" % (root0["datum"] == root50["datum"]))
    print("  children are not in the parent's record: %s"
          % (len(root50["parent_datums"]) == 0))
    print("")

    # 2. Drop a child: no cascade.
    cut = [n for n in wide if n["id"] != "C25"]
    probs = li.verify_nodes(cut)
    print("cut: drop one child from a 50-child tree")
    print("  problems: %d (%s)" % (len(probs), probs[0] if probs else "none"))
    print("  the parent still has 0 parent links: %s"
          % ([n for n in cut if n["id"] == "R"][0]["parent_datums"] == []))
    print("")

    # 3. Fan-in: one node, many parents.
    print("fan-in: one node, many parents")
    print("parents  nodes  raw     blocks  sealed  bytes/parent")
    base_raw = None
    for p in (1, 2, 4, 8):
        nodes, join = fanin_tree(p)
        sealed, dl, raw = seal(nodes)
        blocks = len(sealed) // 9
        print("%7d  %5d  %6d  %6d  %6d  %12.1f"
              % (p, len(nodes), len(raw), blocks, len(sealed),
                 (len(raw) - (len(seal(fanin_tree(1)[0])[2]))) / (p - 1)
                 if p > 1 else 0.0))
    print("")
    # record invariance for fan-in
    one = fanin_tree(1)[1]
    eight = fanin_tree(8)[1]
    print("record: join node")
    print("  with 1 parent:  datum %s" % one["datum"][:16])
    print("  with 8 parents: datum %s" % eight["datum"][:16])
    print("  the same record: %s" % (one["datum"] == eight["datum"]))
    print("  parents are not in the record: %s"
          % (one["record"] == eight["record"]))
    print("")

    # 4. A child can be edited without the parent noticing.
    bad = copy.deepcopy(wide)
    ci = next(k for k, n in enumerate(bad) if n["id"] == "C10")
    old = bad[ci]["datum"]
    bad[ci]["record"]["components"][0]["sha256"] = bi.sha(b"charlie-x")
    bad[ci]["datum"] = bi.sha(bi.canonical(bad[ci]["record"]))
    bad[ci]["choice"] = {"c": "charlie-x"} if "choice" in bad[ci] else None
    if bad[ci].get("choice") is None:
        del bad[ci]["choice"]
    before = li.verify_nodes(bad)
    print("edit: change C10's record, leave the parent alone")
    print("  problems with the new child: %d (%s)"
          % (len(before), before[0] if before else "none"))
    print("  the parent still verifies: %s"
          % (li.verify_nodes([n for n in bad if n["id"] == "R"]) == []))
    print("  only the outside datum catches the edit: the child's new datum is"
          " %s" % (bad[ci]["datum"][:16] != old[:16]))
    print("")

    # 5. A flip in a wide tree.
    sealed, dl, raw = seal(wide)
    ok = bi.ecc.decode_bytes64_raw_len(bi.flip_bits(sealed, [0])) == raw
    print("fault: one bit flipped in a 50-child tree")
    print("  repaired: %s   datum matches: %s"
          % (ok, bi.sha(bi.ecc.decode_bytes64_raw_len(
              bi.flip_bits(sealed, [0]))) == dl))
    print("  blocks in this tree: %d" % (len(sealed) // 9))
    print("")
    print("width does not change the record; it changes the links.")
    print("a parent does not know its children. a child is not guarded by")
    print("its parent. fan-in costs bytes per parent; fan-out costs bytes")
    print("per child. width stays a rhyme.")
    return 0


def selftest():
    # 1. Fan-out record invariance.
    for w in (0, 1, 5, 50):
        nodes, dr = fanout_tree(w)
        assert li.verify_nodes(nodes) == []
    root0 = fanout_tree(0)[0][0]
    root50 = [n for n in fanout_tree(50)[0] if n["id"] == "R"][0]
    assert root0["datum"] == root50["datum"]
    assert root0["record"] == root50["record"]
    assert root50["parent_datums"] == []

    # 2. Drop a child leaves no problem.
    wide = fanout_tree(50)[0]
    cut = [n for n in wide if n["id"] != "C25"]
    assert li.verify_nodes(cut) == []

    # 3. Fan-in record invariance.
    for p in (1, 2, 4, 8):
        nodes, join = fanin_tree(p)
        assert li.verify_nodes(nodes) == []
    one = fanin_tree(1)[1]
    eight = fanin_tree(8)[1]
    assert one["datum"] == eight["datum"]
    assert one["record"] == eight["record"]

    # 4. Cost per child is fixed.
    sizes = {}
    for w in (10, 50):
        sealed, dl, raw = seal(fanout_tree(w)[0])
        sizes[w] = len(raw)
    per = (sizes[50] - sizes[10]) / 40
    assert 1000 < per < 1100, per

    # 5. Cost per parent is fixed.
    sizes2 = {}
    for p in (2, 8):
        sealed, dl, raw = seal(fanin_tree(p)[0])
        sizes2[p] = len(raw)
    per2 = (sizes2[8] - sizes2[2]) / 6
    assert 1000 < per2 < 1100, per2

    # 6. A wide tree repairs a one-bit flip.
    wide_nodes = fanout_tree(50)[0]
    sealed, dl, raw = seal(wide_nodes)
    assert bi.ecc.decode_bytes64_raw_len(bi.flip_bits(sealed, [0])) == raw

    print("selftest PASS")
    print("  a parent's datum is the same with 0 or 50 children")
    print("  a join's datum is the same with 1 or 8 parents")
    print("  dropping a child gives no problem")
    print("  each child and each parent adds a fixed number of bytes")
    print("  a wide tree repairs a one-bit flip")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
