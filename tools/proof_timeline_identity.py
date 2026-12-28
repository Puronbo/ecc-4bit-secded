#!/usr/bin/env python3
"""Proof timeline: proofs checked against key validity over time.

A proof names a key and a time. This tool audits that the key is known,
not revoked before that time, and that the signature has valid hex format.

  key        id, created, revoked_at (or None)
  proof      id, key_id, time, sig
  audit      list of problems (empty if valid)
  valid      audit returns no problems

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def is_hex64(s):
    return (isinstance(s, str) and len(s) == 64
            and all(c in "0123456789abcdefABCDEF" for c in s))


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
            problems.append("unknown key: %s in %s"
                            % (p["key_id"], p["id"]))
            continue
        if p["time"] < k["created"]:
            problems.append("proof before key created: %s" % p["id"])
        revoked_at = k.get("revoked_at")
        if revoked_at is not None and p["time"] >= revoked_at:
            problems.append("proof after revocation: %s" % p["id"])
        if not is_hex64(p.get("sig", "")):
            problems.append("bad sig format: %s" % p["id"])
    return problems


def valid(keys, proofs):
    return audit(keys, proofs) == []


def run():
    keys = [
        {"id": "k1", "created": 0, "revoked_at": None},
        {"id": "k2", "created": 0, "revoked_at": 50},
    ]
    proofs = [
        {"id": "p1", "key_id": "k1", "time": 10,
         "sig": "a" * 64},
        {"id": "p2", "key_id": "k2", "time": 60,
         "sig": "b" * 64},   # after revocation
        {"id": "p3", "key_id": "nope", "time": 5,
         "sig": "c" * 64},   # unknown key
        {"id": "p4", "key_id": "k1", "time": 10,
         "sig": "short"},      # bad sig
        {"id": "p1", "key_id": "k1", "time": 20,
         "sig": "d" * 64},    # duplicate id
    ]
    print("problems:")
    for p in audit(keys, proofs):
        print("  - %s" % p)
    print("valid: %s" % valid(keys, proofs))
    print("")
    print("proofs must respect key validity and sig format.")
    return 0


def selftest():
    keys = [
        {"id": "k1", "created": 0, "revoked_at": None},
        {"id": "k2", "created": 5, "revoked_at": 50},
    ]
    good = [
        {"id": "p1", "key_id": "k1", "time": 10, "sig": "a" * 64},
        {"id": "p2", "key_id": "k2", "time": 10, "sig": "b" * 64},
    ]
    assert valid(keys, good)
    assert audit(keys, good) == []

    # unknown key
    bad = [{"id": "p1", "key_id": "nope", "time": 10, "sig": "a" * 64}]
    assert not valid(keys, bad)
    assert any("unknown key" in p for p in audit(keys, bad))

    # proof after revocation
    bad2 = [{"id": "p1", "key_id": "k2", "time": 60, "sig": "a" * 64}]
    assert not valid(keys, bad2)
    assert any("after revocation" in p for p in audit(keys, bad2))

    # proof before key created
    bad3 = [{"id": "p1", "key_id": "k2", "time": 1, "sig": "a" * 64}]
    assert not valid(keys, bad3)
    assert any("before key created" in p for p in audit(keys, bad3))

    # bad sig format
    bad4 = [{"id": "p1", "key_id": "k1", "time": 1, "sig": "short"}]
    assert not valid(keys, bad4)
    assert any("bad sig format" in p for p in audit(keys, bad4))

    # duplicate proof id
    dup = [
        {"id": "p1", "key_id": "k1", "time": 1, "sig": "a" * 64},
        {"id": "p1", "key_id": "k1", "time": 2, "sig": "a" * 64},
    ]
    assert not valid(keys, dup)
    assert any("duplicate proof id" in p for p in audit(keys, dup))

    # empty
    assert valid(keys, [])
    assert audit(keys, []) == []
    assert valid([], [])

    print("selftest PASS")
    print("  unknown key, revocation, created")
    print("  bad sig format, duplicate id")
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
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/proof_timeline_identity.py selftest && python3 - <<'PY'
p="tools/proof_timeline_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/proof_timeline_identity.py selftest && echo OK