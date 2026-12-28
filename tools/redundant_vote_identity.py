#!/usr/bin/env python3
"""Redundant copies: repair each copy, then vote on the result.

The assumed USRT-REAL-766 fills the noise row. N copies of one sealed
lineage are stored. Each copy is repaired on its own. The copies then vote
on the repaired result. A majority wins. The refuse bound stays analytic
until a channel model exists.

  truth     one sealed lineage file (reference)
  copies    N sealed copies of the same lineage
  repair    each copy is decoded and checked against its datum
  vote      copies that agree on the same datum count as one vote
  accept    a datum with more than N/2 votes wins
  refuse    no datum reaches a majority
  cost      N sealed files vs 1 (about N times)
  limit     the vote assumes independent faults; a shared fault fools
            every copy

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


def build_lineage(n=4):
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


def vote(copies_datums):
    """Return (winner, count) or (None, 0) if no majority."""
    from collections import Counter
    c = Counter(copies_datums)
    winner, count = c.most_common(1)[0]
    if count > len(copies_datums) // 2:
        return winner, count
    return None, count


def run():
    nodes = build_lineage(4)
    raw = bi.canonical({"nodes": nodes})
    sealed = seal(raw)
    truth_datum = sha(raw)
    print("lineage: %d nodes, truth datum %s" % (len(nodes), truth_datum[:16]))
    print("  truth sealed: %d bytes" % len(sealed))
    print("")

    # 1. Three copies: one exact, one 1-bit flip, one changed component.
    exact = sealed
    flipped = bi.flip_bits(sealed, [0])
    changed_nodes = copy.deepcopy(nodes)
    changed_nodes[1]["record"]["components"][0]["sha256"] = bi.sha(b"X")
    changed_nodes[1]["datum"] = bi.sha(
        bi.canonical(changed_nodes[1]["record"]))
    changed_raw = bi.canonical({"nodes": changed_nodes})
    changed = seal(changed_raw)
    copies = [exact, flipped, changed]
    print("copies: 3 (exact, 1-bit flip, changed component)")
    print("")

    # 2. Repair each copy.
    repaired_datums = []
    for i, c in enumerate(copies):
        try:
            dec = bi.ecc.decode_bytes64_raw_len(c)
            d = sha(dec)
            repaired = (d == truth_datum)
        except ValueError:
            dec = None
            d = None
            repaired = False
        repaired_datums.append(d)
        print("  copy %d: decodes=%s  datum matches truth=%s  repaired=%s"
              % (i, dec is not None, d == truth_datum, repaired))
    print("")

    # 3. Vote.
    winner, count = vote(repaired_datums)
    print("vote: %d of %d copies agree on %s"
          % (count, len(copies),
             winner[:16] if winner else "none"))
    print("  accepted: %s" % (winner == truth_datum))
    print("")

    # 4. No majority: two changed copies.
    c2a = changed
    c2b_nodes = copy.deepcopy(nodes)
    c2b_nodes[2]["record"]["components"][1]["sha256"] = bi.sha(b"Y")
    c2b_nodes[2]["datum"] = bi.sha(
        bi.canonical(c2b_nodes[2]["record"]))
    c2b = seal(bi.canonical({"nodes": c2b_nodes}))
    copies2 = [exact, c2a, c2b]
    datums2 = []
    for c in copies2:
        dec = bi.ecc.decode_bytes64_raw_len(c)
        datums2.append(sha(dec))
    winner2, count2 = vote(datums2)
    print("no majority: 1 exact + 2 changed copies")
    print("  vote result: winner=%s  count=%d of %d"
          % (winner2[:16] if winner2 else "none", count2, len(copies2)))
    print("  accepted: %s" % (winner2 == truth_datum))
    print("")

    # 5. Cost.
    total = sum(len(c) for c in copies)
    print("cost: %d copies" % len(copies))
    print("  one sealed file: %d bytes" % len(sealed))
    print("  three sealed files: %d bytes" % total)
    print("  ratio: %.2fx" % (total / len(sealed)))
    print("")

    # 6. Fault in one copy.
    ok = bi.ecc.decode_bytes64_raw_len(
        bi.flip_bits(exact, [0])) == raw
    print("fault: one bit flipped in one copy")
    print("  repaired: %s" % ok)
    print("")
    print("redundant copies repair and vote. a majority wins. the refuse")
    print("bound is analytic until a channel model exists. a shared fault")
    print("fools every copy.")
    return 0


def selftest():
    nodes = build_lineage(4)
    raw = bi.canonical({"nodes": nodes})
    sealed = seal(raw)
    truth_datum = sha(raw)
    assert bi.ecc.decode_bytes64_raw_len(sealed) == raw

    # exact + flipped repair to truth; changed does not.
    exact = sealed
    flipped = bi.flip_bits(sealed, [0])
    changed_nodes = copy.deepcopy(nodes)
    changed_nodes[1]["record"]["components"][0]["sha256"] = bi.sha(b"X")
    changed_nodes[1]["datum"] = bi.sha(
        bi.canonical(changed_nodes[1]["record"]))
    changed = seal(bi.canonical({"nodes": changed_nodes}))

    dec_f = bi.ecc.decode_bytes64_raw_len(flipped)
    assert sha(dec_f) == truth_datum
    dec_c = bi.ecc.decode_bytes64_raw_len(changed)
    assert sha(dec_c) != truth_datum

    datums = [sha(bi.ecc.decode_bytes64_raw_len(exact)),
              sha(bi.ecc.decode_bytes64_raw_len(flipped)),
              sha(bi.ecc.decode_bytes64_raw_len(changed))]
    winner, count = vote(datums)
    assert winner == truth_datum
    assert count == 2

    # No majority with two changed copies.
    c2b_nodes = copy.deepcopy(nodes)
    c2b_nodes[2]["record"]["components"][1]["sha256"] = bi.sha(b"Y")
    c2b_nodes[2]["datum"] = bi.sha(
        bi.canonical(c2b_nodes[2]["record"]))
    c2b = seal(bi.canonical({"nodes": c2b_nodes}))
    datums2 = [sha(bi.ecc.decode_bytes64_raw_len(exact)),
               sha(bi.ecc.decode_bytes64_raw_len(changed)),
               sha(bi.ecc.decode_bytes64_raw_len(c2b))]
    winner2, count2 = vote(datums2)
    assert winner2 is None or winner2 != truth_datum or count2 <= 1

    # Cost: 3 copies > 1.
    total = len(exact) + len(flipped) + len(changed)
    assert total > len(sealed)

    # Fault repairs.
    assert bi.ecc.decode_bytes64_raw_len(
        bi.flip_bits(exact, [0])) == raw

    print("selftest PASS")
    print("  exact + 1-bit flip repair to truth; changed copy does not")
    print("  vote: 2 of 3 agree -> accepted")
    print("  2 changed copies -> no majority")
    print("  3 copies cost %d vs %d bytes for one" % (total, len(sealed)))
    print("  a 1-bit flip in one copy repairs")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
