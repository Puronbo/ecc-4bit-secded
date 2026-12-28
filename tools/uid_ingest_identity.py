#!/usr/bin/env python3
"""UID ingest: consume once, preserve tail, hold frontier.

When ingesting by UID, each entry should be consumed once, the fresh
tail should be preserved, and the frontier should be held. This tool
audits these invariants.

  entry      id, state (consumed/fresh/held), uid
  audit      list of problems (empty if valid)
  valid      audit returns no problems

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys

TAIL_SIZE = 2


def audit(entries):
    problems = []
    seen_consumed = set()
    for e in entries:
        if e.get("state") == "consumed":
            if e["id"] in seen_consumed:
                problems.append("double consume: %s" % e["id"])
            seen_consumed.add(e["id"])

    # fresh tail: last TAIL_SIZE entries must not be consumed
    tail = entries[-TAIL_SIZE:] if len(entries) >= TAIL_SIZE else entries
    for e in tail:
        if e.get("state") == "consumed":
            problems.append("fresh tail consumed: %s" % e["id"])

    # frontier held: entries marked held must not be consumed
    for e in entries:
        if e.get("state") == "held" and e.get("uid"):
            # held with uid is fine; held means not consumed
            pass
        if e.get("state") == "consumed" and e.get("frontier"):
            problems.append("frontier consumed: %s" % e["id"])

    return problems


def valid(entries):
    return audit(entries) == []


def run():
    entries = [
        {"id": "e1", "state": "consumed", "uid": "u1", "frontier": False},
        {"id": "e2", "state": "consumed", "uid": "u2", "frontier": False},
        {"id": "e3", "state": "fresh", "uid": "u3", "frontier": False},
        {"id": "e4", "state": "fresh", "uid": "u4", "frontier": True},
    ]
    print("problems: %s" % audit(entries))
    print("valid: %s" % valid(entries))
    print("")
    # bad: consume tail
    bad = [dict(e) for e in entries]
    bad[-1]["state"] = "consumed"
    print("bad (tail consumed) problems:")
    for p in audit(bad):
        print("  - %s" % p)
    print("")
    print("consume once, preserve tail, hold frontier.")
    return 0


def selftest():
    good = [
        {"id": "e1", "state": "consumed", "uid": "u1", "frontier": False},
        {"id": "e2", "state": "consumed", "uid": "u2", "frontier": False},
        {"id": "e3", "state": "fresh", "uid": "u3", "frontier": False},
        {"id": "e4", "state": "fresh", "uid": "u4", "frontier": True},
    ]
    assert valid(good)
    assert audit(good) == []

    # double consume
    bad = [
        {"id": "e1", "state": "consumed", "uid": "u1", "frontier": False},
        {"id": "e1", "state": "consumed", "uid": "u1", "frontier": False},
        {"id": "e3", "state": "fresh", "uid": "u3", "frontier": False},
        {"id": "e4", "state": "fresh", "uid": "u4", "frontier": True},
    ]
    assert not valid(bad)
    assert any("double consume" in p for p in audit(bad))

    # tail consumed
    bad2 = [dict(e) for e in good]
    bad2[-1]["state"] = "consumed"
    assert not valid(bad2)
    assert any("fresh tail consumed" in p for p in audit(bad2))

    # frontier consumed
    bad3 = [dict(e) for e in good]
    bad3[-1]["state"] = "consumed"
    bad3[-1]["frontier"] = True
    assert not valid(bad3)
    assert any("frontier consumed" in p for p in audit(bad3))

    # empty
    assert valid([])
    assert audit([]) == []

    print("selftest PASS")
    print("  consume once")
    print("  preserve fresh tail")
    print("  hold frontier")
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
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/uid_ingest_identity.py selftest && python3 - <<'PY'
p="tools/uid_ingest_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/uid_ingest_identity.py selftest && echo OK