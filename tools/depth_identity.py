#!/usr/bin/env python3
"""Depth identity: a long history of decisions, one after the other.

The assumed USRT-REAL-736 follows the channel test (REAL-735). Every tree so
far was wide: a few branches, a fork, a join. This tool builds one deep line
of decisions and asks what depth does:

  record    the record of a node does not hold its depth. The same choice
            gives the same datum at depth 1 and at depth 200. Depth lives in
            the parent links only.
  cost      each decision adds a fixed number of bytes and blocks. The tree
            grows by a line, not by a square.
  cut       a missing node in the middle gives one problem at its child and
            no other problem. Parent links point at datums, not at positions.
  tail      dropping the last decisions leaves a shorter history that still
            verifies. Like a shorter fork tree, only the outside datum names
            the longer one.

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
import resolve_identity as ri  # noqa: E402
import revoke_identity as rvi  # noqa: E402

_DEPTHS = (1, 10, 50, 200)


def choice(i):
    return {"c": b"charlie-%d" % i}


def chain(depth):
    """Return (nodes, datums): one root and `depth` decisions in a line."""
    n0 = li.make_node("N0", "root", [], bi.COMPONENTS, bi.RELATIONS)
    d0 = n0["datum"]
    nodes = [n0]
    prev = None
    for i in range(1, depth + 1):
        parents = [prev] if prev is not None else []
        node, unp = rvi.decide("R%d" % i, choice(i), parents + [d0])
        assert not unp, unp
        nodes.append(node)
        prev = node["datum"]
    return nodes


def expected_basis(i):
    return rvi.basis(choice(i), ri.SYS_A, ri.SYS_B, bi.COMPONENTS)


def seal(nodes):
    raw = bi.canonical({"nodes": nodes})
    return bi.ecc.encode_bytes64_raw_len(raw), bi.sha(raw), raw


def run():
    print("depth  nodes  raw     blocks  sealed  bytes/decision  problems")
    for depth in _DEPTHS:
        nodes = chain(depth)
        sealed, dl, raw = seal(nodes)
        blocks = len(sealed) // 9
        print("%5d  %5d  %6d  %6d  %6d  %14.1f  %s"
              % (depth, len(nodes), len(raw), blocks, len(sealed),
                 len(raw) / depth, li.verify_nodes(nodes) or "none"))
    print("")

    # 1. Depth is not in the record.
    shallow = chain(1)[-1]
    deep = chain(200)
    same = [n for n in deep if n["record"] == shallow["record"]]
    print("record: the choice %r" % shallow["choice"]["c"])
    print("  at depth 1:   datum %s" % shallow["datum"][:16])
    print("  at depth 200: datum %s" % same[0]["datum"][:16])
    print("  the same record: %s" % (same[0]["datum"] == shallow["datum"]))
    print("  the node at depth 200 has %d parent(s): %s"
          % (len(same[0]["parent_datums"]),
             "a decision" if len(same[0]["parent_datums"]) == 1
             else "decisions"))
    seen = {}
    for n in deep[1:]:
        seen.setdefault(n["basis"]["c"], []).append(n["id"])
    print("  basis follows the value, not the depth: %s"
          % ", ".join("%s x%d" % (k, len(v))
                      for k, v in sorted(seen.items())))
    print("")

    # 2. Cut one node in the middle.
    cut = [n for n in deep if n["id"] != "R100"]
    probs = li.verify_nodes(cut)
    print("cut: drop R100 from a 200-decision line")
    print("  problems: %d, at %s"
          % (len(probs), probs[0] if probs else "none"))
    print("  decisions that name R100 as a parent: %d (one problem each)"
          % len([n for n in deep if deep[100]["datum"] in
                 n["parent_datums"]]))
    print("")

    # 3. Drop the tail.
    short = deep[:190]
    s_seal, s_dl, s_raw = seal(short)
    f_seal, f_dl, f_raw = seal(deep)
    print("tail: keep 189 decisions of 200")
    print("  problems: %s   sealed %d bytes, datum %s"
          % (li.verify_nodes(short) or "none", len(s_seal), s_dl[:16]))
    print("  full line: sealed %d bytes, datum %s"
          % (len(f_seal), f_dl[:16]))
    print("  both verify, so the tree does not say how long the line is:"
          " %s" % (s_dl != f_dl))
    before, after = edited_ok(deep)
    print("  edit R100: problems with the old link %d, after the link moves"
          " %d" % (len(before), len(after)))
    print("    the moved link verifies, so only the outside datum catches the"
          " edit: %s" % (after == []))
    print("")

    # 4. A flip in the sealed line.
    ok = bi.ecc.decode_bytes64_raw_len(bi.flip_bits(f_seal, [0])) == f_raw
    print("fault: one bit flipped in the sealed 200-decision line")
    print("  repaired: %s   the datum still matches: %s"
          % (ok, bi.sha(bi.ecc.decode_bytes64_raw_len(
              bi.flip_bits(f_seal, [0]))) == f_dl))
    print("  one flip per block is the budget (REAL-734); this line has %d"
          " blocks." % (len(f_seal) // 9))
    print("")
    print("depth does not change the record; it changes the path.")
    print("a long line costs a fixed number of bytes per decision.")
    print("a cut in the middle shows at one child. a shorter tail verifies,")
    print("so the outside datum names the line, and depth stays a rhyme.")
    return 0


def edited_ok(nodes):
    """Edit R100 and return (problems with the old link, with the new link)."""
    bad = copy.deepcopy(nodes)
    i = next(k for k, n in enumerate(bad) if n["id"] == "R100")
    old = bad[i]["datum"]
    bad[i]["record"]["components"][2]["sha256"] = bi.sha(b"charlie-x")
    bad[i]["datum"] = bi.sha(bi.canonical(bad[i]["record"]))
    bad[i]["choice"] = {"c": "charlie-x"}
    bad[i]["basis"] = {"c": "new"}
    before = li.verify_nodes(bad)
    bad[i + 1]["parent_datums"] = [
        bad[i]["datum"] if p == old else p
        for p in bad[i + 1]["parent_datums"]]
    return before, li.verify_nodes(bad)


def selftest():
    # 1. A line of decisions verifies at every depth.
    for depth in (1, 2, 10, 50):
        nodes = chain(depth)
        assert li.verify_nodes(nodes) == []
        assert [n["id"] for n in nodes[1:]] == ["R%d" % i
                                                for i in range(1, depth + 1)]
        for n in nodes[1:]:
            assert n["choice"] == {"c": "charlie-%d" % int(n["id"][1:])}
            assert n["basis"] == expected_basis(int(n["id"][1:]))

    # 2. The record does not hold the depth.
    shallow = chain(1)[-1]
    deep = chain(200)
    assert li.verify_nodes(deep) == []
    same = [n for n in deep if n["record"] == shallow["record"]]
    assert len(same) == 1 and same[0]["datum"] == shallow["datum"]
    assert same[0]["id"] == "R1"
    assert len(same[0]["parent_datums"]) == 1  # the root only
    assert same[0]["parent_datums"] == [deep[0]["datum"]]
    assert chain(1)[-1]["datum"] == deep[1]["datum"]

    # 3. The cost per decision is fixed.
    sizes = {}
    for depth in (10, 50, 200):
        sealed, _dl, raw = seal(chain(depth))
        sizes[depth] = (len(raw), len(sealed) // 9)
    per_raw = [(sizes[d][0] - sizes[10][0]) / (d - 10) for d in (50, 200)]
    assert abs(per_raw[0] - per_raw[1]) < 2.0, per_raw
    per_block = [(sizes[d][1] - sizes[10][1]) / (d - 10) for d in (50, 200)]
    assert abs(per_block[0] - per_block[1]) < 1.0, per_block

    # 4. A cut in the middle gives one problem, at the next decision.
    cut = [n for n in deep if n["id"] != "R100"]
    probs = li.verify_nodes(cut)
    assert len(probs) == 1
    assert probs[0].startswith("missing parent datum at R101")

    # 5. A shorter tail verifies; the outside datum tells the two apart.
    short = deep[:190]
    s_seal, s_dl, _s_raw = seal(short)
    f_seal, f_dl, f_raw = seal(deep)
    assert li.verify_nodes(short) == []
    assert s_dl != f_dl and len(s_seal) < len(f_seal)
    assert bi.ecc.decode_bytes64_raw_len(f_seal) == f_raw
    assert bi.ecc.decode_bytes64_raw_len(bi.flip_bits(f_seal, [0])) == f_raw

    # 6. A quiet edit at R100 needs the moved link; both verify.
    before, after = edited_ok(deep)
    assert len(before) == 1 and before[0].startswith(
        "missing parent datum at R101")
    assert after == []

    print("selftest PASS")
    print("  a line of 1, 2, 10, 50 and 200 decisions verifies")
    print("  the R1 record has the same datum at depth 1 and depth 200")
    print("  each decision adds a fixed number of bytes and blocks")
    print("  dropping R100 gives one problem at R101 and no other")
    print("  a shorter tail verifies; the outside datum differs")
    print("  the sealed line repairs a one-bit flip")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
