#!/usr/bin/env python3
"""Rotation timeline: key active intervals and overlaps.

For each key, the active interval is [created, revoked). This tool builds
a timeline and flags overlapping active intervals for the same identity.

  key        id, identity, created, revoked_at (or None)
  interval   (created, revoked_at or infinity)
  overlap    two keys for same identity active at same time
  audit      list of problems (empty if valid)

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys

INF = float("inf")


def interval(k):
    return (k["created"], k.get("revoked_at") if k.get("revoked_at") is not None else INF)


def overlaps(a, b):
    # half-open [start, end)
    return a[0] < b[1] and b[0] < a[1]


def audit(keys):
    problems = []
    by_identity = {}
    for k in keys:
        by_identity.setdefault(k["identity"], []).append(k)

    for identity, ks in by_identity.items():
        for i in range(len(ks)):
            for j in range(i + 1, len(ks)):
                if overlaps(interval(ks[i]), interval(ks[j])):
                    problems.append("overlap: %s and %s (%s)"
                                    % (ks[i]["id"], ks[j]["id"], identity))
    # revoked before created
    for k in keys:
        ra = k.get("revoked_at")
        if ra is not None and ra <= k["created"]:
            problems.append("revoked before created: %s" % k["id"])
    return problems


def valid(keys):
    return audit(keys) == []


def timeline(keys):
    return sorted(keys, key=lambda k: k["created"])


def run():
    keys = [
        {"id": "k1", "identity": "alice", "created": 0, "revoked_at": 10},
        {"id": "k2", "identity": "alice", "created": 5, "revoked_at": 20},  # overlap
        {"id": "k3", "identity": "bob", "created": 0, "revoked_at": None},
    ]
    print("timeline:")
    for k in timeline(keys):
        print("  %s: %s [%s, %s)" % (k["id"], k["identity"],
              k["created"], k.get("revoked_at")))
    print("problems:")
    for p in audit(keys):
        print("  - %s" % p)
    print("valid: %s" % valid(keys))
    print("")
    print("active intervals must not overlap.")
    return 0


def selftest():
    # no overlap
    good = [
        {"id": "k1", "identity": "a", "created": 0, "revoked_at": 10},
        {"id": "k2", "identity": "a", "created": 10, "revoked_at": 20},
    ]
    assert valid(good)
    assert audit(good) == []

    # overlap
    bad = [
        {"id": "k1", "identity": "a", "created": 0, "revoked_at": 10},
        {"id": "k2", "identity": "a", "created": 5, "revoked_at": 20},
    ]
    assert not valid(bad)
    assert any("overlap" in p for p in audit(bad))

    # adjacent (touching) is ok (half-open)
    adj = [
        {"id": "k1", "identity": "a", "created": 0, "revoked_at": 10},
        {"id": "k2", "identity": "a", "created": 10, "revoked_at": 20},
    ]
    assert valid(adj)

    # revoked before created
    bad2 = [{"id": "k1", "identity": "a", "created": 5, "revoked_at": 3}]
    assert not valid(bad2)
    assert any("revoked before created" in p for p in audit(bad2))

    # different identities don't overlap
    diff = [
        {"id": "k1", "identity": "a", "created": 0, "revoked_at": 10},
        {"id": "k2", "identity": "b", "created": 0, "revoked_at": 10},
    ]
    assert valid(diff)

    # never revoked (inf)
    never = [
        {"id": "k1", "identity": "a", "created": 0, "revoked_at": None},
        {"id": "k2", "identity": "a", "created": 5, "revoked_at": None},
    ]
    assert not valid(never)
    assert any("overlap" in p for p in audit(never))

    # empty
    assert valid([])
    assert audit([]) == []

    # single key
    assert valid([{"id": "k1", "identity": "a", "created": 0,
                   "revoked_at": None}])

    print("selftest PASS")
    print("  overlap detection")
    print("  adjacent, different identity")
    print("  revoked before created, never revoked")
    print("  empty, single")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/rotation_timeline_identity.py selftest && python3 - <<'PY'
p="tools/rotation_timeline_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/rotation_timeline_identity.py selftest && echo OK