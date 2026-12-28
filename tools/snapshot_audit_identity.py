#!/usr/bin/env python3
"""Snapshot audit: UID bindings, duplicates and metadata.

A snapshot record carries a UID, bindings and metadata. This tool audits
UID format, duplicate UIDs and bindings, and required metadata keys.

  record     uid, bindings (list), metadata (dict)
  audit      list of problems (empty if valid)
  valid      audit returns no problems

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def is_uid(s):
    return (isinstance(s, str) and len(s) == 32
            and all(c in "0123456789abcdef" for c in s))


def audit(records, required_meta=None):
    problems = []
    required_meta = required_meta or []

    seen_uids = set()
    for i, r in enumerate(records):
        uid = r.get("uid")
        if not is_uid(uid):
            problems.append("bad uid: %s" % uid)
        if uid in seen_uids:
            problems.append("duplicate uid: %s" % uid)
        seen_uids.add(uid)

        bindings = r.get("bindings", [])
        if not isinstance(bindings, list):
            problems.append("bindings not a list: %s" % uid)
            bindings = []
        seen_b = set()
        for b in bindings:
            if b in seen_b:
                problems.append("duplicate binding: %s in %s" % (b, uid))
            seen_b.add(b)

        meta = r.get("metadata", {})
        if not isinstance(meta, dict):
            problems.append("metadata not a dict: %s" % uid)
            meta = {}
        for k in required_meta:
            if k not in meta:
                problems.append("missing meta %s: %s" % (k, uid))

    return problems


def valid(records, required_meta=None):
    return audit(records, required_meta) == []


def run():
    records = [
        {"uid": "a" * 32, "bindings": ["b1", "b2"],
         "metadata": {"version": 1, "source": "x"}},
        {"uid": "a" * 32, "bindings": ["b1"],          # duplicate uid
         "metadata": {"version": 2}},
        {"uid": "z" * 32, "bindings": ["b1", "b1"],     # duplicate binding
         "metadata": {}},                               # missing meta
    ]
    print("problems:")
    for p in audit(records, ["version", "source"]):
        print("  - %s" % p)
    print("valid: %s" % valid(records, ["version", "source"]))
    print("")
    print("snapshot records must have valid UIDs and metadata.")
    return 0


def selftest():
    uid = "a" * 32
    good = [
        {"uid": uid, "bindings": ["b1", "b2"],
         "metadata": {"version": 1, "source": "x"}},
    ]
    assert valid(good, ["version", "source"])
    assert audit(good, ["version", "source"]) == []

    # bad uid
    bad = [{"uid": "short", "bindings": [], "metadata": {}}]
    assert not valid(bad)
    assert any("bad uid" in p for p in audit(bad))

    # duplicate uid
    bad2 = [
        {"uid": uid, "bindings": [], "metadata": {}},
        {"uid": uid, "bindings": [], "metadata": {}},
    ]
    assert not valid(bad2)
    assert any("duplicate uid" in p for p in audit(bad2))

    # duplicate binding
    bad3 = [{"uid": uid, "bindings": ["b1", "b1"], "metadata": {}}]
    assert not valid(bad3)
    assert any("duplicate binding" in p for p in audit(bad3))

    # missing meta
    bad4 = [{"uid": uid, "bindings": [], "metadata": {}}]
    assert not valid(bad4, ["version"])
    assert any("missing meta version" in p for p in audit(bad4, ["version"]))

    # metadata not a dict
    bad5 = [{"uid": uid, "bindings": [], "metadata": "nope"}]
    assert not valid(bad5)
    assert any("metadata not a dict" in p for p in audit(bad5))

    # bindings not a list
    bad6 = [{"uid": uid, "bindings": "nope", "metadata": {}}]
    assert not valid(bad6)
    assert any("bindings not a list" in p for p in audit(bad6))

    # empty
    assert valid([], ["version"])
    assert audit([], ["version"]) == []

    # no required meta (default)
    assert valid([{"uid": uid, "bindings": [], "metadata": {}}])

    print("selftest PASS")
    print("  bad uid, duplicate uid/binding")
    print("  missing meta, type checks")
    print("  empty, no required meta")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/snapshot_audit_identity.py selftest && python3 - <<'PY'
p="tools/snapshot_audit_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/snapshot_audit_identity.py selftest && echo OK