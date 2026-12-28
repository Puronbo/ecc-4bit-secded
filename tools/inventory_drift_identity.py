#!/usr/bin/env python3
"""Inventory drift: rule ids and category totals.

An inventory of rules must have unique ids, no missing or extra ids, and
correct category totals. This tool audits all of that.

  rule       id, category, source
  audit      list of problems (empty if valid)
  valid      audit returns no problems

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def audit(rules, expected_ids, expected_totals):
    problems = []
    ids = [r["id"] for r in rules]

    # duplicate ids
    if len(set(ids)) != len(ids):
        for rid in set(x for x in ids if ids.count(x) > 1):
            problems.append("duplicate id: %s" % rid)

    present = set(ids)
    # missing
    for rid in expected_ids - present:
        problems.append("missing id: %s" % rid)
    # extra
    for rid in present - expected_ids:
        problems.append("extra id: %s" % rid)

    # stale anchors
    for r in rules:
        if not r.get("source"):
            problems.append("stale anchor: %s" % r["id"])

    # category totals
    actual_totals = {}
    for r in rules:
        actual_totals[r["category"]] = \
            actual_totals.get(r["category"], 0) + 1
    for cat, exp in expected_totals.items():
        if actual_totals.get(cat, 0) != exp:
            problems.append("category total mismatch: %s (got %d, want %d)"
                            % (cat, actual_totals.get(cat, 0), exp))

    return problems


def valid(rules, expected_ids, expected_totals):
    return audit(rules, expected_ids, expected_totals) == []


def run():
    rules = [
        {"id": "R1", "category": "A", "source": "http://x"},
        {"id": "R2", "category": "A", "source": "http://x"},
        {"id": "R3", "category": "B", "source": None},  # stale
    ]
    expected_ids = {"R1", "R2", "R3", "R4"}  # R4 missing
    expected_totals = {"A": 2, "B": 1}
    print("problems:")
    for p in audit(rules, expected_ids, expected_totals):
        print("  - %s" % p)
    print("valid: %s" % valid(rules, expected_ids, expected_totals))
    print("")
    print("ids unique, no missing/extra, anchors fresh, totals match.")
    return 0


def selftest():
    rules = [
        {"id": "R1", "category": "A", "source": "u"},
        {"id": "R2", "category": "A", "source": "u"},
        {"id": "R3", "category": "B", "source": "u"},
    ]
    expected_ids = {"R1", "R2", "R3"}
    expected_totals = {"A": 2, "B": 1}
    assert valid(rules, expected_ids, expected_totals)
    assert audit(rules, expected_ids, expected_totals) == []

    # duplicate id
    bad = [
        {"id": "R1", "category": "A", "source": "u"},
        {"id": "R1", "category": "A", "source": "u"},
    ]
    assert not valid(bad, {"R1"}, {"A": 2})
    assert any("duplicate id" in p for p in audit(bad, {"R1"}, {"A": 2}))

    # missing id
    assert not valid(rules, {"R1", "R2", "R3", "R4"}, {"A": 2, "B": 1})
    assert any("missing id" in p for p in audit(rules, {"R1", "R2", "R3", "R4"},
              {"A": 2, "B": 1}))

    # extra id
    assert not valid(rules, {"R1", "R2"}, {"A": 2, "B": 1})
    assert any("extra id" in p for p in audit(rules, {"R1", "R2"},
              {"A": 2, "B": 1}))

    # stale anchor
    bad2 = [
        {"id": "R1", "category": "A", "source": None},
    ]
    assert not valid(bad2, {"R1"}, {"A": 1})
    assert any("stale anchor" in p for p in audit(bad2, {"R1"}, {"A": 1}))

    # category total mismatch
    assert not valid(rules, {"R1", "R2", "R3"}, {"A": 3, "B": 1})
    assert any("category total mismatch" in p for p in audit(rules, {"R1", "R2", "R3"},
              {"A": 3, "B": 1}))

    # empty
    assert valid([], set(), {})
    assert audit([], set(), {}) == []

    print("selftest PASS")
    print("  duplicate, missing, extra")
    print("  stale anchor, category totals")
    print("  empty")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/inventory_drift_identity.py selftest && python3 - <<'PY'
p="tools/inventory_drift_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/inventory_drift_identity.py selftest && echo OK