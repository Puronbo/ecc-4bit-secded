#!/usr/bin/env python3
"""Ref integrity: cross-record references resolve.

Records may reference other records by id. This tool audits that every
reference resolves to an existing record.

  record     id, refs (list of ids)
  audit      list of problems (empty if valid)
  valid      audit returns no problems
  dangling   references that do not resolve

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def dangling(records):
    ids = {r["id"] for r in records}
    result = []
    for r in records:
        for ref in r.get("refs", []):
            if ref not in ids:
                result.append((r["id"], ref))
    return result


def audit(records):
    problems = []
    ids = {r["id"] for r in records}

    # duplicate ids
    seen = set()
    for r in records:
        if r["id"] in seen:
            problems.append("duplicate id: %s" % r["id"])
        seen.add(r["id"])

    for src, ref in dangling(records):
        problems.append("dangling ref: %s -> %s" % (src, ref))

    # self-reference
    for r in records:
        if r["id"] in r.get("refs", []):
            problems.append("self reference: %s" % r["id"])

    return problems


def valid(records):
    return audit(records) == []


def run():
    records = [
        {"id": "a", "refs": ["b"]},
        {"id": "b", "refs": ["c"]},
        {"id": "c", "refs": ["missing"]},   # dangling
        {"id": "d", "refs": ["d"]},          # self ref
        {"id": "a", "refs": []},             # duplicate id
    ]
    print("problems:")
    for p in audit(records):
        print("  - %s" % p)
    print("valid: %s" % valid(records))
    print("dangling: %s" % dangling(records))
    print("")
    print("every reference must resolve; no self references.")
    return 0


def selftest():
    good = [
        {"id": "a", "refs": ["b"]},
        {"id": "b", "refs": ["c"]},
        {"id": "c", "refs": []},
    ]
    assert valid(good)
    assert audit(good) == []
    assert dangling(good) == []

    # dangling
    bad = [
        {"id": "a", "refs": ["missing"]},
    ]
    assert not valid(bad)
    assert any("dangling ref" in p for p in audit(bad))
    assert dangling(bad) == [("a", "missing")]

    # self reference
    bad2 = [{"id": "a", "refs": ["a"]}]
    assert not valid(bad2)
    assert any("self reference" in p for p in audit(bad2))

    # duplicate id
    bad3 = [
        {"id": "a", "refs": []},
        {"id": "a", "refs": []},
    ]
    assert not valid(bad3)
    assert any("duplicate id" in p for p in audit(bad3))

    # no refs field
    ok = [{"id": "x"}, {"id": "y", "refs": ["x"]}]
    assert valid(ok)

    # empty
    assert valid([])
    assert audit([]) == []
    assert dangling([]) == []

    print("selftest PASS")
    print("  dangling, self ref, duplicate")
    print("  no refs field, empty")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/ref_integrity_identity.py selftest && python3 - <<'PY'
p="tools/ref_integrity_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/ref_integrity_identity.py selftest && echo OK