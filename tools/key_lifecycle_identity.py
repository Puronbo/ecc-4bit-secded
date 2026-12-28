#!/usr/bin/env python3
"""Key lifecycle: states and transitions for a signing key.

A key moves through states: pending, active, rotated, revoked, expired.
This tool checks that transitions are allowed and that an active key is
not past its rotation window.

  state        pending, active, rotated, revoked, expired
  transition   allowed if in TRANSITIONS
  stale        active key older than the rotation window
  audit        list of problems for a key record

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


STATES = ("pending", "active", "rotated", "revoked", "expired")

TRANSITIONS = {
    "pending": {"active"},
    "active": {"rotated", "revoked", "expired"},
    "rotated": {"revoked", "expired"},
    "revoked": set(),
    "expired": set(),
}

ROTATION_WINDOW = 90  # days


def allowed(src, dst):
    return dst in TRANSITIONS.get(src, set())


def stale(key, now):
    # key: {state, created (day), rotated (day or None)}
    if key.get("state") != "active":
        return False
    age = now - key.get("created", now)
    return age > ROTATION_WINDOW


def audit(key, now):
    problems = []
    if key.get("state") not in STATES:
        problems.append("unknown state: %s" % key.get("state"))
    if stale(key, now):
        problems.append("active key past rotation window")
    if key.get("state") == "rotated" and key.get("rotated") is None:
        problems.append("rotated key missing rotated day")
    return problems


def valid(key, now):
    return audit(key, now) == []


def run():
    k1 = {"id": "k1", "state": "active", "created": 0, "rotated": None}
    k2 = {"id": "k2", "state": "active", "created": 0, "rotated": None}
    print("k1 (day 10): %s" % audit(k1, 10))
    print("k1 (day 100): %s" % audit(k1, 100))
    print("allowed pending->active: %s" % allowed("pending", "active"))
    print("allowed revoked->active: %s" % allowed("revoked", "active"))
    print("")
    print("a key must rotate within the window and follow transitions.")
    return 0


def selftest():
    assert "active" in TRANSITIONS["pending"]
    assert not allowed("revoked", "active")
    assert not allowed("expired", "active")

    k = {"id": "k", "state": "active", "created": 0, "rotated": None}
    assert valid(k, 10)
    assert not valid(k, 100)
    assert stale(k, 100)
    assert not stale(k, 10)

    # rotated needs rotated day
    kr = {"id": "r", "state": "rotated", "created": 0, "rotated": None}
    assert not valid(kr, 5)
    kr2 = {"id": "r2", "state": "rotated", "created": 0, "rotated": 5}
    assert valid(kr2, 5)

    # unknown state
    ku = {"id": "u", "state": "bogus", "created": 0, "rotated": None}
    assert not valid(ku, 5)
    assert any("unknown state" in p for p in audit(ku, 5))

    # revoked/expired not stale
    for st in ("revoked", "expired"):
        kk = {"id": "x", "state": st, "created": 0, "rotated": None}
        assert not stale(kk, 1000)

    print("selftest PASS")
    print("  allowed transitions")
    print("  stale detection")
    print("  rotated requires day")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/key_lifecycle_identity.py selftest && python3 - <<'PY'
p="tools/key_lifecycle_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/key_lifecycle_identity.py selftest && echo OK