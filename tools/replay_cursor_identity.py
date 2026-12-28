#!/usr/bin/env python3
"""Replay cursor: positional cursors vs UID binding.

A replay that relies on a positional cursor is fragile. This tool audits
replay entries for missing UIDs and non-monotonic cursors.

  entry      id, cursor (int), uid (or None)
  unbound    entries with no uid
  monotonic  cursors strictly increasing
  audit      list of problems (empty if valid)

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def unbound(entries):
    return [e for e in entries if not e.get("uid")]


def monotonic(entries):
    cursors = [e["cursor"] for e in entries]
    return all(cursors[i] < cursors[i + 1]
               for i in range(len(cursors) - 1))


def audit(entries):
    problems = []
    if not monotonic(entries):
        problems.append("cursor not monotonic")
    for e in unbound(entries):
        problems.append("unbound entry: %s (cursor %d)"
                        % (e["id"], e["cursor"]))
    # duplicate cursors
    cursors = [e["cursor"] for e in entries]
    if len(set(cursors)) != len(cursors):
        problems.append("duplicate cursor")
    return problems


def valid(entries):
    return audit(entries) == []


def run():
    entries = [
        {"id": "r1", "cursor": 1, "uid": "u1"},
        {"id": "r2", "cursor": 2, "uid": None},   # unbound
        {"id": "r3", "cursor": 3, "uid": "u3"},
        {"id": "r4", "cursor": 3, "uid": "u4"},   # duplicate cursor
    ]
    print("problems:")
    for p in audit(entries):
        print("  - %s" % p)
    print("valid: %s" % valid(entries))
    print("unbound: %d" % len(unbound(entries)))
    print("monotonic: %s" % monotonic(entries))
    print("")
    print("every replay entry should carry a UID; cursors must be unique.")
    return 0


def selftest():
    good = [
        {"id": "r1", "cursor": 1, "uid": "u1"},
        {"id": "r2", "cursor": 2, "uid": "u2"},
    ]
    assert valid(good)
    assert audit(good) == []
    assert unbound(good) == []
    assert monotonic(good)

    # unbound
    bad = [
        {"id": "r1", "cursor": 1, "uid": None},
        {"id": "r2", "cursor": 2, "uid": "u2"},
    ]
    assert not valid(bad)
    assert any("unbound" in p for p in audit(bad))
    assert len(unbound(bad)) == 1

    # non-monotonic
    bad2 = [
        {"id": "r1", "cursor": 2, "uid": "u1"},
        {"id": "r2", "cursor": 1, "uid": "u2"},
    ]
    assert not valid(bad2)
    assert not monotonic(bad2)
    assert any("monotonic" in p for p in audit(bad2))

    # duplicate cursor
    bad3 = [
        {"id": "r1", "cursor": 1, "uid": "u1"},
        {"id": "r2", "cursor": 1, "uid": "u2"},
    ]
    assert not valid(bad3)
    assert any("duplicate cursor" in p for p in audit(bad3))

    # empty
    assert valid([])
    assert audit([]) == []
    assert unbound([]) == []
    assert monotonic([])

    print("selftest PASS")
    print("  unbound detection")
    print("  monotonic and duplicate cursor")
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
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/replay_cursor_identity.py selftest && python3 - <<'PY'
p="tools/replay_cursor_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/replay_cursor_identity.py selftest && echo OK