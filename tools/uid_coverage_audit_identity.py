#!/usr/bin/env python3
"""UID coverage audit: every record needs a UID.

Audits a list of records for UID presence and uniqueness. Reports
coverage (fraction with a UID) and duplicate UIDs.

  record     id, uid (or None)
  coverage   fraction of records with a non-empty uid
  audit      list of problems (empty if full coverage and unique)
  valid      audit returns no problems

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def is_uid(v):
    return isinstance(v, str) and len(v) > 0


def audit(records):
    problems = []
    seen = set()
    missing = 0
    for r in records:
        uid = r.get("uid")
        rid = r.get("id")
        if not is_uid(uid):
            problems.append("missing uid: %s" % rid)
            missing += 1
            continue
        if uid in seen:
            problems.append("duplicate uid: %s" % uid)
        seen.add(uid)
    if missing:
        problems.append("coverage: %d/%d missing"
                        % (missing, len(records)))
    return problems


def coverage(records):
    if not records:
        return 1.0
    have = sum(1 for r in records if is_uid(r.get("uid")))
    return have / len(records)


def valid(records):
    return audit(records) == []


def run():
    records = [
        {"id": "r1", "uid": "u1"},
        {"id": "r2", "uid": None},      # missing
        {"id": "r3", "uid": "u1"},      # duplicate
        {"id": "r4", "uid": "u4"},
    ]
    print("coverage: %.2f" % coverage(records))
    print("problems:")
    for p in audit(records):
        print("  - %s" % p)
    print("valid: %s" % valid(records))
    print("")
    print("every record must carry a unique UID.")
    return 0


def selftest():
    good = [
        {"id": "r1", "uid": "u1"},
        {"id": "r2", "uid": "u2"},
    ]
    assert valid(good)
    assert audit(good) == []
    assert coverage(good) == 1.0

    # missing uid
    bad = [{"id": "r1", "uid": None}]
    assert not valid(bad)
    assert any("missing uid" in p for p in audit(bad))
    assert coverage(bad) == 0.0

    # duplicate uid
    bad2 = [
        {"id": "r1", "uid": "u1"},
        {"id": "r2", "uid": "u1"},
    ]
    assert not valid(bad2)
    assert any("duplicate uid" in p for p in audit(bad2))

    # empty string uid
    bad3 = [{"id": "r1", "uid": ""}]
    assert not valid(bad3)
    assert any("missing uid" in p for p in audit(bad3))

    # non-string uid
    bad4 = [{"id": "r1", "uid": 123}]
    assert not valid(bad4)
    assert any("missing uid" in p for p in audit(bad4))

    # partial coverage
    partial = [
        {"id": "r1", "uid": "u1"},
        {"id": "r2", "uid": None},
    ]
    assert coverage(partial) == 0.5
    assert not valid(partial)

    # empty
    assert valid([])
    assert audit([]) == []
    assert coverage([]) == 1.0

    print("selftest PASS")
    print("  missing, duplicate uid")
    print("  empty/non-string uid")
    print("  partial coverage, empty")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/uid_coverage_audit_identity.py selftest && python3 - <<'PY'
p="tools/uid_coverage_audit_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/uid_coverage_audit_identity.py selftest && echo OK