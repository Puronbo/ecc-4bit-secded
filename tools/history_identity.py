#!/usr/bin/env python3
"""History identity: two different histories can end in the same record.

The assumed USRT-REAL-729 continues revoke_identity.py. In REAL-728 a direct
pick of A and the pick after a first decision (R1 picks B, then R2 picks A)
give the same record. Here that fact is the question: does the record say
which history made it?

  short history   one decision: pick A (charlie-2)   datum 10ff2ead...
  long history    two decisions: pick B, then pick A  same record, 10ff2ead...

  record   both histories end in one record. A record anchor accepts both.
           The record datum names the state, not the path that reached it.
  lineage  each history has its own lineage datum. A lineage anchor accepts
           only one. Rewrite the long history into the short one (drop R1,
           set R2's parents back to [A, B]) and the node check passes; only
           the outside lineage datum catches the loss.
  node     a node datum is the hash of its record. D and R2 have the same
           datum but different parents, so the datum names a record, not a
           place in the tree.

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


def histories():
    """Return (short_nodes, long_nodes, (d0, da, db))."""
    _, (d0, da, db) = rvi.build_chain()
    n0 = li.make_node("N0", "root", [], bi.COMPONENTS, bi.RELATIONS)
    na = li.make_node("NA", "split", [d0], SYS_A, REL_A)
    nb = li.make_node("NB", "split", [d0], SYS_B, REL_B)
    d, u = rvi.decide("D", {"c": b"charlie-2"}, [da, db])
    assert not u
    short = [n0, na, nb, d]
    chain, _ = rvi.build_chain()
    long_ = chain[:5]  # root, A, B, R1 (pick B), R2 (pick A)
    return short, long_, (d0, da, db)


def seal_lineage(nodes):
    raw = bi.canonical({"nodes": nodes})
    sealed = bi.ecc.encode_bytes64_raw_len(raw)
    return sealed, bi.sha(raw), raw


def run():
    short, long_, (d0, da, db) = histories()
    d = short[-1]
    r1, r2 = long_[3], long_[4]
    s_seal, s_dl, s_raw = seal_lineage(short)
    l_seal, l_dl, l_raw = seal_lineage(long_)
    print("root datum %s   A datum %s   B datum %s"
          % (d0[:8], da[:8], db[:8]))
    print("")

    # 1. The record: both histories end in one record.
    print("record: the last record of each history")
    print("  short (pick A)          datum %s   node %s"
          % (d["datum"][:8], d["id"]))
    print("  long  (pick B, pick A)  datum %s   node %s"
          % (r2["datum"][:8], r2["id"]))
    print("  same record: %s   same record datum: %s"
          % (d["record"] == r2["record"], d["datum"] == r2["datum"]))
    print("  a record anchor (%s) accepts both histories." % d["datum"][:8])
    print("")

    # 2. The lineage: each history has its own datum.
    print("lineage: the whole tree of each history")
    print("  short: %d nodes, %d bytes, sealed %d bytes, datum %s"
          % (len(short), len(s_raw), len(s_seal), s_dl[:16]))
    print("  long:  %d nodes, %d bytes, sealed %d bytes, datum %s"
          % (len(long_), len(l_raw), len(l_seal), l_dl[:16]))
    print("  verify clean trees: short %s   long %s"
          % (li.verify_nodes(short), li.verify_nodes(long_)))
    print("  same lineage datum: %s   a lineage anchor accepts one history"
          % (s_dl == l_dl))
    print("")

    # 3. Rewrite the long history into the short one.
    rewrite = copy.deepcopy(long_)
    rewrite = [n for n in rewrite if n["id"] != "R1"]
    for n in rewrite:
        if n["id"] == "R2":
            n["id"] = "D"
            n["parent_datums"] = [da, db]
            n.pop("supersedes", None)
    print("rewrite: drop R1 and set R2's parents back to [A, B]")
    print("  problems with the old parent link: %s"
          % li.verify_nodes([n for n in long_ if n["id"] != "R1"]))
    print("  problems after the rewrite: %s"
          % li.verify_nodes(rewrite))
    print("  the rewritten tree equals the short history: %s"
          % (bi.canonical({"nodes": rewrite}) == s_raw))
    r_seal, r_dl, r_raw = seal_lineage(rewrite)
    print("  rewritten last record datum matches (%s): %s"
          % (d["datum"][:8], rewrite[-1]["datum"] == d["datum"]))
    print("  lineage datum equals the stored long datum: %s"
          % (r_dl == l_dl))
    print("  lineage datum equals the short history datum: %s"
          % (r_dl == s_dl))
    print("  so only the outside lineage datum says which history happened.")
    print("")

    # 4. A node datum names a record, not a place in the tree.
    print("node: D and R2")
    print("  same datum: %s   same node object: %s"
          % (d["datum"] == r2["datum"],
             bi.canonical(d) == bi.canonical(r2)))
    print("  D parents %s   R2 parents %s"
          % ([p[:8] for p in d["parent_datums"]],
             [p[:8] for p in r2["parent_datums"]]))
    print("  R2 has supersedes %s   D has supersedes %s"
          % (r2.get("supersedes", "-")[:8] if r2.get("supersedes") else "-",
             "-"))
    print("")
    print("a record datum names the state; a lineage datum names the path.")
    print("two histories can share one record and never share one lineage.")
    print("the record cannot say how it was made. the anchor can.")
    return 0


def selftest():
    short, long_, (d0, da, db) = histories()
    d, r1, r2 = short[-1], long_[3], long_[4]
    s_seal, s_dl, s_raw = seal_lineage(short)
    l_seal, l_dl, l_raw = seal_lineage(long_)

    # 1. Both histories end in one record.
    assert d["record"] == r2["record"]
    assert d["datum"] == r2["datum"]
    assert d["datum"] == bi.sha(bi.canonical(d["record"]))
    assert d["datum"].startswith("10ff2ead")
    assert r1["datum"].startswith("db98cfe7")
    assert r1["datum"] != d["datum"]

    # 2. Each history has its own lineage.
    assert li.verify_nodes(short) == [] and li.verify_nodes(long_) == []
    assert s_dl != l_dl
    assert s_raw != l_raw
    assert bi.ecc.decode_bytes64_raw_len(s_seal) == s_raw
    assert bi.ecc.decode_bytes64_raw_len(l_seal) == l_raw
    assert bi.ecc.decode_bytes64_raw_len(bi.flip_bits(l_seal, [0])) == l_raw

    # 3. Rewriting the long history into the short one.
    old_link = [n for n in long_ if n["id"] != "R1"]
    probs = li.verify_nodes(old_link)
    assert len(probs) == 1 and probs[0].startswith("missing parent datum at R2")
    rewrite = copy.deepcopy(long_)
    rewrite = [n for n in rewrite if n["id"] != "R1"]
    for n in rewrite:
        if n["id"] == "R2":
            n["id"] = "D"
            n["parent_datums"] = [da, db]
            n.pop("supersedes", None)
    assert li.verify_nodes(rewrite) == []
    assert bi.canonical({"nodes": rewrite}) == s_raw
    assert rewrite[-1]["datum"] == d["datum"]
    r_seal, r_dl, r_raw = seal_lineage(rewrite)
    assert bi.ecc.decode_bytes64_raw_len(r_seal) == r_raw
    assert r_dl == s_dl and r_dl != l_dl

    # 4. A node datum names a record, not a place.
    assert d["datum"] == r2["datum"]
    assert bi.canonical(d) != bi.canonical(r2)
    assert d["parent_datums"] == [da, db]
    assert r2["parent_datums"] == [r1["datum"], da, db]
    assert r2["supersedes"] == r1["datum"] and "supersedes" not in d

    print("selftest PASS")
    print("  a direct pick of A and the pick after R1 end in one record")
    print("  each history has its own lineage datum; a record anchor accepts"
          " both")
    print("  dropping R1 leaves a dangling link; rewriting R2 into D passes"
          " the check")
    print("  only the outside lineage datum says which history happened")
    print("  D and R2 share one datum but have different parents")
    print("  the sealed long lineage repairs a 1-bit flip")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
