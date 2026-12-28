#!/usr/bin/env python3
"""History audit: revoke must be last.

In a key's history, revocation must be the final event. No operation may
follow a revocation. This tool audits that.

  event      key_id, kind, time
  audit      list of problems (empty if valid)
  valid      audit returns no problems

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def audit(events):
    problems = []
    if not events:
        return problems

    by_key = {}
    for e in events:
        by_key.setdefault(e["key_id"], []).append(e)

    for key_id, evs in by_key.items():
        evs_sorted = sorted(evs, key=lambda e: e["time"])
        # find first revoke
        revoke_idx = None
        for i, e in enumerate(evs_sorted):
            if e["kind"] == "revoke":
                revoke_idx = i
                break
        if revoke_idx is None:
            continue  # no revoke; ok
        # any event after revoke?
        for e in evs_sorted[revoke_idx + 1:]:
            problems.append("event after revoke: %s %s"
                            % (key_id, e["kind"]))
        # revoke must be last
        if revoke_idx != len(evs_sorted) - 1:
            problems.append("revoke not last: %s" % key_id)
        # multiple revokes
        revokes = [e for e in evs_sorted if e["kind"] == "revoke"]
        if len(revokes) > 1:
            problems.append("multiple revokes: %s" % key_id)

    return problems


def valid(events):
    return audit(events) == []


def run():
    events = [
        {"key_id": "k1", "kind": "register", "time": 1},
        {"key_id": "k1", "kind": "use", "time": 2},
        {"key_id": "k1", "kind": "revoke", "time": 3},
        {"key_id": "k1", "kind": "use", "time": 4},   # after revoke
    ]
    print("problems:")
    for p in audit(events):
        print("  - %s" % p)
    print("valid: %s" % valid(events))
    print("")
    print("revocation must be the final event.")
    return 0


def selftest():
    good = [
        {"key_id": "k1", "kind": "register", "time": 1},
        {"key_id": "k1", "kind": "use", "time": 2},
        {"key_id": "k1", "kind": "revoke", "time": 3},
    ]
    assert valid(good)
    assert audit(good) == []

    # event after revoke
    bad = [
        {"key_id": "k1", "kind": "register", "time": 1},
        {"key_id": "k1", "kind": "revoke", "time": 2},
        {"key_id": "k1", "kind": "use", "time": 3},
    ]
    assert not valid(bad)
    assert any("event after revoke" in p for p in audit(bad))
    assert any("revoke not last" in p for p in audit(bad))

    # multiple revokes
    bad2 = [
        {"key_id": "k1", "kind": "register", "time": 1},
        {"key_id": "k1", "kind": "revoke", "time": 2},
        {"key_id": "k1", "kind": "revoke", "time": 3},
    ]
    assert not valid(bad2)
    assert any("multiple revokes" in p for p in audit(bad2))

    # no revoke: ok
    ok = [
        {"key_id": "k1", "kind": "register", "time": 1},
        {"key_id": "k1", "kind": "use", "time": 2},
    ]
    assert valid(ok)

    # revoke as only event
    ok2 = [{"key_id": "k1", "kind": "revoke", "time": 1}]
    assert valid(ok2)

    # multiple keys independent
    multi = [
        {"key_id": "a", "kind": "register", "time": 1},
        {"key_id": "a", "kind": "revoke", "time": 2},
        {"key_id": "b", "kind": "register", "time": 3},
        {"key_id": "b", "kind": "use", "time": 4},
    ]
    assert valid(multi)

    # empty
    assert valid([])
    assert audit([]) == []

    print("selftest PASS")
    print("  event after revoke")
    print("  revoke not last")
    print("  multiple revokes")
    print("  no revoke, multi-key, empty")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/history_audit_identity.py selftest && python3 - <<'PY'
p="tools/history_audit_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/history_audit_identity.py selftest && echo OK