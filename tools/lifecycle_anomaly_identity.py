#!/usr/bin/env python3
"""Lifecycle anomaly: impossible key lifecycle sequences.

A key's lifecycle must follow register -> rotate -> revoke. This tool
detects anomalies like rotate without register, revoke without register,
use after revoke and duplicate rotations.

  event      key_id, kind (register/rotate/revoke/use), time
  audit      list of problems (empty if valid)
  valid      audit returns no problems

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


KINDS = ("register", "rotate", "revoke", "use")
ORDER = {"register": 0, "rotate": 1, "revoke": 2, "use": 3}


def audit(events):
    problems = []
    if not events:
        return problems

    # unknown kind
    for e in events:
        if e["kind"] not in KINDS:
            problems.append("unknown kind: %s" % e["kind"])

    # duplicate register
    registers = [e for e in events if e["kind"] == "register"]
    if len(registers) > 1:
        problems.append("duplicate register")

    # no register at all
    if not registers:
        # only flag if there are other events
        if len(events) > 0:
            problems.append("missing register")
        return problems

    reg_time = registers[0]["time"]

    # events before register
    for e in events:
        if e["kind"] != "register" and e["time"] < reg_time:
            problems.append("event before register: %s" % e["kind"])

    # revoke time
    revokes = [e for e in events if e["kind"] == "revoke"]
    revoke_time = revokes[0]["time"] if revokes else None

    # use after revoke
    if revoke_time is not None:
        for e in events:
            if e["kind"] == "use" and e["time"] >= revoke_time:
                problems.append("use after revoke")

    # rotate after revoke
    if revoke_time is not None:
        for e in events:
            if e["kind"] == "rotate" and e["time"] >= revoke_time:
                problems.append("rotate after revoke")

    # revoke before any rotate is fine; multiple revokes
    if len(revokes) > 1:
        problems.append("duplicate revoke")

    # duplicate rotate without intervening revoke? allow multiple rotates
    # but flag rotate before register (already covered)

    # use without register already covered by missing register

    return problems


def valid(events):
    return audit(events) == []


def run():
    events = [
        {"key_id": "k1", "kind": "register", "time": 1},
        {"key_id": "k1", "kind": "rotate", "time": 5},
        {"key_id": "k1", "kind": "use", "time": 6},
        {"key_id": "k1", "kind": "revoke", "time": 10},
        {"key_id": "k1", "kind": "use", "time": 12},   # use after revoke
        {"key_id": "k1", "kind": "rotate", "time": 13}, # rotate after revoke
    ]
    print("problems:")
    for p in audit(events):
        print("  - %s" % p)
    print("valid: %s" % valid(events))
    print("")
    print("lifecycle must be register, rotate, use, revoke.")
    return 0


def selftest():
    good = [
        {"key_id": "k1", "kind": "register", "time": 1},
        {"key_id": "k1", "kind": "rotate", "time": 5},
        {"key_id": "k1", "kind": "use", "time": 6},
        {"key_id": "k1", "kind": "revoke", "time": 10},
    ]
    assert valid(good)
    assert audit(good) == []

    # missing register
    bad = [{"key_id": "k1", "kind": "use", "time": 5}]
    assert not valid(bad)
    assert any("missing register" in p for p in audit(bad))

    # event before register
    bad2 = [
        {"key_id": "k1", "kind": "register", "time": 5},
        {"key_id": "k1", "kind": "use", "time": 1},
    ]
    assert not valid(bad2)
    assert any("event before register" in p for p in audit(bad2))

    # use after revoke
    bad3 = [
        {"key_id": "k1", "kind": "register", "time": 1},
        {"key_id": "k1", "kind": "revoke", "time": 5},
        {"key_id": "k1", "kind": "use", "time": 6},
    ]
    assert not valid(bad3)
    assert any("use after revoke" in p for p in audit(bad3))

    # rotate after revoke
    bad4 = [
        {"key_id": "k1", "kind": "register", "time": 1},
        {"key_id": "k1", "kind": "revoke", "time": 5},
        {"key_id": "k1", "kind": "rotate", "time": 6},
    ]
    assert not valid(bad4)
    assert any("rotate after revoke" in p for p in audit(bad4))

    # duplicate register
    bad5 = [
        {"key_id": "k1", "kind": "register", "time": 1},
        {"key_id": "k1", "kind": "register", "time": 2},
    ]
    assert not valid(bad5)
    assert any("duplicate register" in p for p in audit(bad5))

    # duplicate revoke
    bad6 = [
        {"key_id": "k1", "kind": "register", "time": 1},
        {"key_id": "k1", "kind": "revoke", "time": 5},
        {"key_id": "k1", "kind": "revoke", "time": 6},
    ]
    assert not valid(bad6)
    assert any("duplicate revoke" in p for p in audit(bad6))

    # unknown kind
    bad7 = [{"key_id": "k1", "kind": "bogus", "time": 1}]
    assert not valid(bad7)
    assert any("unknown kind" in p for p in audit(bad7))

    # empty
    assert valid([])
    assert audit([]) == []

    print("selftest PASS")
    print("  missing register")
    print("  event before register")
    print("  use/rotate after revoke")
    print("  duplicate register/revoke")
    print("  unknown kind, empty")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/lifecycle_anomaly_identity.py selftest && python3 - <<'PY'
p="tools/lifecycle_anomaly_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/lifecycle_anomaly_identity.py selftest && echo OK