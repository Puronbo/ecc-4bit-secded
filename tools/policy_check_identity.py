#!/usr/bin/env python3
"""Policy check: a rule for why, stored beside the record.

The assumed USRT-REAL-764 follows the resolve work (REAL-727, 728). A
record says what was chosen. A policy check beside it says why: a rule on
the stored basis. The rule is not inside the record, so it does not change
the node datum. It proves the rule, not the choice.

  record     the node is exact for its own record (what was chosen)
  basis      where each chosen value came from: A, B, or new
  policy     a rule on the basis, stored beside the record
  pass      a basis that fits the rule passes the policy check
  fail      a basis that breaks the rule fails the policy check
  rhyme     the policy proves the rule, not that the choice was right
  anchor    the outside datum still catches a changed record or basis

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
import resolve_identity as ri  # noqa: E402


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def seal(raw):
    return bi.ecc.encode_bytes64_raw_len(raw)


def policy_ok(basis, allowed):
    """Return True if every basis value is in the allowed set."""
    return all(v in allowed for v in basis.values())


def run():
    rec0, raw0, d0 = li.recover(bi.COMPONENTS, bi.RELATIONS)
    rec_a, raw_a, da = li.recover(ri.SYS_A, ri.REL_A)
    rec_b, raw_b, db = li.recover(ri.SYS_B, ri.REL_B)

    picks = [
        ("A", {"c": b"charlie-2"}, {"c": "A"}),
        ("B", {"c": b"charlie-3"}, {"c": "B"}),
        ("new", {"c": b"charlie-4"}, {"c": "new"}),
    ]
    # Build a node for each pick.
    nodes = []
    for label, choice, _ in picks:
        merged, node, unp = ri.make_resolution(
            ri.SYS_A, ri.SYS_B, bi.COMPONENTS, choice, [da, db],
            [ri.REL_A, ri.REL_B, bi.RELATIONS])
        assert unp == []
        node["id"] = "R-" + label
        nodes.append((label, choice, node))

    # Policy: only B or new is allowed (A is forbidden).
    allowed = {"B", "new"}
    print("policy: allowed bases = %s" % sorted(allowed))
    print("")

    for label, choice, node in nodes:
        basis = node["basis"]
        ok = policy_ok(basis, allowed)
        own = bi.sha(bi.canonical(node["record"]))
        print("pick %-3s: basis %-5s  node check %s  policy %s"
              % (label, basis["c"],
                 "ZERO" if own == node["datum"] else "MISMATCH",
                 "PASS" if ok else "FAIL"))
    print("")

    # 1. Policy is not in the record.
    node_b = nodes[1][2]
    print("policy is not in the record:")
    print("  record keys: %s" % sorted(node_b["record"].keys()))
    print("  policy stored beside: allowed = %s" % sorted(allowed))
    print("  node datum does not include the policy")
    print("")

    # 2. Changing the policy does not change the node datum.
    allowed2 = {"A", "B", "new"}
    print("change the policy (allow A too):")
    print("  node datum unchanged: %s" % (bi.sha(
        bi.canonical(node_b["record"])) == node_b["datum"]))
    print("  new policy result for B: %s"
          % ("PASS" if policy_ok(node_b["basis"], allowed2) else "FAIL"))
    print("")

    # 3. Changing the basis passes the node check but may fail policy.
    variant = copy.deepcopy(node_b)
    variant["basis"] = {"c": "A"}
    variant["choice"] = {"c": "charlie-2"}
    variant["record"]["components"][2]["sha256"] = bi.sha(b"charlie-2")
    variant["datum"] = bi.sha(bi.canonical(variant["record"]))
    print("change basis to A (with matching record and datum):")
    own_v = bi.sha(bi.canonical(variant["record"]))
    print("  node check: %s"
          % ("ZERO" if own_v == variant["datum"] else "MISMATCH"))
    print("  policy with original rule: %s"
          % ("PASS" if policy_ok(variant["basis"], allowed) else "FAIL"))
    print("  the policy catches a basis the rule forbids, even though the")
    print("  node is exact for its own record.")
    print("")

    # 4. Anchor: outside datum catches a changed record.
    n0 = li.make_node("N0", "root", [], bi.COMPONENTS, bi.RELATIONS)
    na = li.make_node("NA", "split", [d0], ri.SYS_A, ri.REL_A)
    nb = li.make_node("NB", "split", [d0], ri.SYS_B, ri.REL_B)
    lineage = [n0, na, nb, node_b]
    sealed, dl, raw = seal_lineage_list(lineage)
    print("lineage with policy beside: %d nodes, datum %s"
          % (len(lineage), dl[:16]))
    print("  policy is not in the sealed lineage; it lives beside it.")
    print("")
    print("a record says what was chosen. a policy beside it says why.")
    print("the policy proves the rule, not that the choice was right.")
    return 0


def seal_lineage_list(nodes):
    raw = bi.canonical({"nodes": nodes})
    sealed = seal(raw)
    return sealed, sha(raw), raw


def selftest():
    rec0, raw0, d0 = li.recover(bi.COMPONENTS, bi.RELATIONS)
    rec_a, raw_a, da = li.recover(ri.SYS_A, ri.REL_A)
    rec_b, raw_b, db = li.recover(ri.SYS_B, ri.REL_B)

    allowed = {"B", "new"}
    # Build nodes for all three picks.
    built = {}
    for label, choice in (("A", {"c": b"charlie-2"}),
                          ("B", {"c": b"charlie-3"}),
                          ("new", {"c": b"charlie-4"})):
        merged, node, unp = ri.make_resolution(
            ri.SYS_A, ri.SYS_B, bi.COMPONENTS, choice, [da, db],
            [ri.REL_A, ri.REL_B, bi.RELATIONS])
        assert unp == []
        assert bi.sha(bi.canonical(node["record"])) == node["datum"]
        built[label] = node

    # Policy passes only for B and new.
    assert policy_ok(built["B"]["basis"], allowed) is True
    assert policy_ok(built["new"]["basis"], allowed) is True
    assert policy_ok(built["A"]["basis"], allowed) is False

    # Policy is not in the record.
    assert "policy" not in built["B"]["record"]
    assert "policy" not in built["B"]

    # Changing the policy does not change the node datum.
    node_b = built["B"]
    before = node_b["datum"]
    allowed2 = {"A", "B", "new"}
    assert policy_ok(node_b["basis"], allowed2) is True
    assert node_b["datum"] == before

    # Changing the basis with a matching record keeps the node exact,
    # but the original policy fails.
    variant = copy.deepcopy(node_b)
    variant["basis"] = {"c": "A"}
    variant["choice"] = {"c": "charlie-2"}
    variant["record"]["components"][2]["sha256"] = bi.sha(b"charlie-2")
    variant["datum"] = bi.sha(bi.canonical(variant["record"]))
    assert bi.sha(bi.canonical(variant["record"])) == variant["datum"]
    assert policy_ok(variant["basis"], allowed) is False

    # Anchor: sealed lineage.
    n0 = li.make_node("N0", "root", [], bi.COMPONENTS, bi.RELATIONS)
    na = li.make_node("NA", "split", [d0], ri.SYS_A, ri.REL_A)
    nb = li.make_node("NB", "split", [d0], ri.SYS_B, ri.REL_B)
    lineage = [n0, na, nb, node_b]
    sealed, dl, raw = seal_lineage_list(lineage)
    assert bi.ecc.decode_bytes64_raw_len(sealed) == raw
    assert sha(raw) == dl
    assert bi.ecc.decode_bytes64_raw_len(bi.flip_bits(sealed, [0])) == raw

    print("selftest PASS")
    print("  policy passes for B and new, fails for A")
    print("  policy is not in the record or the node")
    print("  changing the policy does not change the node datum")
    print("  a basis change keeps the node exact but fails the policy")
    print("  the sealed lineage repairs a 1-bit flip")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
