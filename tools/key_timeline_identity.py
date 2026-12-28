#!/usr/bin/env python3
"""Key timeline: registration, rotation, revocation order.

A key's lifecycle events must occur in a valid order: register, then
rotate, then revoke. This tool audits a list of key events for ordering,
duplicates and missing registration.

  event      key_id, kind (register/rotate/revoke), time
  audit      list of problems (empty if valid)
  valid      audit returns no problems

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


KINDS = ("register", "rotate", "revoke")
ORDER = {"register": 0, "rotate": 1, "revoke": 2}


def audit(events):
    problems = []
    if not events:
        return problems

    # unknown kind
    for e in events:
        if e["kind"] not in KINDS:
            problems.append("unknown kind: %s" % e["kind"])

    # duplicate events (same key + kind)
    seen = set()
    for e in events:
        key = (e["key_id"], e["kind"])
        if key in seen:
            problems.append("duplicate event: %s %s" % (e["key_id"], e["kind"]))
        seen.add(key)

    # per-key ordering
    by_key = {}
    for e in events:
        by_key.setdefault(e["key_id"], []).append(e)
    for key_id, evs in by_key.items():
        evs_sorted = sorted(evs, key=lambda e: e["time"])
        # must start with register
        if not evs_sorted or evs_sorted[0]["kind"] != "register":
            problems.append("missing register: %s" % key_id)
        # kinds must be in non-decreasing order rank
        ranks = [ORDER.get(e["kind"], 99) for e in evs_sorted]
        if ranks != sorted(ranks):
            problems.append("bad order: %s" % key_id)
        # times must be non-decreasing
        times = [e["time"] for e in evs_sorted]
        if times != sorted(times):
            problems.append("time not increasing: %s" % key_id)
        # revoke implies register exists (already checked)
    return problems


def valid(events):
    return audit(events) == []


def run():
    events = [
        {"key_id": "k1", "kind": "register", "time": 1},
        {"key_id": "k1", "kind": "rotate", "time": 5},
        {"key_id": "k1", "kind": "revoke", "time": 10},
        {"key_id": "k2", "kind": "rotate", "time": 2},   # missing register
        {"key_id": "k2", "kind": "revoke", "time": 1},   # bad time
    ]
    print("problems:")
    for p in audit(events):
        print("  - %s" % p)
    print("valid: %s" % valid(events))
    print("")
    print("register, then rotate, then revoke.")
    return 0


def selftest():
    good = [
        {"key_id": "k1", "kind": "register", "time": 1},
        {"key_id": "k1", "kind": "rotate", "time": 5},
        {"key_id": "k1", "kind": "revoke", "time": 10},
    ]
    assert valid(good)
    assert audit(good) == []

    # missing register
    bad = [{"key_id": "k1", "kind": "rotate", "time": 5}]
    assert not valid(bad)
    assert any("missing register" in p for p in audit(bad))

    # bad order (revoke before rotate)
    bad2 = [
        {"key_id": "k1", "kind": "register", "time": 1},
        {"key_id": "k1", "kind": "revoke", "time": 2},
        {"key_id": "k1", "kind": "rotate", "time": 3},
    ]
    assert not valid(bad2)
    assert any("bad order" in p for p in audit(bad2))

    # duplicate event
    bad3 = [
        {"key_id": "k1", "kind": "register", "time": 1},
        {"key_id": "k1", "kind": "register", "time": 2},
    ]
    assert not valid(bad3)
    assert any("duplicate event" in p for p in audit(bad3))

    # unknown kind
    bad4 = [{"key_id": "k1", "kind": "bogus", "time": 1}]
    assert not valid(bad4)
    assert any("unknown kind" in p for p in audit(bad4))

    # time not increasing
    bad5 = [
        {"key_id": "k1", "kind": "register", "time": 5},
        {"key_id": "k1", "kind": "rotate", "time": 3},
    ]
    assert not valid(bad5)
    assert any("time not increasing" in p for p in audit(bad5))

    # empty
    assert valid([])
    assert audit([]) == []

    # multiple keys independent
    multi = [
        {"key_id": "a", "kind": "register", "time": 1},
        {"key_id": "b", "kind": "register", "time": 2},
    ]
    assert valid(multi)

    print("selftest PASS")
    print("  missing register, bad order")
    print("  duplicate, unknown kind, time")
    print("  empty and multi-key")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/key_timeline_identity.py selftest && python3 - <<'PY'
p="tools/key_timeline_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/key_timeline_identity.py selftest && echo OK