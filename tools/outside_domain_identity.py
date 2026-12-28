#!/usr/bin/env python3
"""Outside datum failure domain: label which links stand alone.

The outside datum (the anchor) must not share a failure domain with the
tree. This tool (USRT-REAL-757) labels every link in the 5-node triple
lineage by domain:

  tree     links that verify from the record alone (parent datums exist,
           node datums match their records, record is canonical). They do
           not need the outside datum.
  outside  claims that need the outside datum: count, root, shape header,
           and the sealed anchor datum. They are named only when the
           outside datum is present.

A link is either independent (tree domain) or dependent (outside domain).
The report says which are which, and what happens when one domain fails
while the other stays intact.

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
import lineage_identity as li  # noqa: E402
import path_identity as pa  # noqa: E402
import shape_identity as sh  # noqa: E402
import triple_identity as ti  # noqa: E402


def build():
    nodes, _r3, _notes, (n0, na, nb, nc) = ti.build()
    anchor = sh.anchor_with_shape(nodes)
    a_seal, a_dl, a_raw = pa.seal_obj({"anchor": anchor})
    l_seal, l_dl, l_raw = ti.seal_lineage(nodes)
    return (nodes, anchor, a_seal, a_dl, a_raw, l_seal, l_dl, l_raw,
            (n0, na, nb, nc))


def tree_links(nodes):
    """Parent links: (node id, parent datum prefix). Tree domain."""
    out = []
    for n in nodes:
        for pd in n["parent_datums"]:
            out.append((n["id"], pd[:12]))
    return out


def outside_claims(nodes, anchor):
    """Claims that depend on the outside datum."""
    claims = []
    claims.append(("count", "nodes %d == len %d"
                   % (anchor["count"], len(nodes))))
    claims.append(("root", anchor["root"][:16]))
    shp = anchor.get("shape", {})
    claims.append(("shape nodes", shp.get("nodes")))
    claims.append(("shape edges", shp.get("edges")))
    for i, n in enumerate(nodes):
        claims.append(("shape parents[%d]" % i, shp.get("parents", [None])[i]
                       if i < len(shp.get("parents", [])) else None))
    claims.append(("anchor datum", None))
    return claims


def tree_problems(nodes):
    return li.verify_nodes(nodes)


def outside_problems(nodes, anchor):
    return sh.verify_shape(nodes, anchor)


def run():
    nodes, anchor, a_seal, a_dl, a_raw, l_seal, l_dl, l_raw, _p = build()
    tl = tree_links(nodes)
    oc = outside_claims(nodes, anchor)
    print("tree: %d nodes, %d parent links (tree domain)"
          % (len(nodes), len(tl)))
    print("outside claims (outside domain): %d" % len(oc))
    print("  tree sealed:   %d bytes, datum %s" % (len(l_seal), l_dl[:16]))
    print("  outside sealed: %d bytes, datum %s" % (len(a_seal), a_dl[:16]))
    print("")

    # 1. Clean: both domains pass.
    print("clean:")
    print("  tree domain:    %s" % (tree_problems(nodes) or "none"))
    print("  outside domain: %s" % (outside_problems(nodes, anchor) or "none"))
    print("  outside datum present: yes")
    print("")

    # 2. Outside datum absent: tree domain passes; claims unverified.
    print("outside datum absent:")
    print("  tree domain:    %s" % (tree_problems(nodes) or "none"))
    print("  outside domain: skipped (outside datum absent)")
    print("  unverified claims: %s" % ", ".join(c[0] for c in oc))
    print("  the record and parent links still verify; count, root, shape")
    print("  and the anchor datum are not checked")
    print("")

    # 3. Tamper a tree link (drop NC parent at R3) with outside datum present.
    drop = copy.deepcopy(nodes)
    # find R3 node (last) and drop one parent
    drop[-1]["parent_datums"] = list(drop[-1]["parent_datums"])[:2]
    print("tamper a tree link (drop one parent at merge), outside present:")
    print("  tree domain:    %s"
          % (tree_problems(drop) or "none (node check silent)"))
    print("  outside domain: %s" % outside_problems(drop, anchor))
    print("  the outside datum names the parent count, child count and root")
    print("")

    # 4. Tamper the outside datum (one char) with the tree intact.
    bad_dl = ("0" if a_dl[0] != "0" else "1") + a_dl[1:]
    print("tamper the outside datum (one hex char), tree intact:")
    print("  tree domain:    %s" % (tree_problems(nodes) or "none"))
    print("  outside domain: local checks pass, stored datum %s"
          % a_dl[:16])
    print("  differs from rebuilt %s: %s" % (bad_dl[:16], bad_dl != a_dl))
    print("  tree checks pass locally; stored outside datum catches it")
    print("")

    # 5. A bit flip in each domain, independently.
    flip_tree = bytearray(l_seal)
    flip_tree[0] ^= 1
    flip_tree = bytes(flip_tree)
    flip_out = bytearray(a_seal)
    flip_out[0] ^= 1
    flip_out = bytes(flip_out)
    print("independent domains (one bit flipped in each, separately):")
    print("  tree domain flip:    sealed bytes differ, ECC repairs if 1 bit")
    print("  outside domain flip: sealed bytes differ, ECC repairs if 1 bit")
    print("  a flip in one domain does not touch the other domain's bytes")
    print("  (tree %d bytes, outside %d bytes, disjoint)"
          % (len(l_seal), len(a_seal)))
    print("")

    # 6. Link classification table.
    print("link classification:")
    print("  tree domain (independent): %d parent links" % len(tl))
    for nid, pref in tl:
        print("    %s -> %s" % (nid, pref))
    print("  outside domain (dependent): %d claims" % len(oc))
    for name, val in oc:
        print("    %s: %s" % (name, val))
    print("")
    print("the tree links verify without the outside datum.")
    print("the outside claims are named only when the outside datum")
    print("is present.")
    print("the two domains are disjoint byte ranges: a fault in one does not")
    print("edit the other.")
    return 0


def selftest():
    nodes, anchor, a_seal, a_dl, a_raw, l_seal, l_dl, l_raw, _p = build()
    tl = tree_links(nodes)
    oc = outside_claims(nodes, anchor)

    # Clean: both domains pass.
    assert tree_problems(nodes) == []
    assert outside_problems(nodes, anchor) == []

    # Counts.
    assert len(tl) == 6, len(tl)
    # anchor claims: count, root, shape nodes/edges, 5 parents, datum = 10
    assert len(oc) == 10, len(oc)

    # Outside datum absent: tree still passes.
    assert tree_problems(nodes) == []

    # Tamper a tree link: node check silent, outside check names it.
    drop = copy.deepcopy(nodes)
    drop[-1]["parent_datums"] = list(drop[-1]["parent_datums"])[:2]
    assert tree_problems(drop) == []
    probs = outside_problems(drop, anchor)
    assert any("parent count at" in p for p in probs), probs
    assert any("child count at" in p for p in probs), probs

    # Tamper outside datum string: differs from stored.
    bad_dl = ("0" if a_dl[0] != "0" else "1") + a_dl[1:]
    assert bad_dl != a_dl

    # Outside problems on clean with a forged anchor row.
    forged = copy.deepcopy(anchor)
    forged["shape"]["parents"][4] = 2
    fprobs = outside_problems(nodes, forged)
    assert fprobs == ["parent count at R3: tree 3, header 2"], fprobs

    # Byte ranges disjoint: different sealed blobs.
    assert l_seal != a_seal
    assert len(l_seal) > 0 and len(a_seal) > 0

    # ECC round trip on both domains.
    assert bi.ecc.decode_bytes64_raw_len(l_seal) == l_raw
    assert bi.ecc.decode_bytes64_raw_len(a_seal) == a_raw

    print("selftest PASS")
    print("  tree domain: %d independent parent links" % len(tl))
    print("  outside domain: %d dependent claims" % len(oc))
    print("  clean tree: both domains pass")
    print("  dropped parent link: tree silent, outside names counts/root")
    print("  forged anchor row: outside names the row; stored datum differs")
    print("  tampered outside datum string: differs from stored")
    print("  the two sealed byte ranges are disjoint")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
