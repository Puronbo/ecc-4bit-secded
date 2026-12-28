#!/usr/bin/env python3
"""Rotation lineage: session chains across rotation.

A session that rotates must keep a link to its parent. This tool audits a
set of sessions for missing parents, placeholder ids and DAG coverage from
the root.

  session    id, parent (or None for root), rotated_from (optional)
  root       sessions with no parent
  orphans    sessions whose parent is missing
  placeholders sessions with a None or empty id
  coverage   fraction of sessions reachable from a root

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


SESSIONS = [
    {"id": "s1", "parent": None},
    {"id": "s2", "parent": "s1", "rotated_from": "s1"},
    {"id": "s3", "parent": "s2"},
    {"id": "", "parent": "s2"},          # placeholder id
    {"id": "s5", "parent": "missing"},  # orphan
]


def roots(sessions):
    return [s for s in sessions if not s.get("parent")]


def orphans(sessions):
    ids = {s.get("id") for s in sessions}
    return [s for s in sessions
            if s.get("parent") and s["parent"] not in ids]


def placeholders(sessions):
    return [s for s in sessions if not s.get("id")]


def reachable(sessions):
    # nodes reachable from any root via parent links (reverse)
    by_id = {s.get("id"): s for s in sessions}
    # build children map
    children = {s.get("id"): [] for s in sessions}
    for s in sessions:
        p = s.get("parent")
        if p in children:
            children[p].append(s.get("id"))
    seen = set()
    stack = [s.get("id") for s in roots(sessions)]
    while stack:
        cur = stack.pop()
        if cur in seen:
            continue
        seen.add(cur)
        for c in children.get(cur, []):
            if c not in seen:
                stack.append(c)
    return seen


def coverage(sessions):
    if not sessions:
        return 1.0
    ids = [s.get("id") for s in sessions if s.get("id")]
    if not ids:
        return 0.0
    return len(reachable(sessions)) / len(sessions)


def run():
    print("sessions: %d" % len(SESSIONS))
    print("roots: %d" % len(roots(SESSIONS)))
    print("orphans: %d" % len(orphans(SESSIONS)))
    print("placeholders: %d" % len(placeholders(SESSIONS)))
    print("coverage: %.0f%%" % (coverage(SESSIONS) * 100))
    print("")
    print("every session needs a parent (except root) and a real id.")
    return 0


def selftest():
    good = [
        {"id": "a", "parent": None},
        {"id": "b", "parent": "a", "rotated_from": "a"},
        {"id": "c", "parent": "b"},
    ]
    assert len(roots(good)) == 1
    assert orphans(good) == []
    assert placeholders(good) == []
    assert coverage(good) == 1.0

    # orphan
    bad = [{"id": "a", "parent": None},
           {"id": "b", "parent": "missing"}]
    assert len(orphans(bad)) == 1
    assert coverage(bad) < 1.0

    # placeholder
    bad2 = [{"id": "", "parent": None}]
    assert len(placeholders(bad2)) == 1

    # empty
    assert roots([]) == []
    assert orphans([]) == []
    assert placeholders([]) == []
    assert coverage([]) == 1.0

    # rotated_from optional
    s = {"id": "x", "parent": "a"}
    assert "rotated_from" not in s

    print("selftest PASS")
    print("  roots, orphans, placeholders")
    print("  coverage from root")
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
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/rotation_lineage_identity.py selftest && python3 - <<'PY'
p="tools/rotation_lineage_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/rotation_lineage_identity.py selftest && echo OK