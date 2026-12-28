#!/usr/bin/env python3
"""Invariant audit: ledger invariants.

A ledger must satisfy basic invariants: unique ids, required fields
present, parent links resolve, and lifecycle ordering (register before
revoke). This tool audits them.

  record     id, parent_id (or None), kind, time
  audit      list of problems (empty if valid)
  valid      audit returns no problems

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


REQUIRED = ("id", "kind", "time")


def audit(records):
    problems = []
    ids = {r.get("id") for r in records if r.get("id") is not None}

    # duplicate ids
    seen = set()
    for r in records:
        rid = r.get("id")
        if rid in seen:
            problems.append("duplicate id: %s" % rid)
        seen.add(rid)

    for r in records:
        rid = r.get("id")
        # required fields
        for f in REQUIRED:
            if f not in r or r.get(f) is None:
                problems.append("missing %s: %s" % (f, rid))
        # parent resolves
        parent = r.get("parent_id")
        if parent is not None and parent not in ids:
            problems.append("broken parent: %s -> %s" % (rid, parent))
        if parent == rid:
            problems.append("self parent: %s" % rid)

    # lifecycle: revoke must have a register at or before its time
    registers = [r for r in records if r.get("kind") == "register"]
    reg_times = [r.get("time", 0) for r in registers]
    for r in records:
        if r.get("kind") == "revoke":
            if not reg_times or r.get("time", 0) < min(reg_times):
                problems.append("revoke without register: %s" % r.get("id"))

    return problems


def valid(records):
    return audit(records) == []


def run():
    records = [
        {"id": "r1", "parent_id": None, "kind": "register", "time": 1},
        {"id": "r2", "parent_id": "r1", "kind": "revoke", "time": 5},
        {"id": "r3", "parent_id": "missing", "kind": "revoke", "time": 2},  # broken + revoke
        {"id": "r1", "parent_id": None, "kind": "register", "time": 1},     # duplicate
    ]
    print("problems:")
    for p in audit(records):
        print("  - %s" % p)
    print("valid: %s" % valid(records))
    print("")
    print("invariants: unique ids, fields, parents, lifecycle.")
    return 0


def selftest():
    good = [
        {"id": "r1", "parent_id": None, "kind": "register", "time": 1},
        {"id": "r2", "parent_id": "r1", "kind": "revoke", "time": 5},
    ]
    assert valid(good)
    assert audit(good) == []

    # duplicate id
    bad = [
        {"id": "r1", "parent_id": None, "kind": "register", "time": 1},
        {"id": "r1", "parent_id": None, "kind": "register", "time": 2},
    ]
    assert not valid(bad)
    assert any("duplicate id" in p for p in audit(bad))

    # missing field
    bad2 = [{"parent_id": None, "kind": "register", "time": 1}]
    assert not valid(bad2)
    assert any("missing id" in p for p in audit(bad2))

    # broken parent
    bad3 = [{"id": "r1", "parent_id": "nope", "kind": "register", "time": 1}]
    assert not valid(bad3)
    assert any("broken parent" in p for p in audit(bad3))

    # self parent
    bad4 = [{"id": "r1", "parent_id": "r1", "kind": "register", "time": 1}]
    assert not valid(bad4)
    assert any("self parent" in p for p in audit(bad4))

    # revoke without register
    bad5 = [{"id": "r1", "parent_id": None, "kind": "revoke", "time": 5}]
    assert not valid(bad5)
    assert any("revoke without register" in p for p in audit(bad5))

    # empty
    assert valid([])
    assert audit([]) == []

    print("selftest PASS")
    print("  duplicate, missing field")
    print("  broken/self parent")
    print("  revoke without register, empty")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/invariant_audit_identity.py selftest && python3 - <<'PY'
p="tools/invariant_audit_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/invariant_audit_identity.py selftest && echo OK