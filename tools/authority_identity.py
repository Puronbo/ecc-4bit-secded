#!/usr/bin/env python3
"""Authority identity: the tree can say who decided, not who may decide.

The assumed USRT-REAL-732 continues the cost question (REAL-731). A resolve
node records a choice, a basis and its parents. It does not record a person.
This tool adds one:

  no actor   two copies of the same decision, one said to be alice's and one
             bob's, have the same bytes and the same datum. The tree cannot
             tell them apart.
  with actor the record gains a `by` field. The datums differ. Change `by` on
             a leaf and update its datum: the tree still verifies, and only
             the outside datum of the sealed tree catches the change.
  rule       an allow list of deciders is a separate check. A decision by
             bob is refused by the rule, but the tree verifies it. A forger
             who writes `by = alice` passes the rule, and only the outside
             datum catches the record.

A hash shows that a stored record did not change after sealing. It does not
show that the person named in it made it. That needs a signature, and this
repository holds no keys, so the tool does not make that claim.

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
import revoke_identity as rvi  # noqa: E402

ALLOWED = {"alice"}


def with_actor(node, actor):
    """Return a copy of the node whose record names the actor."""
    rec = dict(node["record"])
    rec["by"] = actor
    out = dict(node)
    out["record"] = rec
    out["by"] = actor
    out["datum"] = bi.sha(bi.canonical(rec))
    return out


def allowed(node, allow):
    """Check the claim only. Return a problem list."""
    who = node.get("by") or node["record"].get("by")
    if who not in allow:
        return ["not allowed to decide: %s" % (who or "-")]
    return []


def seal(nodes):
    raw = bi.canonical({"nodes": nodes})
    sealed = bi.ecc.encode_bytes64_raw_len(raw)
    return sealed, bi.sha(raw), raw


def build():
    nodes, (d0, da, db) = rvi.build_chain()
    n0, na, nb, r1, _r2, _rv = nodes
    base = [n0, na, nb]
    plain_a, _ = rvi.decide("RA", {"c": b"charlie-2"}, [da, db])
    plain_b, _ = rvi.decide("RB", {"c": b"charlie-2"}, [da, db])
    plain_c, _ = rvi.decide("RC", {"c": b"charlie-3"}, [da, db])
    ra = with_actor(plain_a, "alice")
    rb = with_actor(plain_c, "bob")
    return base, plain_a, plain_b, ra, rb, (d0, da, db)


def run():
    base, plain_a, plain_b, ra, rb, (d0, da, db) = build()
    print("root datum %s   A datum %s   B datum %s"
          % (d0[:8], da[:8], db[:8]))
    print("")

    # 1. No actor: the same decision from two people is the same node.
    print("no actor: the same decision is the same node")
    print("  alice picks A: datum %s" % plain_a["datum"][:8])
    print("  bob   picks A: datum %s" % plain_b["datum"][:8])
    print("  same bytes: %s   same datum: %s   tree can name the actor: %s"
          % (bi.canonical(plain_a["record"])
             == bi.canonical(plain_b["record"]),
             plain_a["datum"] == plain_b["datum"], False))
    print("")

    # 2. With an actor field, the datums split; a silent edit hides.
    print("with actor: the record names the person")
    print("  RA by alice picks A: datum %s" % ra["datum"][:8])
    print("  RB by bob   picks B: datum %s" % rb["datum"][:8])
    tree = base + [ra]
    sealed, dl, raw = seal(tree)
    print("  tree with alice's decision: %d nodes, %d bytes, sealed %d,"
          " datum %s" % (len(tree), len(raw), len(sealed), dl[:16]))
    print("  node checks: %s" % li.verify_nodes(tree))
    print("  rule %s on the tree: %s"
          % (sorted(ALLOWED), allowed(ra, ALLOWED)))

    forged = copy.deepcopy(tree)
    forged[3] = with_actor(forged[3], "bob")
    print("  rename alice to bob, with the new datum:")
    print("    node checks: %s" % li.verify_nodes(forged))
    print("    rule %s: %s" % (sorted(ALLOWED), allowed(forged[3], ALLOWED)))
    _, forged_dl, _ = seal(forged)
    print("    sealed datum equals the stored outside datum: %s"
          % (forged_dl == dl))
    print("  so the tree and the datum show the record is unchanged; they do"
          " not show who made it.")
    print("")

    # 3. A rule refuses a named person; the tree still verifies.
    tree_b = base + [rb]
    sealed_b, dl_b, raw_b = seal(tree_b)
    print("rule: bob is not on the list")
    print("  tree with bob's decision: verify %s, rule %s"
          % (li.verify_nodes(tree_b), allowed(rb, ALLOWED)))
    print("  sealed tree is valid on its own: %d bytes, datum %s"
          % (len(sealed_b), dl_b[:16]))
    print("  the rule is a separate check, not part of the tree.")
    print("")
    print("a record can name the person who decided.")
    print("a hash shows the record did not change; it does not show who"
          " made it.")
    print("an allow list checks the name in the record, not the hand that"
          " wrote it.")
    print("proof of who decided needs a signature; this repository holds no"
          " keys.")
    return 0


def selftest():
    base, plain_a, plain_b, ra, rb, (d0, da, db) = build()

    # 1. Without an actor, two people give the same node.
    assert plain_a["datum"] == plain_b["datum"]
    assert plain_a["datum"].startswith("10ff2ead")
    assert bi.canonical(plain_a["record"]) == bi.canonical(plain_b["record"])
    assert "by" not in plain_a["record"] and "by" not in plain_a

    # 2. With an actor, the datums split and the record is checkable.
    assert ra["by"] == "alice" and rb["by"] == "bob"
    assert ra["datum"] != plain_a["datum"]
    assert rb["datum"] != plain_b["datum"]
    assert ra["datum"] != rb["datum"]
    assert bi.sha(bi.canonical(ra["record"])) == ra["datum"]
    assert bi.sha(bi.canonical(rb["record"])) == rb["datum"]
    assert ra["record"]["by"] == "alice"
    tree = base + [ra]
    assert li.verify_nodes(tree) == []
    sealed, dl, raw = seal(tree)
    assert bi.ecc.decode_bytes64_raw_len(sealed) == raw
    assert bi.sha(raw) == dl
    assert allowed(ra, ALLOWED) == []

    # 3. A rename with a new datum passes the node check; the datum catches it.
    forged = copy.deepcopy(tree)
    forged[3] = with_actor(forged[3], "bob")
    assert forged[3]["datum"] != ra["datum"]
    assert li.verify_nodes(forged) == []
    assert allowed(forged[3], ALLOWED) == ["not allowed to decide: bob"]
    _, forged_dl, _ = seal(forged)
    assert forged_dl != dl
    assert bi.ecc.decode_bytes64_raw_len(bi.flip_bits(sealed, [0])) == raw

    # 4. The rule refuses a named person that the tree accepts.
    tree_b = base + [rb]
    assert li.verify_nodes(tree_b) == []
    assert allowed(rb, ALLOWED) == ["not allowed to decide: bob"]
    sealed_b, dl_b, raw_b = seal(tree_b)
    assert bi.ecc.decode_bytes64_raw_len(sealed_b) == raw_b
    assert dl_b != dl

    print("selftest PASS")
    print("  without an actor, two people give the same node and datum")
    print("  with an actor, the datums split and the record names the person")
    print("  a rename with a new datum passes the node check; the outside"
          " datum catches it")
    print("  an allow list refuses bob while the tree verifies")
    print("  the sealed trees repair a 1-bit flip")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
