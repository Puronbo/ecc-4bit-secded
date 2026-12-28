#!/usr/bin/env python3
"""Bundle audit: proofs checked against a key snapshot.

An exported bundle pairs proofs with keys. This tool audits the bundle for
missing key references, duplicate proof ids and revocation-time anomalies.

  key        id, state, created, revoked_at (or None)
  proof      id, key_id, time
  audit      list of problems (empty if valid)
  valid      audit returns no problems

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def audit(keys, proofs):
    problems = []
    keymap = {k["id"]: k for k in keys}

    # duplicate proof ids
    seen = set()
    for p in proofs:
        if p["id"] in seen:
            problems.append("duplicate proof id: %s" % p["id"])
        seen.add(p["id"])

    for p in proofs:
        k = keymap.get(p["key_id"])
        if k is None:
            problems.append("missing key ref: %s" % p["key_id"])
            continue
        # revocation-time anomaly
        revoked_at = k.get("revoked_at")
        if revoked_at is not None and p["time"] >= revoked_at:
            problems.append("proof %s after revocation of %s"
                            % (p["id"], p["key_id"]))
        # created after proof?
        if p["time"] < k.get("created", 0):
            problems.append("proof %s before key %s created"
                            % (p["id"], p["key_id"]))
    return problems


def valid(keys, proofs):
    return audit(keys, proofs) == []


def run():
    keys = [
        {"id": "k1", "state": "active", "created": 0, "revoked_at": None},
        {"id": "k2", "state": "revoked", "created": 0, "revoked_at": 50},
    ]
    proofs = [
        {"id": "p1", "key_id": "k1", "time": 10},
        {"id": "p2", "key_id": "k2", "time": 60},   # after revocation
        {"id": "p3", "key_id": "nope", "time": 5},  # missing key
        {"id": "p1", "key_id": "k1", "time": 20},   # duplicate id
    ]
    print("problems:")
    for p in audit(keys, proofs):
        print("  - %s" % p)
    print("valid: %s" % valid(keys, proofs))
    print("")
    print("a bundle must reference live keys and respect revocation.")
    return 0


def selftest():
    keys = [
        {"id": "k1", "state": "active", "created": 0, "revoked_at": None},
        {"id": "k2", "state": "revoked", "created": 0, "revoked_at": 50},
    ]
    good = [
        {"id": "p1", "key_id": "k1", "time": 10},
        {"id": "p2", "key_id": "k2", "time": 10},
    ]
    assert valid(keys, good)
    assert audit(keys, good) == []

    # missing key ref
    bad = [{"id": "p1", "key_id": "nope", "time": 10}]
    assert not valid(keys, bad)
    assert any("missing key ref" in p for p in audit(keys, bad))

    # revocation anomaly
    bad2 = [{"id": "p1", "key_id": "k2", "time": 60}]
    assert not valid(keys, bad2)
    assert any("after revocation" in p for p in audit(keys, bad2))

    # duplicate proof id
    bad3 = [
        {"id": "p1", "key_id": "k1", "time": 10},
        {"id": "p1", "key_id": "k1", "time": 20},
    ]
    assert not valid(keys, bad3)
    assert any("duplicate proof id" in p for p in audit(keys, bad3))

    # proof before key created
    keys2 = [{"id": "k3", "state": "active", "created": 10,
              "revoked_at": None}]
    bad4 = [{"id": "p1", "key_id": "k3", "time": 5}]
    assert not valid(keys2, bad4)
    assert any("before key" in p for p in audit(keys2, bad4))

    # empty
    assert valid([], [])
    assert audit([], []) == []

    print("selftest PASS")
    print("  missing key ref")
    print("  revocation anomaly")
    print("  duplicate proof id")
    print("  proof before key created")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/bundle_audit_identity.py selftest && python3 - <<'PY'
p="tools/bundle_audit_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/bundle_audit_identity.py selftest && echo OK