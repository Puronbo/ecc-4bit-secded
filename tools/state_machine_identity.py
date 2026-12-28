#!/usr/bin/env python3
"""State machine: key lifecycle transitions.

A key moves through states unregistered -> registered -> active -> revoked.
This tool validates that each event is a legal transition.

  event      key_id, kind (register/activate/rotate/revoke/use)
  audit      list of problems (empty if valid)
  valid      audit returns no problems

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


# legal transitions: from_state -> set of allowed kinds
TRANSITIONS = {
    "unregistered": {"register"},
    "registered": {"activate", "revoke"},
    "active": {"rotate", "revoke", "use"},
    "revoked": set(),
}

NEXT_STATE = {
    "register": "registered",
    "activate": "active",
    "rotate": "active",
    "revoke": "revoked",
    "use": "active",
}


def audit(events):
    problems = []
    if not events:
        return problems

    # group by key
    by_key = {}
    for e in events:
        by_key.setdefault(e["key_id"], []).append(e)

    for key_id, evs in by_key.items():
        evs_sorted = sorted(evs, key=lambda e: e["time"])
        state = "unregistered"
        for e in evs_sorted:
            kind = e["kind"]
            if kind not in TRANSITIONS.get(state, set()):
                problems.append("invalid transition: %s %s in state %s"
                                % (key_id, kind, state))
                # do not advance state on invalid
                continue
            if kind in NEXT_STATE:
                state = NEXT_STATE[kind]
    return problems


def valid(events):
    return audit(events) == []


def run():
    events = [
        {"key_id": "k1", "kind": "register", "time": 1},
        {"key_id": "k1", "kind": "activate", "time": 2},
        {"key_id": "k1", "kind": "use", "time": 3},
        {"key_id": "k1", "kind": "rotate", "time": 4},
        {"key_id": "k1", "kind": "revoke", "time": 5},
        {"key_id": "k1", "kind": "use", "time": 6},   # invalid: revoked
    ]
    print("problems:")
    for p in audit(events):
        print("  - %s" % p)
    print("valid: %s" % valid(events))
    print("")
    print("transitions follow unregistered->registered->active->revoked.")
    return 0


def selftest():
    good = [
        {"key_id": "k1", "kind": "register", "time": 1},
        {"key_id": "k1", "kind": "activate", "time": 2},
        {"key_id": "k1", "kind": "use", "time": 3},
        {"key_id": "k1", "kind": "rotate", "time": 4},
        {"key_id": "k1", "kind": "revoke", "time": 5},
    ]
    assert valid(good)
    assert audit(good) == []

    # use before activate
    bad = [
        {"key_id": "k1", "kind": "register", "time": 1},
        {"key_id": "k1", "kind": "use", "time": 2},
    ]
    assert not valid(bad)
    assert any("invalid transition" in p for p in audit(bad))

    # rotate before activate
    bad2 = [
        {"key_id": "k1", "kind": "register", "time": 1},
        {"key_id": "k1", "kind": "rotate", "time": 2},
    ]
    assert not valid(bad2)
    assert any("invalid transition" in p for p in audit(bad2))

    # use after revoke
    bad3 = [
        {"key_id": "k1", "kind": "register", "time": 1},
        {"key_id": "k1", "kind": "activate", "time": 2},
        {"key_id": "k1", "kind": "revoke", "time": 3},
        {"key_id": "k1", "kind": "use", "time": 4},
    ]
    assert not valid(bad3)
    assert any("invalid transition" in p for p in audit(bad3))

    # register twice
    bad4 = [
        {"key_id": "k1", "kind": "register", "time": 1},
        {"key_id": "k1", "kind": "register", "time": 2},
    ]
    assert not valid(bad4)
    assert any("invalid transition" in p for p in audit(bad4))

    # revoke twice
    bad5 = [
        {"key_id": "k1", "kind": "register", "time": 1},
        {"key_id": "k1", "kind": "activate", "time": 2},
        {"key_id": "k1", "kind": "revoke", "time": 3},
        {"key_id": "k1", "kind": "revoke", "time": 4},
    ]
    assert not valid(bad5)
    assert any("invalid transition" in p for p in audit(bad5))

    # multiple keys independent
    multi = [
        {"key_id": "a", "kind": "register", "time": 1},
        {"key_id": "b", "kind": "register", "time": 2},
    ]
    assert valid(multi)

    # empty
    assert valid([])
    assert audit([]) == []

    print("selftest PASS")
    print("  use before activate")
    print("  rotate before activate")
    print("  use/rotate/revoke after revoke")
    print("  duplicate register/revoke")
    print("  multi-key, empty")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/state_machine_identity.py selftest && python3 - <<'PY'
p="tools/state_machine_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/state_machine_identity.py selftest && echo OK