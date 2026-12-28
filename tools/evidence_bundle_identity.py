#!/usr/bin/env python3
"""Evidence bundle: audit exported proof items.

An evidence bundle is a list of proof items. This tool audits required
fields, key existence, timestamps and signature format.

  key        id, created, revoked_at (or None)
  item       id, key_id, time, sig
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


def audit(keys, items):
    problems = []
    keymap = {k["id"]: k for k in keys}

    seen_ids = set()
    for it in items:
        iid = it.get("id")
        if iid in seen_ids:
            problems.append("duplicate item id: %s" % iid)
        seen_ids.add(iid)

        for f in ("id", "key_id", "time", "sig"):
            if f not in it or it.get(f) is None:
                problems.append("missing %s: %s" % (f, iid))
                continue
        if "id" not in it or it.get("id") is None:
            continue

        k = keymap.get(it.get("key_id"))
        if k is None:
            problems.append("unknown key: %s in %s"
                            % (it.get("key_id"), iid))
            continue
        if it["time"] < k["created"]:
            problems.append("item before key created: %s" % iid)
        revoked_at = k.get("revoked_at")
        if revoked_at is not None and it["time"] >= revoked_at:
            problems.append("item after revocation: %s" % iid)
        if not is_hex64(it.get("sig", "")):
            problems.append("bad sig format: %s" % iid)

    return problems


def valid(keys, items):
    return audit(keys, items) == []


def run():
    keys = [
        {"id": "k1", "created": 0, "revoked_at": None},
        {"id": "k2", "created": 0, "revoked_at": 50},
    ]
    items = [
        {"id": "i1", "key_id": "k1", "time": 10, "sig": "a" * 64},
        {"id": "i2", "key_id": "k2", "time": 60, "sig": "b" * 64},  # after revoke
        {"id": "i3", "key_id": "nope", "time": 5, "sig": "c" * 64},  # unknown
        {"id": "i1", "key_id": "k1", "time": 20, "sig": "d" * 64},   # dup id
    ]
    print("problems:")
    for p in audit(keys, items):
        print("  - %s" % p)
    print("valid: %s" % valid(keys, items))
    print("")
    print("bundle items must reference valid, live keys.")
    return 0


def selftest():
    keys = [
        {"id": "k1", "created": 0, "revoked_at": None},
        {"id": "k2", "created": 5, "revoked_at": 50},
    ]
    good = [
        {"id": "i1", "key_id": "k1", "time": 10, "sig": "a" * 64},
        {"id": "i2", "key_id": "k2", "time": 10, "sig": "b" * 64},
    ]
    assert valid(keys, good)
    assert audit(keys, good) == []

    # missing field
    bad = [{"key_id": "k1", "time": 10, "sig": "a" * 64}]
    assert not valid(keys, bad)
    assert any("missing id" in p for p in audit(keys, bad))

    # unknown key
    bad2 = [{"id": "i1", "key_id": "nope", "time": 10, "sig": "a" * 64}]
    assert not valid(keys, bad2)
    assert any("unknown key" in p for p in audit(keys, bad2))

    # item before key created
    bad3 = [{"id": "i1", "key_id": "k2", "time": 1, "sig": "a" * 64}]
    assert not valid(keys, bad3)
    assert any("item before key created" in p for p in audit(keys, bad3))

    # item after revocation
    bad4 = [{"id": "i1", "key_id": "k2", "time": 60, "sig": "a" * 64}]
    assert not valid(keys, bad4)
    assert any("item after revocation" in p for p in audit(keys, bad4))

    # bad sig format
    bad5 = [{"id": "i1", "key_id": "k1", "time": 10, "sig": "short"}]
    assert not valid(keys, bad5)
    assert any("bad sig format" in p for p in audit(keys, bad5))

    # duplicate item id
    bad6 = [
        {"id": "i1", "key_id": "k1", "time": 1, "sig": "a" * 64},
        {"id": "i1", "key_id": "k1", "time": 2, "sig": "a" * 64},
    ]
    assert not valid(keys, bad6)
    assert any("duplicate item id" in p for p in audit(keys, bad6))

    # empty
    assert valid(keys, [])
    assert audit(keys, []) == []
    assert valid([], [])

    print("selftest PASS")
    print("  missing, unknown key")
    print("  created, revocation, sig")
    print("  duplicate id, empty")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/evidence_bundle_identity.py selftest && python3 - <<'PY'
p="tools/evidence_bundle_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/evidence_bundle_identity.py selftest && echo OK