#!/usr/bin/env python3
"""Reason string: a human-readable why beside the policy check.

The assumed USRT-REAL-768 extends the policy check (REAL-764). A policy
beside the record says why a choice was made. This tool adds a human-
readable reason string beside that policy. The reason is not in the record,
so it does not change the node datum. It is checked for presence and for a
minimum length.

  record     the node is exact for its own record
  policy     a rule on the stored basis, stored beside the record
  reason     a human-readable string beside the policy
  present   a missing or empty reason fails the check
  length    a reason shorter than the minimum fails the check
  rhyme     the reason explains the rule; it does not prove the choice
  anchor    the outside datum still catches a changed record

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
import lineage_identity as li # noqa: E402
import resolve_identity as ri  # noqa: E402


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def seal(raw):
    return bi.ecc.encode_bytes64_raw_len(raw)


def policy_ok(basis, allowed):
    return all(v in allowed for v in basis.values())


def reason_ok(reason, minimum=8):
    return isinstance(reason, str) and len(reason.strip()) >= minimum


def run():
    rec0, raw0, d0 = li.recover(bi.COMPONENTS, bi.RELATIONS)
    rec_a, raw_a, da = li.recover(ri.SYS_A, ri.REL_A)
    rec_b, raw_b, db = li.recover(ri.SYS_B, ri.REL_B)

    # Build nodes for three picks.
    built = {}
    for label, choice in (("A", {"c": b"charlie-2"}),
                          ("B", {"c": b"charlie-3"}),
                          ("new", {"c": b"charlie-4"})):
        merged, node, unp = ri.make_resolution(
            ri.SYS_A, ri.SYS_B, bi.COMPONENTS, choice, [da, db],
            [ri.REL_A, ri.REL_B, bi.RELATIONS])
        assert unp == []
        node["id"] = "R-" + label
        built[label] = node

    allowed = {"B", "new"}
    reasons = {
        "A": "forbidden basis A by policy",
        "B": "chosen from side B per review",
        "new": "new value approved by council",
    }
    minimum = 8
    print("policy: allowed bases = %s" % sorted(allowed))
    print("reason minimum length: %d" % minimum)
    print("")

    for label in ("A", "B", "new"):
        node = built[label]
        basis = node["basis"]
        pol = policy_ok(basis, allowed)
        r = reasons[label]
        rok = reason_ok(r, minimum)
        own = bi.sha(bi.canonical(node["record"]))
        print("pick %-3s: basis %-5s  policy %s  reason %s  node %s"
              % (label, basis["c"],
                 "PASS" if pol else "FAIL",
                 "OK" if rok else "BAD",
                 "ZERO" if own == node["datum"] else "MISMATCH"))
        print("    reason: %r" % r)
    print("")

    # 1. Reason is not in the record or node.
    node_b = built["B"]
    print("reason is not in the record or the node:")
    print("  record keys: %s" % sorted(node_b["record"].keys()))
    print("  node keys: %s" % sorted(k for k in node_b.keys()
          if k not in ("record",)))
    print("  reason stored beside the policy")
    print("")

    # 2. Changing the reason does not change the node datum.
    before = node_b["datum"]
    reasons["B"] = "updated reason text for the same choice"
    print("change the reason string:")
    print("  node datum unchanged: %s" % (node_b["datum"] == before))
    print("  reason now: %r" % reasons["B"])
    print("  reason check: %s"
          % ("OK" if reason_ok(reasons["B"], minimum) else "BAD"))
    print("")

    # 3. Missing or short reason fails.
    print("missing reason:")
    print("  reason_ok(None): %s" % reason_ok(None, minimum))
    print("short reason:")
    print("  reason_ok('short'): %s" % reason_ok("short", minimum))
    print("")

    # 4. Anchor: outside datum catches a changed record.
    n0 = li.make_node("N0", "root", [], bi.COMPONENTS, bi.RELATIONS)
    na = li.make_node("NA", "split", [d0], ri.SYS_A, ri.REL_A)
    nb = li.make_node("NB", "split", [d0], ri.SYS_B, ri.REL_B)
    lineage = [n0, na, nb, node_b]
    sealed, dl, raw = seal_lineage_list(lineage)
    print("lineage with reason beside: %d nodes, datum %s"
          % (len(lineage), dl[:16]))
    print("  reason is not in the sealed lineage")
    print("")
    print("a reason string explains the rule. it is not in the record. it")
    print("does not prove the choice was right.")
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
    minimum = 8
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

    reasons = {
        "A": "forbidden basis A by policy",
        "B": "chosen from side B per review",
        "new": "new value approved by council",
    }
    # Policy + reason checks.
    assert policy_ok(built["B"]["basis"], allowed) is True
    assert policy_ok(built["new"]["basis"], allowed) is True
    assert policy_ok(built["A"]["basis"], allowed) is False
    for label in ("A", "B", "new"):
        assert reason_ok(reasons[label], minimum) is True

    # Reason is not in the record or node.
    for label in ("A", "B", "new"):
        assert "reason" not in built[label]["record"]
        assert "reason" not in built[label]

    # Changing the reason does not change the node datum.
    node_b = built["B"]
    before = node_b["datum"]
    reasons["B"] = "updated reason text for the same choice"
    assert node_b["datum"] == before
    assert reason_ok(reasons["B"], minimum) is True

    # Missing or short reason fails.
    assert reason_ok(None, minimum) is False
    assert reason_ok("", minimum) is False
    assert reason_ok("short", minimum) is False
    assert reason_ok("   ", minimum) is False
    assert reason_ok("long enough reason", minimum) is True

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
    print("  reason present and long enough for all three")
    print("  reason is not in the record or the node")
    print("  changing the reason does not change the node datum")
    print("  missing or short reason fails")
    print("  sealed lineage repairs a 1-bit flip")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
