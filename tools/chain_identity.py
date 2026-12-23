#!/usr/bin/env python3
"""Chain identity: a tree keeps the parents, a chain keeps the order.

The assumed USRT-REAL-733 follows the actor question (REAL-732). A tree
records who a node points at, not when. Two decisions that do not point at
each other have no order in the tree. This tool adds a thin chain of steps:

  order   reverse the node list of a verified tree. The tree still verifies,
          and the sealed datum changes: the datum depends on list order, but
          the tree does not say which order is true.
  chain   a step stores the datum of the step before it. The check walks the
          steps: each hash, each `prev` link, and each id. A swap, a drop and
          a replay each give a clear problem.
  relink  a forger who changes a step and re-links the later steps gets a
          chain that verifies. Only the outside datum of the sealed chain
          catches it.
  cost    each step adds its own bytes; the chain is longer than the set.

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
import revoke_identity as rvi  # noqa: E402

FIELDS = ("id", "prev", "choice", "by")


def make_step(step_id, prev, choice, by):
    body = {"id": step_id, "prev": prev, "choice": choice, "by": by}
    out = dict(body)
    out["datum"] = bi.sha(bi.canonical(body))
    return out


def verify_chain(steps, start):
    """Walk the chain. Return a problem list."""
    problems = []
    seen = set()
    want = start
    for s in steps:
        if s["id"] in seen:
            problems.append("duplicate step %s" % s["id"])
        seen.add(s["id"])
        if bi.sha(bi.canonical({k: s[k] for k in FIELDS})) != s["datum"]:
            problems.append("step hash mismatch at %s" % s["id"])
        if s["prev"] != want:
            problems.append("prev mismatch at %s: want %s got %s"
                            % (s["id"], want[:8], s["prev"][:8]))
        want = s["datum"]
    return problems


def seal(nodes):
    raw = bi.canonical({"nodes": nodes})
    sealed = bi.ecc.encode_bytes64_raw_len(raw)
    return sealed, bi.sha(raw), raw


def seal_chain(steps, start):
    raw = bi.canonical({"start": start, "steps": steps})
    sealed = bi.ecc.encode_bytes64_raw_len(raw)
    return sealed, bi.sha(raw), raw


def build():
    nodes, (d0, da, db) = rvi.build_chain()
    n0, na, nb, _r1, _r2, _rv = nodes
    s1 = make_step("S1", d0, {"c": "charlie-2"}, "alice")
    s2 = make_step("S2", s1["datum"], {"c": "charlie-3"}, "bob")
    s3 = make_step("S3", s2["datum"], {"c": "charlie-4"}, "alice")
    ra, _ = rvi.decide("RA", {"c": b"charlie-2"}, [da, db])
    rb, _ = rvi.decide("RB", {"c": b"charlie-3"}, [da, db])
    tree = [n0, na, nb, ra, rb]
    return tree, [s1, s2, s3], (d0, da, db)


def run():
    tree, steps, (d0, da, db) = build()
    s1, s2, s3 = steps
    print("root datum %s   A datum %s   B datum %s"
          % (d0[:8], da[:8], db[:8]))
    print("")

    # 1. The tree keeps the parents, not the order.
    sealed, dl, raw = seal(tree)
    rev = list(reversed(tree))
    rev_seal, rev_dl, rev_raw = seal(rev)
    print("order: two sibling decisions in a tree")
    print("  tree: %d nodes, %d bytes, sealed %d, datum %s"
          % (len(tree), len(raw), len(sealed), dl[:16]))
    print("  node checks: %s" % li.verify_nodes(tree))
    print("  reverse the node list: node checks %s"
          % li.verify_nodes(rev))
    print("  same nodes, datum %s   equals the old datum: %s"
          % (rev_dl[:16], rev_dl == dl))
    print("  so the datum depends on list order, but the tree does not say"
          " which order is true.")
    print("")

    # 2. A chain: each step points at the step before it.
    print("chain: each step stores the datum of the step before it")
    for s in steps:
        print("  %s by %-5s picks %-10r prev %s   datum %s"
              % (s["id"], s["by"], s["choice"]["c"], s["prev"][:8],
                 s["datum"][:8]))
    ch_seal, ch_dl, ch_raw = seal_chain(steps, d0)
    print("  chain checks: %s" % verify_chain(steps, d0))
    print("  sealed chain: %d steps, %d bytes, sealed %d, datum %s"
          % (len(steps), len(ch_raw), len(ch_seal), ch_dl[:16]))

    swapped = [s2, s1, s3]
    print("  swap S1 and S2: %s" % verify_chain(swapped, d0))
    dropped = [s1, s3]
    print("  drop S2: %s" % verify_chain(dropped, d0))
    replayed = steps + [copy.deepcopy(s1)]
    print("  replay S1 at the end: %s" % verify_chain(replayed, d0))
    print("")

    # 3. A forger who re-links the chain: only the outside datum catches it.
    forged = copy.deepcopy(steps)
    forged[1] = make_step("S2", forged[0]["datum"], {"c": "charlie-2"},
                          "bob")
    forged[2] = make_step("S3", forged[1]["datum"], {"c": "charlie-4"},
                          "alice")
    print("relink: change S2 and move the next prev link")
    print("  chain checks: %s" % verify_chain(forged, d0))
    _, forged_dl, _ = seal_chain(forged, d0)
    print("  sealed chain datum equals the stored outside datum: %s"
          % (forged_dl == ch_dl))
    print("")

    # 4. Cost: each step adds its own bytes.
    one = seal_chain([s1], d0)[2]
    two = seal_chain([s1, s2], d0)[2]
    print("cost: each step adds its own record")
    print("  one step: %d bytes   two steps: %d bytes   three steps: %d"
          % (len(one), len(two), len(ch_raw)))
    print("  a step costs about %d bytes of chain." % (len(two) - len(one)))
    print("")
    print("a tree keeps the parents, not the order.")
    print("a chain keeps the order: a swap, a drop and a replay each fail.")
    print("a forger can re-link a chain; the outside datum still catches it.")
    return 0


def selftest():
    tree, steps, (d0, da, db) = build()
    s1, s2, s3 = steps

    # 1. The tree does not carry the order; the datum follows the list.
    assert li.verify_nodes(tree) == []
    sealed, dl, raw = seal(tree)
    assert bi.ecc.decode_bytes64_raw_len(sealed) == raw
    rev = list(reversed(tree))
    assert li.verify_nodes(rev) == []
    _, rev_dl, rev_raw = seal(rev)
    assert rev_dl != dl and rev_raw != raw

    # 2. The chain: links, hashes, ids.
    assert s1["prev"] == d0
    assert s2["prev"] == s1["datum"]
    assert s3["prev"] == s2["datum"]
    assert s1["datum"] != s2["datum"] != s3["datum"]
    assert verify_chain(steps, d0) == []
    assert all("prev mismatch" in p for p in verify_chain([s2, s1, s3], d0))
    assert len(verify_chain([s2, s1, s3], d0)) == 3
    dropped = [s1, s3]
    probs = verify_chain(dropped, d0)
    assert len(probs) == 1 and probs[0].startswith("prev mismatch at S3")
    replayed = steps + [copy.deepcopy(s1)]
    probs = verify_chain(replayed, d0)
    assert any(p.startswith("duplicate step S1") for p in probs)
    assert any(p.startswith("prev mismatch at S1") for p in probs)

    # 3. A changed step breaks the link; a re-link passes; the datum catches.
    bad = copy.deepcopy(steps)
    bad[1]["choice"] = {"c": "charlie-2"}
    bad[1]["datum"] = bi.sha(bi.canonical({k: bad[1][k] for k in FIELDS}))
    probs = verify_chain(bad, d0)
    assert len(probs) == 1 and probs[0].startswith("prev mismatch at S3")
    relinked = copy.deepcopy(bad)
    relinked[2] = make_step("S3", relinked[1]["datum"], {"c": "charlie-4"},
                            "alice")
    assert verify_chain(relinked, d0) == []
    _, ch_dl, _ = seal_chain(steps, d0)
    _, re_dl, _ = seal_chain(relinked, d0)
    assert re_dl != ch_dl

    # 4. The sealed chain is reversible and repairs a 1-bit flip.
    ch_seal, ch_dl2, ch_raw = seal_chain(steps, d0)
    assert ch_dl2 == ch_dl
    assert bi.ecc.decode_bytes64_raw_len(ch_seal) == ch_raw
    assert bi.ecc.decode_bytes64_raw_len(bi.flip_bits(ch_seal, [0])) \
        == ch_raw

    # 5. A step costs bytes.
    one = seal_chain([s1], d0)[2]
    two = seal_chain([s1, s2], d0)[2]
    assert 0 < len(two) - len(one) < 500
    assert len(ch_raw) > len(two)

    print("selftest PASS")
    print("  a verified tree does not carry the order; the datum follows the"
          " list")
    print("  the chain checks each hash, each prev link and each id")
    print("  a swap gives three prev mismatches; a drop gives one; a replay"
          " gives a duplicate")
    print("  a changed step breaks the link; a re-link passes and only the"
          " outside datum catches it")
    print("  the sealed chain repairs a 1-bit flip and a step costs bytes")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
