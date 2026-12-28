#!/usr/bin/env python3
"""Repair-set diversity: audit local repair groups.

For each symbol, a repair group is a set of storage nodes used to
rebuild it. A group is diverse when no two of its nodes share a
failure domain. This tool counts diverse groups per symbol and flags
symbols with fewer than the required minimum.

  domains    mapping node -> failure domain
  groups     mapping symbol -> list of repair groups
  min_groups minimum diverse groups per symbol
  diverse    True if a group has no shared failure domain
  flagged    True if diverse count < min_groups

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def diverse_group(group, domains):
    """True if no two nodes share a failure domain."""
    seen = set()
    for node in group:
        d = domains[node]
        if d in seen:
            return False
        seen.add(d)
    return True


def valid_groups(groups, domains):
    return [g for g in groups if diverse_group(g, domains)]


def audit(groups_by_symbol, domains, min_groups=2):
    result = {}
    for sym, groups in groups_by_symbol.items():
        vg = valid_groups(groups, domains)
        result[sym] = {
            "total": len(groups),
            "diverse": len(vg),
            "flagged": len(vg) < min_groups,
            "invalid": [g for g in groups if g not in vg],
        }
    return result


def flagged_symbols(result):
    return [s for s, r in result.items() if r["flagged"]]


def run():
    domains = {"n0": "d0", "n1": "d1", "n2": "d0",
               "n3": "d2", "n4": "d3"}
    groups = {
        "s0": [["n0", "n1"], ["n2", "n3"]],
        "s1": [["n0", "n2"], ["n1", "n3"]],
        "s2": [["n0", "n1", "n3"]],
    }
    res = audit(groups, domains, min_groups=2)
    for sym in sorted(res):
        r = res[sym]
        print("%s: diverse=%d/%d flagged=%s"
              % (sym, r["diverse"], r["total"], r["flagged"]))
        if r["invalid"]:
            print("  invalid: %s" % r["invalid"])
    print("")
    print("flagged: %s" % flagged_symbols(res))
    return 0


def selftest():
    domains = {"a": "d0", "b": "d1", "c": "d0",
               "d": "d2"}
    # diverse group
    assert diverse_group(["a", "b"], domains) is True
    # shared domain
    assert diverse_group(["a", "c"], domains) is False
    # empty group is diverse
    assert diverse_group([], domains) is True
    groups = {"x": [["a", "b"], ["a", "c"], ["b", "d"]]}
    vg = valid_groups(groups["x"], domains)
    assert vg == [["a", "b"], ["b", "d"]]
    res = audit(groups, domains, min_groups=2)
    assert res["x"]["total"] == 3
    assert res["x"]["diverse"] == 2
    assert res["x"]["flagged"] is False
    assert res["x"]["invalid"] == [["a", "c"]]
    # flagged when too few
    res2 = audit({"y": [["a", "c"]]}, domains, min_groups=2)
    assert res2["y"]["flagged"] is True
    assert flagged_symbols(res2) == ["y"]
    # all diverse
    res3 = audit({"z": [["a", "b"], ["b", "d"]]}, domains, min_groups=1)
    assert res3["z"]["flagged"] is False

    print("selftest PASS")
    print("  diverse groups, invalid, flagged")
    print("  audit counts, min groups")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())

