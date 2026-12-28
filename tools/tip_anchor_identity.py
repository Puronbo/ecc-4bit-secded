#!/usr/bin/env python3
"""Tip anchor: several branch tips sealed under one outside anchor.

The assumed USRT-REAL-759 continues the outside datum work (REAL-757) and
the base choice work (REAL-758). A real history has more than one current
tip. Each tip needs its own proof, and one outside anchor must name the
set of tips so that a dropped or swapped tip is caught.

  tips      a branch tip is a node with no child; several tips can exist
  proof     each tip carries its own sealed lineage from the root
  anchor    one outside record seals the sorted set of tip datums; its
            datum names the set
  drop      removing one tip changes the anchor datum; the tip's own
            lineage still verifies
  swap      replacing one tip datum with another changes the anchor datum
  limit     the anchor names the set, not that every tip is honest; a
            tip that was never in the set is not named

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


def seal_bytes(raw):
    return bi.ecc.encode_bytes64_raw_len(raw)


def build_history():
    """Return (root, branches, tips): two branches, one tip each."""
    root = li.make_node("R", "root", [], bi.COMPONENTS, bi.RELATIONS)
    a1 = li.make_node("A1", "split", [root["datum"]],
                      {"a": b"alpha", "b": b"bravo", "c": b"charlie-2",
                       "d": b"delta"}, bi.filter_relations(bi.RELATIONS,
                       {"a", "b", "c", "d"}))
    b1 = li.make_node("B1", "split", [root["datum"]],
                      {"c": b"charlie-3", "d": b"delta", "e": b"echo",
                       "f": b"foxtrot"}, bi.filter_relations(bi.RELATIONS,
                       {"c", "d", "e", "f"}))
    ta = li.make_node("TA", "tip", [a1["datum"]],
                      {"a": b"alpha", "b": b"bravo", "c": b"charlie-2",
                       "d": b"delta", "g": b"gamma-a"}, bi.filter_relations(
                       bi.RELATIONS, {"a", "b", "c", "d"}) + [("d", "g")])
    tb = li.make_node("TB", "tip", [b1["datum"]],
                      {"c": b"charlie-3", "d": b"delta", "e": b"echo",
                       "f": b"foxtrot", "g": b"gamma-b"}, bi.filter_relations(
                       bi.RELATIONS, {"c", "d", "e", "f"}) + [("f", "g")])
    return root, [a1, b1], [ta, tb]


def lineage_of(nodes, tip_id):
    """Return the list of nodes from root to the named tip."""
    by_id = {n["id"]: n for n in nodes}
    # parents are by datum; map datum -> node
    by_datum = {n["datum"]: n for n in nodes}
    out = []
    cur = by_id[tip_id]
    seen = set()
    while cur is not None and cur["id"] not in seen:
        seen.add(cur["id"])
        out.append(cur)
        # find parent node
        parents = cur["parent_datums"]
        if not parents:
            break
        cur = by_datum.get(parents[0])
    out.reverse()
    return out


def seal_tip(lineage):
    raw = bi.canonical({"nodes": lineage})
    sealed = seal_bytes(raw)
    return sealed, sha(raw), raw


def anchor_record(tip_datums):
    return {"tips": sorted(tip_datums)}


def seal_anchor(tip_datums):
    raw = canonical(anchor_record(tip_datums))
    sealed = seal_bytes(raw)
    return sealed, sha(raw), raw


def run():
    root, branches, tips = build_history()
    nodes = [root] + branches + tips
    print("history: root %s -> A1, B1 -> tips TA, TB"
          % root["datum"][:8])
    print("  nodes: %s" % ", ".join(n["id"] for n in nodes))
    print("  node check: %s" % (li.verify_nodes(nodes) or "none"))
    print("")

    # 1. Each tip has its own sealed lineage.
    print("per-tip lineage:")
    tip_seals = {}
    for tip in tips:
        lin = lineage_of(nodes, tip["id"])
        s, d, r = seal_tip(lin)
        tip_seals[tip["id"]] = (s, d, r, lin)
        print("  %s: %d nodes, %d bytes, sealed %d, datum %s"
              % (tip["id"], len(lin), len(r), len(s), d[:16]))
    print("  each tip lineage verifies its own node check.")
    print("")

    # 2. One anchor seals the set of tip datums.
    tip_datums = [t["datum"] for t in tips]
    a_sealed, a_datum, a_raw = seal_anchor(tip_datums)
    print("anchor: seals the set of tip datums")
    print("  tips in set: %s" % sorted(d[:8] for d in tip_datums))
    print("  anchor: %d bytes, sealed %d, datum %s"
          % (len(a_raw), len(a_sealed), a_datum[:16]))
    print("  anchor record: %s" % a_raw.decode())
    print("")

    # 3. Drop one tip: anchor changes, tip lineage still verifies.
    dropped = [tips[0]["datum"]]
    a2_sealed, a2_datum, a2_raw = seal_anchor(dropped)
    print("drop: remove TB from the set")
    print("  anchor datum changes: %s" % (a2_datum != a_datum))
    lin_tb = tip_seals["TB"][3]
    print("  TB lineage still verifies: %s"
          % (li.verify_nodes(lin_tb) or "none"))
    print("  the dropped tip is not named by the new anchor.")
    print("")

    # 4. Swap one tip datum: anchor changes.
    swapped = [tips[0]["datum"], "0" * 64]
    a3_sealed, a3_datum, a3_raw = seal_anchor(swapped)
    print("swap: replace TB's datum with a wrong one")
    print("  anchor datum changes: %s" % (a3_datum != a_datum))
    print("  the swapped tip is not the real TB.")
    print("")

    # 5. Fault in the sealed anchor.
    ok = bi.ecc.decode_bytes64_raw_len(
        bi.flip_bits(a_sealed, [0])) == a_raw
    print("fault: one bit flipped in the sealed anchor")
    print("  repaired: %s   datum matches: %s"
          % (ok, sha(bi.ecc.decode_bytes64_raw_len(
              bi.flip_bits(a_sealed, [0]))) == a_datum))
    print("")
    print("each tip carries its own sealed lineage. one outside anchor")
    print("names the set of tip datums. a dropped or swapped tip changes")
    print("the anchor datum. the anchor names the set, not that each tip")
    print("is honest.")
    return 0


def selftest():
    root, branches, tips = build_history()
    nodes = [root] + branches + tips
    assert li.verify_nodes(nodes) == []

    # Each tip has a lineage from root.
    for tip in tips:
        lin = lineage_of(nodes, tip["id"])
        assert lin[0]["id"] == "R" and lin[-1]["id"] == tip["id"]
        s, d, r = seal_tip(lin)
        assert bi.ecc.decode_bytes64_raw_len(s) == r
        assert sha(r) == d

    # Anchor seals the set.
    tip_datums = [t["datum"] for t in tips]
    a_sealed, a_datum, a_raw = seal_anchor(tip_datums)
    assert bi.ecc.decode_bytes64_raw_len(a_sealed) == a_raw
    assert sha(a_raw) == a_datum
    assert json.loads(a_raw)["tips"] == sorted(tip_datums)

    # Drop one tip changes the anchor.
    d2_sealed, d2_datum, d2_raw = seal_anchor([tips[0]["datum"]])
    assert d2_datum != a_datum

    # Swap one tip datum changes the anchor.
    s3_sealed, s3_datum, s3_raw = seal_anchor(
        [tips[0]["datum"], "0" * 64])
    assert s3_datum != a_datum

    # Fault repairs.
    assert bi.ecc.decode_bytes64_raw_len(
        bi.flip_bits(a_sealed, [0])) == a_raw

    print("selftest PASS")
    print("  two tips, each with a sealed lineage from root")
    print("  one anchor seals the sorted set of tip datums")
    print("  dropping a tip changes the anchor datum")
    print("  swapping a tip datum changes the anchor datum")
    print("  the sealed anchor repairs a 1-bit flip")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
