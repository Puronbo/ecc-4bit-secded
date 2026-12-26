#!/usr/bin/env python3
"""Diamond identity: a shared ancestor gives two paths and one stored record.

The assumed USRT-REAL-741 continues the lineage question (REAL-726) and the
two-histories question (REAL-729), and follows the idea map (rank 1). In a
diamond, two branches split from one ancestor and meet again at a join:

  N0 (root) -> NA, NB (both split nodes, both point at N0)
  J (join, parents NA and NB, picks a new value)

This tool asks what the shared ancestor does:

  shape     N0 is stored once. J reaches N0 by two paths. The record of J
            does not hold the path count; the links do.
  branch    drop one parent link of J: the record datum stays the same, the
            path count drops from 2 to 1, and every node check passes.
  cut       drop the parent N0 from NA: every node check passes, and the
            shared ancestor of NA and NB disappears without a problem.
  ancestor  drop N0 from the list: two problems, one at NA and one at NB.
  bases     a criss-cross shape has two lowest common ancestors. The shape
            does not pick one, and two bases give two different merges.
  limit     only the outside lineage datum names the full shape.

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


def seal_lineage(nodes):
    raw = bi.canonical({"nodes": nodes})
    sealed = bi.ecc.encode_bytes64_raw_len(raw)
    return sealed, bi.sha(raw), raw


def build_diamond():
    """Return [N0, NA, NB, J]: NA and NB split from N0, J joins them."""
    n0 = li.make_node("N0", "root", [], bi.COMPONENTS, bi.RELATIONS)
    na = li.make_node("NA", "split", [n0["datum"]], ri.SYS_A, ri.REL_A)
    nb = li.make_node("NB", "split", [n0["datum"]], ri.SYS_B, ri.REL_B)
    _merged, j, unp = ri.make_resolution(
        ri.SYS_A, ri.SYS_B, bi.COMPONENTS, {"c": b"charlie-4"},
        [na["datum"], nb["datum"]], [ri.REL_A, ri.REL_B, bi.RELATIONS])
    assert unp == []
    j["id"] = "J"
    return [n0, na, nb, j]


def unrolled(nodes):
    """Copy the shared ancestor once, as a plain tree would store it."""
    out = copy.deepcopy(nodes)
    extra = copy.deepcopy(out[0])
    extra["id"] = "N0b"
    out.insert(1, extra)
    return out


def parent_map(nodes):
    """Return {id: [parent ids]} for a graph with unique node datums."""
    by_datum = {n["datum"]: n["id"] for n in nodes}
    assert len(by_datum) == len(nodes), "duplicate datum in graph"
    return {n["id"]: [by_datum[d] for d in n["parent_datums"]
                       if d in by_datum]
            for n in nodes}


def ancestors(nodes, nid):
    pm = parent_map(nodes)
    seen = set()
    stack = list(pm.get(nid, []))
    while stack:
        x = stack.pop()
        if x in seen:
            continue
        seen.add(x)
        stack.extend(pm.get(x, []))
    return seen


def path_count(nodes, src, dst):
    """Number of upward paths from dst to src along parent links."""
    pm = parent_map(nodes)
    memo = {}

    def go(x):
        if x == src:
            return 1
        if x in memo:
            return memo[x]
        total = sum(go(p) for p in pm.get(x, []))
        memo[x] = total
        return total

    return go(dst)


def lowest_common(nodes, a, b):
    """Common ancestors that have no other common ancestor below them."""
    common = ancestors(nodes, a) & ancestors(nodes, b)
    out = []
    for x in common:
        if not any(x in ancestors(nodes, y) for y in common if y != x):
            out.append(x)
    return sorted(out)


def build_crisscross():
    """Return [X, A1, B1, M1, M2]: two merge nodes share two bases."""
    x = li.make_node("X", "root", [], bi.COMPONENTS, bi.RELATIONS)
    a1 = li.make_node("A1", "split", [x["datum"]], ri.SYS_A, ri.REL_A)
    b1 = li.make_node("B1", "split", [x["datum"]], ri.SYS_B, ri.REL_B)
    out = [x, a1, b1]
    for nid, pick in (("M1", b"charlie-2"), ("M2", b"charlie-3")):
        _m, node, unp = ri.make_resolution(
            ri.SYS_A, ri.SYS_B, bi.COMPONENTS, {"c": pick},
            [a1["datum"], b1["datum"]],
            [ri.REL_A, ri.REL_B, bi.RELATIONS])
        assert unp == []
        node["id"] = nid
        out.append(node)
    return out


def run():
    diamond = build_diamond()
    n0, na, nb, j = diamond
    sealed, dl, raw = seal_lineage(diamond)
    print("diamond: N0 -> NA, NB -> J")
    print("  datums: N0 %s  NA %s  NB %s  J %s"
          % (n0["datum"][:8], na["datum"][:8], nb["datum"][:8],
             j["datum"][:8]))
    print("  node check: %s   common ancestor of NA and NB: %s"
          % (li.verify_nodes(diamond) or "none",
             lowest_common(diamond, "NA", "NB") or "none"))
    print("  paths from J to N0: %d   ancestors of J: %s"
          % (path_count(diamond, "N0", "J"),
             sorted(ancestors(diamond, "J"))))
    print("  lineage: %d nodes, %d raw bytes, %d blocks, %d sealed,"
          " datum %s" % (len(diamond), len(raw), len(sealed) // 9,
                         len(sealed), dl[:16]))
    print("")

    # 1. Cost of sharing: the ancestor is stored once.
    flat = unrolled(diamond)
    f_sealed, f_dl, f_raw = seal_lineage(flat)
    print("unrolled: copy N0 once for the second path")
    print("  nodes %d, raw %d, blocks %d, sealed %d, check %s"
          % (len(flat), len(f_raw), len(f_sealed) // 9, len(f_sealed),
             li.verify_nodes(flat) or "none"))
    print("  the copy costs %d raw bytes, %d sealed bytes, %d blocks"
          % (len(f_raw) - len(raw), len(f_sealed) - len(sealed),
             (len(f_sealed) - len(sealed)) // 9))
    print("  the copy has the same datum %s: a node datum names a record,"
          " not a place" % flat[1]["datum"][:8])
    print("")

    # 2. Drop one parent link of the join: one path, same record.
    one_path = copy.deepcopy(diamond)
    one_path[3]["parent_datums"] = [na["datum"]]
    s1, d1, _r1 = seal_lineage(one_path)
    print("branch: J keeps only parent NA")
    print("  node check: %s   paths from J to N0: %d   J datum same: %s"
          % (li.verify_nodes(one_path) or "none",
             path_count(one_path, "N0", "J"),
             one_path[3]["datum"] == j["datum"]))
    print("  the record did not hold the path count: %s"
          % (one_path[3]["datum"] == j["datum"]))
    print("  lineage datum differs from the stored one: %s" % (d1 != dl))
    print("")

    # 3. Cut one branch: the shared ancestor disappears, no problem shows.
    cut_branch = copy.deepcopy(diamond)
    cut_branch[1]["parent_datums"] = []
    s2, d2, _r2 = seal_lineage(cut_branch)
    print("cut: NA no longer points at N0")
    print("  node check: %s" % (li.verify_nodes(cut_branch) or "none"))
    print("  common ancestor of NA and NB: %s"
          % (lowest_common(cut_branch, "NA", "NB") or "none"))
    print("  paths from J to N0: %d   lineage datum differs: %s"
          % (path_count(cut_branch, "N0", "J"), d2 != dl))
    print("  a diamond hides a cut of one path; only the outside datum"
          " catches it.")
    print("")

    # 4. Drop the shared ancestor: one problem on each branch.
    gone = [n for n in diamond if n["id"] != "N0"]
    probs = li.verify_nodes(gone)
    print("ancestor: drop N0 from the list")
    print("  problems (%d): %s" % (len(probs), "; ".join(probs)))
    print("  paths from J to N0: %d" % path_count(gone, "N0", "J"))
    print("")

    # 5. Criss-cross: two lowest common ancestors, two merge results.
    cross = build_crisscross()
    c_seal, c_dl, c_raw = seal_lineage(cross)
    ca = sorted(ancestors(cross, "M1") & ancestors(cross, "M2"))
    bases = lowest_common(cross, "M1", "M2")
    m1_sys, unp1 = ri.resolve(ri.SYS_A, ri.SYS_B, bi.COMPONENTS,
                              {"c": b"charlie-2"})
    m2_sys, unp2 = ri.resolve(ri.SYS_A, ri.SYS_B, bi.COMPONENTS,
                              {"c": b"charlie-3"})
    assert not unp1 and not unp2
    with_a1, conf_a, _ = li.three_way(m1_sys, m2_sys, ri.SYS_A)
    with_b1, conf_b, _ = li.three_way(m1_sys, m2_sys, ri.SYS_B)
    print("criss-cross: M1, M2 both have parents A1, B1; A1, B1 point at X")
    print("  nodes %d, raw %d, blocks %d, sealed %d, check %s"
          % (len(cross), len(c_raw), len(c_seal) // 9, len(c_seal),
             li.verify_nodes(cross) or "none"))
    print("  common ancestors of M1 and M2: %s" % ca)
    print("  lowest common ancestors: %s (%d)"
          % (bases, len(bases)))
    print("  three-way with base A1: c = %r   conflicts %s"
          % (with_a1["c"], conf_a))
    print("  three-way with base B1: c = %r   conflicts %s"
          % (with_b1["c"], conf_b))
    print("  one structure, two bases, two results: a base must be chosen.")
    print("")

    # 6. A flip in the sealed diamond.
    ok = bi.ecc.decode_bytes64_raw_len(bi.flip_bits(sealed, [0])) == raw
    print("fault: one bit flipped in the sealed diamond")
    print("  repaired: %s   datum matches: %s   blocks: %d"
          % (ok, bi.sha(bi.ecc.decode_bytes64_raw_len(
              bi.flip_bits(sealed, [0]))) == dl, len(sealed) // 9))
    print("")
    print("a shared ancestor is stored once and reached by two paths.")
    print("the record does not hold the path count. the node check passes")
    print("when one path is cut, and a criss-cross has two lowest common")
    print("ancestors that give two results. only the outside lineage datum")
    print("names the full shape.")
    return 0


def selftest():
    diamond = build_diamond()
    n0, na, nb, j = diamond
    assert li.verify_nodes(diamond) == []
    assert lowest_common(diamond, "NA", "NB") == ["N0"]
    assert ancestors(diamond, "J") == {"NA", "NB", "N0"}
    assert path_count(diamond, "N0", "J") == 2
    sealed, dl, raw = seal_lineage(diamond)
    assert bi.ecc.decode_bytes64_raw_len(sealed) == raw
    assert bi.ecc.decode_bytes64_raw_len(bi.flip_bits(sealed, [0])) == raw

    # 1. The shared ancestor is stored once; a copy costs one node.
    flat = unrolled(diamond)
    f_sealed, f_dl, f_raw = seal_lineage(flat)
    assert len(flat) == 5 and len(f_raw) > len(raw)
    assert f_dl != dl
    assert flat[1]["datum"] == n0["datum"] and flat[1]["id"] == "N0b"
    assert li.verify_nodes(flat) == []

    # 2. One parent link dropped: record unchanged, path count 1, no problem.
    one = copy.deepcopy(diamond)
    one[3]["parent_datums"] = [na["datum"]]
    assert one[3]["datum"] == j["datum"]
    assert li.verify_nodes(one) == []
    assert path_count(one, "N0", "J") == 1
    _s1, d1, _r1 = seal_lineage(one)
    assert d1 != dl

    # 3. One branch cut: the shared ancestor is gone, no problem shows.
    cut = copy.deepcopy(diamond)
    cut[1]["parent_datums"] = []
    assert li.verify_nodes(cut) == []
    assert lowest_common(cut, "NA", "NB") == []
    assert path_count(cut, "N0", "J") == 1
    _s2, d2, _r2 = seal_lineage(cut)
    assert d2 != dl

    # 4. The ancestor dropped: two problems, one at each split.
    gone = [n for n in diamond if n["id"] != "N0"]
    probs = li.verify_nodes(gone)
    assert probs == ["missing parent datum at NA: %s" % n0["datum"][:16],
                     "missing parent datum at NB: %s" % n0["datum"][:16]], probs
    assert path_count(gone, "N0", "J") == 0

    # 5. Criss-cross: two lowest common ancestors, two merge results.
    cross = build_crisscross()
    assert li.verify_nodes(cross) == []
    assert sorted(ancestors(cross, "M1") & ancestors(cross, "M2")) == \
        ["A1", "B1", "X"]
    assert lowest_common(cross, "M1", "M2") == ["A1", "B1"]
    m1_sys, u1 = ri.resolve(ri.SYS_A, ri.SYS_B, bi.COMPONENTS,
                            {"c": b"charlie-2"})
    m2_sys, u2 = ri.resolve(ri.SYS_A, ri.SYS_B, bi.COMPONENTS,
                            {"c": b"charlie-3"})
    assert not u1 and not u2
    with_a1, ca, _ = li.three_way(m1_sys, m2_sys, ri.SYS_A)
    with_b1, cb, _ = li.three_way(m1_sys, m2_sys, ri.SYS_B)
    assert ca == [] and cb == []
    assert with_a1["c"] == b"charlie-3"
    assert with_b1["c"] == b"charlie-2"
    assert with_a1 != with_b1

    print("selftest PASS")
    print("  a diamond verifies; N0 is the one shared ancestor; 2 paths")
    print("  the shared ancestor is stored once; a copy costs one node")
    print("  one dropped parent link keeps the record datum; path count 1")
    print("  a cut branch removes the shared ancestor with no problem")
    print("  dropping N0 gives two problems, one at NA and one at NB")
    print("  a criss-cross has two bases and two different merge results")
    print("  the sealed diamond repairs a one-bit flip")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
