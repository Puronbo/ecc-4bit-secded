#!/usr/bin/env python3
"""Revocation impact: records affected by key revocation.

When a key is revoked, every record that references it is affected. This
tool lists affected records and counts them without changing evidence.

  key        id, revoked_at (or None)
  record     id, key_id, time
  impact     list of records referencing a revoked key
  count      number of affected records

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def impact(keys, records):
    revoked = {k["id"] for k in keys if k.get("revoked_at") is not None}
    affected = [r for r in records if r["key_id"] in revoked]
    return affected


def count(keys, records):
    return len(impact(keys, records))


def run():
    keys = [
        {"id": "k1", "revoked_at": None},
        {"id": "k2", "revoked_at": 50},
        {"id": "k3", "revoked_at": 10},
    ]
    records = [
        {"id": "r1", "key_id": "k1", "time": 5},
        {"id": "r2", "key_id": "k2", "time": 20},
        {"id": "r3", "key_id": "k2", "time": 60},
        {"id": "r4", "key_id": "k3", "time": 5},
        {"id": "r5", "key_id": "k1", "time": 99},
    ]
    aff = impact(keys, records)
    print("affected records:")
    for r in aff:
        print("  - %s (key %s)" % (r["id"], r["key_id"]))
    print("count: %d" % count(keys, records))
    print("")
    print("evidence is not modified; only impact is reported.")
    return 0


def selftest():
    keys = [
        {"id": "k1", "revoked_at": None},
        {"id": "k2", "revoked_at": 50},
    ]
    records = [
        {"id": "r1", "key_id": "k1", "time": 5},
        {"id": "r2", "key_id": "k2", "time": 20},
        {"id": "r3", "key_id": "k2", "time": 60},
    ]
    aff = impact(keys, records)
    assert len(aff) == 2
    assert {r["id"] for r in aff} == {"r2", "r3"}
    assert count(keys, records) == 2

    # no revoked keys
    keys2 = [{"id": "k1", "revoked_at": None}]
    records2 = [{"id": "r1", "key_id": "k1", "time": 5}]
    assert impact(keys2, records2) == []
    assert count(keys2, records2) == 0

    # all revoked
    keys3 = [{"id": "k1", "revoked_at": 0}]
    records3 = [
        {"id": "r1", "key_id": "k1", "time": 1},
        {"id": "r2", "key_id": "k1", "time": 2},
    ]
    assert count(keys3, records3) == 2

    # unknown key in record (not revoked) not included
    records4 = [{"id": "r1", "key_id": "nope", "time": 5}]
    assert impact(keys, records4) == []

    # empty
    assert impact([], []) == []
    assert impact(keys, []) == []
    assert count([], []) == 0

    print("selftest PASS")
    print("  affected records listed")
    print("  count and empty cases")
    print("  unknown key not included")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/revocation_impact_identity.py selftest && python3 - <<'PY'
p="tools/revocation_impact_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/revocation_impact_identity.py selftest && echo OK