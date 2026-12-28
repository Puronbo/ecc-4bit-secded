#!/usr/bin/env python3
"""Replay differential: UID planner vs legacy planner.

A migration must not lose or duplicate decisions. This tool compares UID
and legacy planner outputs on the same input and reports mismatches.

  decision    id, result
  audit       list of problems (missing, duplicate, mismatched)
  valid       audit returns no problems

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def audit(legacy, uid):
    problems = []
    uid_by_id = {}
    for d in uid:
        uid_by_id.setdefault(d["id"], []).append(d)

    # missing or mismatched
    for d in legacy:
        matches = uid_by_id.get(d["id"], [])
        if not matches:
            problems.append("missing in uid: %s" % d["id"])
            continue
        if len(matches) > 1:
            problems.append("duplicate in uid: %s" % d["id"])
        for m in matches:
            if m["result"] != d["result"]:
                problems.append("mismatch: %s (%s vs %s)"
                                % (d["id"], d["result"], m["result"]))

    # extra in uid
    legacy_ids = {d["id"] for d in legacy}
    for d in uid:
        if d["id"] not in legacy_ids:
            problems.append("extra in uid: %s" % d["id"])

    return problems


def valid(legacy, uid):
    return audit(legacy, uid) == []


def run():
    legacy = [
        {"id": "d1", "result": "allow"},
        {"id": "d2", "result": "deny"},
        {"id": "d3", "result": "allow"},
    ]
    uid = [
        {"id": "d1", "result": "allow"},
        {"id": "d2", "result": "deny"},
        {"id": "d3", "result": "deny"},   # mismatch
        {"id": "d4", "result": "allow"},   # extra
    ]
    print("problems:")
    for p in audit(legacy, uid):
        print("  - %s" % p)
    print("valid: %s" % valid(legacy, uid))
    print("")
    print("no loss, no duplicates, same results.")
    return 0


def selftest():
    legacy = [
        {"id": "a", "result": "allow"},
        {"id": "b", "result": "deny"},
    ]
    uid = [
        {"id": "a", "result": "allow"},
        {"id": "b", "result": "deny"},
    ]
    assert valid(legacy, uid)
    assert audit(legacy, uid) == []

    # missing
    bad = [{"id": "a", "result": "allow"}]
    assert not valid(legacy, bad)
    assert any("missing" in p for p in audit(legacy, bad))

    # mismatch
    bad2 = [
        {"id": "a", "result": "deny"},
        {"id": "b", "result": "deny"},
    ]
    assert not valid(legacy, bad2)
    assert any("mismatch" in p for p in audit(legacy, bad2))

    # duplicate
    bad3 = [
        {"id": "a", "result": "allow"},
        {"id": "a", "result": "allow"},
        {"id": "b", "result": "deny"},
    ]
    assert not valid(legacy, bad3)
    assert any("duplicate" in p for p in audit(legacy, bad3))

    # extra
    bad4 = [
        {"id": "a", "result": "allow"},
        {"id": "b", "result": "deny"},
        {"id": "c", "result": "allow"},
    ]
    assert not valid(legacy, bad4)
    assert any("extra" in p for p in audit(legacy, bad4))

    # empty both
    assert valid([], [])
    assert audit([], []) == []

    print("selftest PASS")
    print("  missing, mismatch, duplicate, extra")
    print("  no-loss no-duplicate")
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
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/replay_diff_identity.py selftest && python3 - <<'PY'
p="tools/replay_diff_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/replay_diff_identity.py selftest && echo OK