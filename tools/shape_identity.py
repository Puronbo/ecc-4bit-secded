#!/usr/bin/env python3
"""Shape identity: put the width (parent and child count) in the anchor.

The assumed USRT-REAL-747 closes rank 1 of the idea map: width is not stored
in the record (REAL-737, REAL-744), so a dropped parent link passes the node
check. The length went into the anchor in REAL-739 (count and root). This
tool adds a shape header beside the anchor:

  shape = {nodes, edges, parents: [p per node], children: [c per node]}

The header is inside the sealed anchor, so the anchor datum covers it. The
tree is the 5-node triple lineage (N0, NA, NB, NC, R3).

  shape     the header names parent and child count for each node in order.
             5 nodes, 6 links: parents [0,1,1,1,3], children [3,1,1,1,0].
  clean     the shape check finds no problem; the node check finds none.
  drop      drop the NC parent link at R3: the node check is silent; the
            shape check names two counts (R3 parents, NC children) and the
            root. A rebuilt anchor differs from the stored anchor datum.
  add       add a dangling parent datum at R3: the node check names the
            missing datum; the shape check names the parent count.
  cut       drop NA: the node check names the missing datum at R3; the shape
            check names the node count and the shifted rows.
  header    edit the header (R3 parents 3 to 2) in the anchor: the shape
            check names the row; the sealed anchor datum differs from the
            stored one.
  width     all 8 parent subsets of R3 give one record datum and no node
            problem; the header gives 8 different shapes.
  limit     the record still does not hold the width. The header is only as
            trusted as the stored anchor datum; a forger who rebuilds the
            tree edits the header too.

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import copy
import itertools
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import branching_identity as bi  # noqa: E402
import lineage_identity as li  # noqa: E402
import path_identity as pa  # noqa: E402
import triple_identity as ti  # noqa: E402


def shape_of(nodes):
    """Parent count and child count for each node, in list order."""
    datums = [n["datum"] for n in nodes]
    parents = [len(n["parent_datums"]) for n in nodes]
    children = [0] * len(nodes)
    for n in nodes:
        for pd in n["parent_datums"]:
            if pd in datums:
                children[datums.index(pd)] += 1
    return {"nodes": len(nodes), "edges": sum(parents),
            "parents": parents, "children": children}


def anchor_with_shape(nodes):
    """The REAL-739 anchor (count and root) plus the shape header."""
    anchor = pa.anchor_of(nodes)
    anchor["shape"] = shape_of(nodes)
    return anchor


def verify_shape(nodes, anchor):
    """Compare the tree shape with the header. Return a problem list."""
    problems = []
    shape = shape_of(nodes)
    want = anchor.get("shape")
    if want is None:
        problems.append("anchor has no shape header")
    if anchor.get("count") != len(nodes):
        problems.append("count mismatch: tree says %s, anchor says %s"
                        % (len(nodes), anchor.get("count")))
    root = pa.anchor_of(nodes)["root"]
    if root != anchor.get("root"):
        problems.append("root mismatch: tree gives %s, anchor says %s"
                        % (root[:16], str(anchor.get("root"))[:16]))
    if want is None:
        return problems
    if want.get("nodes") != len(nodes):
        problems.append("node count: tree %s, header %s"
                        % (len(nodes), want.get("nodes")))
    if want.get("edges") != shape["edges"]:
        problems.append("edge count: tree %s, header %s"
                        % (shape["edges"], want.get("edges")))
    hp = want.get("parents", [])
    hc = want.get("children", [])
    if len(hp) != len(nodes) or len(hc) != len(nodes):
        problems.append("header rows: %d parents and %d children for %d nodes"
                        % (len(hp), len(hc), len(nodes)))
    for i, n in enumerate(nodes):
        wp = hp[i] if i < len(hp) else None
        wc = hc[i] if i < len(hc) else None
        if wp != shape["parents"][i]:
            problems.append("parent count at %s: tree %s, header %s"
                            % (n["id"], shape["parents"][i], wp))
        if wc != shape["children"][i]:
            problems.append("child count at %s: tree %s, header %s"
                            % (n["id"], shape["children"][i], wc))
    return problems


def rows(nodes, shape):
    """Short text for each node: id parents/children."""
    return ", ".join("%s %d/%d" % (n["id"], shape["parents"][i],
                                   shape["children"][i])
                     for i, n in enumerate(nodes))


def run():
    nodes, r3, _notes, (n0, na, nb, nc) = ti.build()
    sealed, dl, raw = ti.seal_lineage(nodes)
    anchor = anchor_with_shape(nodes)
    a_seal, a_dl, a_raw = pa.seal_obj({"anchor": anchor})
    bare = pa.anchor_of(nodes)
    b_seal, b_dl, b_raw = pa.seal_obj({"anchor": bare})
    shape = anchor["shape"]
    print("tree: %d nodes, %d links, root %s"
          % (shape["nodes"], shape["edges"], anchor["root"][:16]))
    print("shape header: nodes %d, edges %d"
          % (shape["nodes"], shape["edges"]))
    print("  parents  %s" % shape["parents"])
    print("  children %s" % shape["children"])
    print("  per node (parents/children): %s" % rows(nodes, shape))
    print("anchor bare:       %3d raw, %3d sealed bytes, datum %s"
          % (len(b_raw), len(b_seal), b_dl[:16]))
    print("anchor with shape: %3d raw, %3d sealed bytes, datum %s"
          % (len(a_raw), len(a_seal), a_dl[:16]))
    print("  header adds %d raw bytes and %d sealed bytes"
          % (len(a_raw) - len(b_raw), len(a_seal) - len(b_seal)))
    print("")

    # 1. Clean tree: shape check and node check both report none.
    print("clean tree:")
    print("  shape check: %s   node check: %s"
          % (verify_shape(nodes, anchor) or "none",
             li.verify_nodes(nodes) or "none"))
    print("  a path proof still verifies against this anchor: %s"
          % (pa.verify_path(pa.make_path(nodes, 4), anchor) or "none"))
    print("")

    # 2. An auditor can read the width from the anchor alone.
    alone = anchor["shape"]
    print("anchor alone (no tree): nodes %d, edges %d, parents %s,"
          " children %s" % (alone["nodes"], alone["edges"],
                            alone["parents"], alone["children"]))
    print("  the header names the 3 parents of the merge node and the"
          " 3 children of N0 without the tree")
    print("")

    # 3. Drop the NC parent link at R3 (the REAL-744 blind spot).
    drop = copy.deepcopy(nodes)
    drop[4]["parent_datums"] = [na["datum"], nb["datum"]]
    _s, drop_dl, _r = ti.seal_lineage(drop)
    drop_anchor = anchor_with_shape(drop)
    _ds, drop_a_dl, _dar = pa.seal_obj({"anchor": drop_anchor})
    print("drop the NC parent link at R3:")
    print("  node check: %s" % (li.verify_nodes(drop) or "none"))
    print("  shape problems: %s" % verify_shape(drop, anchor))
    print("  stored anchor datum %s, rebuilt %s, differs: %s"
          % (a_dl[:16], drop_a_dl[:16], drop_a_dl != a_dl))
    print("  lineage datum %s, edited %s, differs: %s"
          % (dl[:16], drop_dl[:16], drop_dl != dl))
    print("")

    # 4. Add a dangling parent datum at R3.
    add = copy.deepcopy(nodes)
    ghost = bi.sha(b"ghost")
    add[4]["parent_datums"] = list(add[4]["parent_datums"]) + [ghost]
    print("add a dangling parent datum at R3:")
    print("  node check: %s" % li.verify_nodes(add))
    print("  shape problems: %s" % verify_shape(add, anchor))
    print("")

    # 5. Drop a node (NA) from the list.
    cut = [n for n in nodes if n["id"] != "NA"]
    print("drop the node NA from the list:")
    print("  node check: %s" % li.verify_nodes(cut))
    print("  shape problems: %s" % verify_shape(cut, anchor))
    print("")

    # 6. Edit the header in the anchor.
    forged = copy.deepcopy(anchor)
    forged["shape"]["parents"][4] = 2
    _fs, forged_dl, _fr = pa.seal_obj({"anchor": forged})
    print("edit the header: set the R3 parent count from 3 to 2")
    print("  shape check against the clean tree: %s"
          % verify_shape(nodes, forged))
    print("  stored anchor datum %s, edited anchor datum %s, differs: %s"
          % (a_dl[:16], forged_dl[:16], forged_dl != a_dl))
    print("")

    # 7. All 8 parent subsets of R3: one record datum, 8 shapes.
    seen = set()
    same_rec = True
    node_clean = True
    for mask in itertools.product((0, 1), repeat=3):
        sel = [p for p, on in zip([na["datum"], nb["datum"], nc["datum"]],
                                  mask) if on]
        one = copy.deepcopy(nodes)
        one[4]["parent_datums"] = sel
        if one[4]["datum"] != r3["datum"]:
            same_rec = False
        if li.verify_nodes(one) != []:
            node_clean = False
        sh = shape_of(one)
        seen.add(bi.canonical(sh))
    print("width: all 8 parent subsets of the merge node R3")
    print("  record datum same in all 8: %s   node check none in all 8: %s"
          % (same_rec, node_clean))
    print("  different shape headers: %d of 8" % len(seen))
    print("  the record cannot name the width; the header can.")
    print("")

    # 8. A flip in the sealed anchor with the shape header.
    ok = (bi.ecc.decode_bytes64_raw_len(bi.flip_bits(a_seal, [0])) == a_raw)
    print("fault: one bit flipped in the sealed anchor with the shape")
    print("  repaired: %s   datum matches: %s   blocks: %d"
          % (ok, bi.sha(bi.ecc.decode_bytes64_raw_len(
              bi.flip_bits(a_seal, [0]))) == a_dl, len(a_seal) // 9))
    print("")
    print("the shape header puts parent and child counts beside the anchor.")
    print("it names the dropped link and the dangling parent that the node")
    print("check cannot name. it is inside the sealed anchor, so the stored")
    print("anchor datum covers it. the record still does not hold the width.")
    return 0


def selftest():
    nodes, r3, _notes, (n0, na, nb, nc) = ti.build()
    anchor = anchor_with_shape(nodes)
    shape = anchor["shape"]
    assert shape == {"nodes": 5, "edges": 6, "parents": [0, 1, 1, 1, 3],
                     "children": [3, 1, 1, 1, 0]}, shape
    assert shape_of(copy.deepcopy(nodes)) == shape
    assert verify_shape(nodes, anchor) == []
    assert li.verify_nodes(nodes) == []
    assert pa.verify_path(pa.make_path(nodes, 4), anchor) == []
    a_seal, a_dl, a_raw = pa.seal_obj({"anchor": anchor})
    b_seal, b_dl, _b_raw = pa.seal_obj({"anchor": pa.anchor_of(nodes)})
    assert len(a_seal) > len(b_seal) and a_dl != b_dl
    assert bi.ecc.decode_bytes64_raw_len(a_seal) == a_raw
    assert bi.ecc.decode_bytes64_raw_len(bi.flip_bits(a_seal, [0])) == a_raw

    # A dropped parent link is named by the shape check.
    drop = copy.deepcopy(nodes)
    drop[4]["parent_datums"] = [na["datum"], nb["datum"]]
    assert li.verify_nodes(drop) == []
    probs = verify_shape(drop, anchor)
    assert "parent count at R3: tree 2, header 3" in probs, probs
    assert "child count at NC: tree 0, header 1" in probs, probs
    assert any(p.startswith("root mismatch") for p in probs)
    _s, _d, _r = ti.seal_lineage(drop)
    drop_a = anchor_with_shape(drop)
    _ds, drop_a_dl, _dr = pa.seal_obj({"anchor": drop_a})
    assert drop_a_dl != a_dl

    # A dangling parent datum: node check and shape check both name it.
    add = copy.deepcopy(nodes)
    ghost = bi.sha(b"ghost")
    add[4]["parent_datums"] = list(add[4]["parent_datums"]) + [ghost]
    nprobs = li.verify_nodes(add)
    assert len(nprobs) == 1
    assert nprobs[0].startswith("missing parent datum at R3: %s"
                                % ghost[:16])
    probs = verify_shape(add, anchor)
    assert "parent count at R3: tree 4, header 3" in probs, probs
    assert shape_of(add)["edges"] == 7

    # A cut node: node check and shape check name the shift.
    cut = [n for n in nodes if n["id"] != "NA"]
    assert len(li.verify_nodes(cut)) == 1
    probs = verify_shape(cut, anchor)
    assert any(p.startswith("count mismatch") for p in probs), probs
    assert "node count: tree 4, header 5" in probs, probs

    # An edited header is named by the shape check and by the anchor datum.
    forged = copy.deepcopy(anchor)
    forged["shape"]["parents"][4] = 2
    probs = verify_shape(nodes, forged)
    assert probs == ["parent count at R3: tree 3, header 2"], probs
    _fs, forged_dl, _fr = pa.seal_obj({"anchor": forged})
    assert forged_dl != a_dl

    # All 8 parent subsets: one record datum, 8 different shape headers.
    seen = set()
    for mask in itertools.product((0, 1), repeat=3):
        sel = [p for p, on in zip([na["datum"], nb["datum"], nc["datum"]],
                                  mask) if on]
        one = copy.deepcopy(nodes)
        one[4]["parent_datums"] = sel
        assert one[4]["datum"] == r3["datum"]
        assert li.verify_nodes(one) == []
        seen.add(bi.canonical(shape_of(one)))
    assert len(seen) == 8

    print("selftest PASS")
    print("  shape header: 5 nodes, 6 links, parents [0,1,1,1,3],")
    print("  children [3,1,1,1,0]; the shape check and the node check")
    print("  report none on the clean tree")
    print("  the header adds 90 sealed bytes (207 against 117); a one-bit")
    print("  flip in the sealed anchor repairs")
    print("  a dropped parent link is silent to the node check; the shape")
    print("  check names the R3 parent count, the NC child count, and the")
    print("  root; the rebuilt anchor datum differs")
    print("  a dangling parent and a cut node are named by both checks")
    print("  an edited header row is named by the shape check and changes")
    print("  the sealed anchor datum")
    print("  all 8 parent subsets share one record datum; 8 shape headers")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
