#!/usr/bin/env python3
"""Key ref: ledger entries referencing keys.

Every ledger entry that names a key must reference a known key. A revoked
key must not be used after its revocation time. This tool audits both.

  key        id, revoked_at (or None)
  entry      id, key_id, time
  audit      list of problems (empty if valid)
  valid      audit returns no problems

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def audit(keys, entries):
    problems = []
    keymap = {k["id"]: k for k in keys}

    for e in entries:
        k = keymap.get(e["key_id"])
        if k is None:
            problems.append("unknown key: %s in %s"
                            % (e["key_id"], e["id"]))
            continue
        revoked_at = k.get("revoked_at")
        if revoked_at is not None and e["time"] >= revoked_at:
            problems.append("revoked key used: %s in %s"
                            % (e["key_id"], e["id"]))

    # duplicate entry ids
    seen = set()
    for e in entries:
        if e["id"] in seen:
            problems.append("duplicate entry id: %s" % e["id"])
        seen.add(e["id"])

    return problems


def valid(keys, entries):
    return audit(keys, entries) == []


def run():
    keys = [
        {"id": "k1", "revoked_at": None},
        {"id": "k2", "revoked_at": 50},
    ]
    entries = [
        {"id": "e1", "key_id": "k1", "time": 10},
        {"id": "e2", "key_id": "k2", "time": 60},   # revoked key used
        {"id": "e3", "key_id": "nope", "time": 5},   # unknown
        {"id": "e1", "key_id": "k1", "time": 20},    # duplicate id
    ]
    print("problems:")
    for p in audit(keys, entries):
        print("  - %s" % p)
    print("valid: %s" % valid(keys, entries))
    print("")
    print("every entry must reference a known, live key.")
    return 0


def selftest():
    keys = [
        {"id": "k1", "revoked_at": None},
        {"id": "k2", "revoked_at": 50},
    ]
    good = [
        {"id": "e1", "key_id": "k1", "time": 10},
        {"id": "e2", "key_id": "k2", "time": 10},
    ]
    assert valid(keys, good)
    assert audit(keys, good) == []

    # unknown key
    bad = [{"id": "e1", "key_id": "nope", "time": 10}]
    assert not valid(keys, bad)
    assert any("unknown key" in p for p in audit(keys, bad))

    # revoked key used
    bad2 = [{"id": "e1", "key_id": "k2", "time": 60}]
    assert not valid(keys, bad2)
    assert any("revoked key used" in p for p in audit(keys, bad2))

    # revoked key used exactly at revocation time
    bad3 = [{"id": "e1", "key_id": "k2", "time": 50}]
    assert not valid(keys, bad3)

    # revoked key used before revocation is ok
    ok = [{"id": "e1", "key_id": "k2", "time": 49}]
    assert valid(keys, ok)

    # duplicate entry id
    dup = [
        {"id": "e1", "key_id": "k1", "time": 1},
        {"id": "e1", "key_id": "k1", "time": 2},
    ]
    assert not valid(keys, dup)
    assert any("duplicate entry id" in p for p in audit(keys, dup))

    # empty
    assert valid([], [])
    assert valid(keys, [])
    assert audit(keys, []) == []

    print("selftest PASS")
    print("  unknown key")
    print("  revoked key used")
    print("  duplicate entry id")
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
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/key_ref_identity.py selftest && python3 - <<'PY'
p="tools/key_ref_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/key_ref_identity.py selftest && echo OK