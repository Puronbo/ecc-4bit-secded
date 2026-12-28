#!/usr/bin/env python3
"""Frontier lineage: ownership and coverage of a frontier set.

A frontier set groups entries under owners. This tool audits frontiers for
missing owners, orphan entries and orphan children.

  frontier   id, owner, parent (or None)
  entry      id, frontier_id
  audit      list of problems (empty if valid)
  valid      audit returns no problems

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def audit(frontiers, entries):
    problems = []
    fmap = {f["id"]: f for f in frontiers}

    # duplicate frontier ids
    seen = set()
    for f in frontiers:
        if f["id"] in seen:
            problems.append("duplicate frontier id: %s" % f["id"])
        seen.add(f["id"])

    for f in frontiers:
        if not f.get("owner"):
            problems.append("missing owner: %s" % f["id"])
        parent = f.get("parent")
        if parent is not None and parent not in fmap:
            problems.append("orphan frontier: %s" % f["id"])

    for e in entries:
        if e["frontier_id"] not in fmap:
            problems.append("orphan entry: %s" % e["id"])

    return problems


def valid(frontiers, entries):
    return audit(frontiers, entries) == []


def run():
    frontiers = [
        {"id": "f1", "owner": "alice", "parent": None},
        {"id": "f2", "owner": "bob", "parent": "f1"},
        {"id": "f3", "owner": None, "parent": "f1"},   # missing owner
        {"id": "f4", "owner": "carol", "parent": "nope"},  # orphan
    ]
    entries = [
        {"id": "e1", "frontier_id": "f1"},
        {"id": "e2", "frontier_id": "missing"},  # orphan entry
    ]
    print("problems:")
    for p in audit(frontiers, entries):
        print("  - %s" % p)
    print("valid: %s" % valid(frontiers, entries))
    print("")
    print("every frontier needs an owner and a known parent.")
    return 0


def selftest():
    good_f = [
        {"id": "f1", "owner": "alice", "parent": None},
        {"id": "f2", "owner": "bob", "parent": "f1"},
    ]
    good_e = [{"id": "e1", "frontier_id": "f1"}]
    assert valid(good_f, good_e)
    assert audit(good_f, good_e) == []

    # missing owner
    bad = [{"id": "f1", "owner": None, "parent": None}]
    assert not valid(bad, [])
    assert any("missing owner" in p for p in audit(bad, []))

    # orphan frontier
    bad2 = [{"id": "f1", "owner": "a", "parent": "nope"}]
    assert not valid(bad2, [])
    assert any("orphan frontier" in p for p in audit(bad2, []))

    # orphan entry
    assert not valid(good_f, [{"id": "e", "frontier_id": "nope"}])
    assert any("orphan entry" in p for p in audit(good_f,
              [{"id": "e", "frontier_id": "nope"}]))

    # duplicate frontier id
    dup = [
        {"id": "f1", "owner": "a", "parent": None},
        {"id": "f1", "owner": "b", "parent": None},
    ]
    assert not valid(dup, [])
    assert any("duplicate frontier id" in p for p in audit(dup, []))

    # empty
    assert valid([], [])
    assert audit([], []) == []

    print("selftest PASS")
    print("  missing owner, orphan frontier")
    print("  orphan entry, duplicate id")
    print("  empty set")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/frontier_lineage_identity.py selftest && python3 - <<'PY'
p="tools/frontier_lineage_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/frontier_lineage_identity.py selftest && echo OK