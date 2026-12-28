#!/usr/bin/env python3
"""UID coverage: replay rows and tool calls bound to an occurrence UID.

A replay row that is not bound to an occurrence UID cannot be traced. A
tool call without an occurrence UID cannot be matched. This tool audits a
fixture for unbound rows, duplicate bindings and missing call UIDs.

  row        a replay row: id and optional occurrence_uid
  call       a tool call: id and optional occurrence_uid
  unbound    rows with no occurrence_uid
  duplicate  occurrence_uids used by more than one row
  missing    tool calls with no occurrence_uid
  coverage   fraction of rows that are bound

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


ROWS = [
    {"id": "r1", "uid": "u1"},
    {"id": "r2", "uid": "u2"},
    {"id": "r3", "uid": None},
    {"id": "r4", "uid": "u1"},   # duplicate
    {"id": "r5", "uid": "u3"},
]

CALLS = [
    {"id": "c1", "uid": "u1"},
    {"id": "c2", "uid": None},
    {"id": "c3", "uid": "u3"},
]


def unbound_rows(rows):
    return [r for r in rows if not r.get("uid")]


def duplicate_uids(rows):
    seen = {}
    for r in rows:
        u = r.get("uid")
        if u:
            seen.setdefault(u, []).append(r["id"])
    return {u: ids for u, ids in seen.items() if len(ids) > 1}


def missing_call_uids(calls):
    return [c for c in calls if not c.get("uid")]


def coverage(rows):
    if not rows:
        return 1.0
    bound = sum(1 for r in rows if r.get("uid"))
    return bound / len(rows)


def orphan_uids(rows, calls):
    # uids in rows that no call references
    row_uids = {r.get("uid") for r in rows if r.get("uid")}
    call_uids = {c.get("uid") for c in calls if c.get("uid")}
    return sorted(row_uids - call_uids)


def run():
    print("rows: %d, calls: %d" % (len(ROWS), len(CALLS)))
    print("unbound rows: %d" % len(unbound_rows(ROWS)))
    print("duplicate uid groups: %d" % len(duplicate_uids(ROWS)))
    print("missing call uids: %d" % len(missing_call_uids(CALLS)))
    print("coverage: %.0f%%" % (coverage(ROWS) * 100))
    print("orphan row uids: %s" % orphan_uids(ROWS, CALLS))
    print("")
    print("every replay row and tool call should carry an occurrence uid.")
    return 0


def selftest():
    rows = [
        {"id": "a", "uid": "u1"},
        {"id": "b", "uid": None},
        {"id": "c", "uid": "u1"},
    ]
    calls = [
        {"id": "x", "uid": "u1"},
        {"id": "y", "uid": None},
    ]

    assert len(unbound_rows(rows)) == 1
    assert unbound_rows(rows)[0]["id"] == "b"

    dup = duplicate_uids(rows)
    assert "u1" in dup
    assert len(dup["u1"]) == 2

    assert len(missing_call_uids(calls)) == 1

    assert coverage(rows) == 2 / 3
    assert coverage([]) == 1.0

    assert orphan_uids(rows, calls) == []

    # no duplicates
    rows2 = [{"id": "a", "uid": "u1"}, {"id": "b", "uid": "u2"}]
    assert duplicate_uids(rows2) == {}

    # empty
    assert unbound_rows([]) == []
    assert missing_call_uids([]) == []

    print("selftest PASS")
    print("  unbound rows")
    print("  duplicate uids")
    print("  missing call uids")
    print("  coverage and orphans")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/uid_coverage_identity.py selftest && python3 - <<'PY'
p="tools/uid_coverage_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/uid_coverage_identity.py selftest && echo OK