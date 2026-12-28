#!/usr/bin/env python3
"""Replay diff harness: compare expected vs actual events.

Compare two event lists and report added, removed and changed events by
id. Deterministic output.

  expected   baseline event list
  actual     replayed event list
  diff       added, removed, changed
  identical  True if lists match

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def index_by_id(events):
    return {e["id"]: e for e in events}


def diff(expected, actual):
    exp = index_by_id(expected)
    act = index_by_id(actual)
    added = sorted(set(act) - set(exp))
    removed = sorted(set(exp) - set(act))
    changed = []
    for eid in sorted(set(exp) & set(act)):
        if exp[eid] != act[eid]:
            changed.append(eid)
    return {"added": added, "removed": removed, "changed": changed}


def identical(expected, actual):
    d = diff(expected, actual)
    return (d["added"] == [] and d["removed"] == []
            and d["changed"] == [])


def run():
    expected = [
        {"id": "e1", "seq": 1, "payload": "a"},
        {"id": "e2", "seq": 2, "payload": "b"},
        {"id": "e3", "seq": 3, "payload": "c"},
    ]
    actual = [
        {"id": "e1", "seq": 1, "payload": "a"},
        {"id": "e2", "seq": 2, "payload": "B"},   # changed
        {"id": "e4", "seq": 4, "payload": "d"},   # added
    ]  # e3 removed
    d = diff(expected, actual)
    print("added: %s" % d["added"])
    print("removed: %s" % d["removed"])
    print("changed: %s" % d["changed"])
    print("identical: %s" % identical(expected, actual))
    print("")
    print("compare expected vs actual replays.")
    return 0


def selftest():
    expected = [
        {"id": "e1", "seq": 1, "payload": "a"},
        {"id": "e2", "seq": 2, "payload": "b"},
    ]
    actual = [
        {"id": "e1", "seq": 1, "payload": "a"},
        {"id": "e2", "seq": 2, "payload": "b"},
    ]
    assert identical(expected, actual)
    assert diff(expected, actual) == {"added": [], "removed": [], "changed": []}

    # added
    actual2 = expected + [{"id": "e3", "seq": 3, "payload": "c"}]
    d2 = diff(expected, actual2)
    assert d2["added"] == ["e3"]
    assert d2["removed"] == []
    assert d2["changed"] == []
    assert not identical(expected, actual2)

    # removed
    actual3 = [expected[0]]
    d3 = diff(expected, actual3)
    assert d3["removed"] == ["e2"]
    assert d3["added"] == []

    # changed
    actual4 = [
        {"id": "e1", "seq": 1, "payload": "A"},
        {"id": "e2", "seq": 2, "payload": "b"},
    ]
    d4 = diff(expected, actual4)
    assert d4["changed"] == ["e1"]

    # multiple changes
    actual5 = [
        {"id": "e1", "seq": 9, "payload": "a"},
        {"id": "e2", "seq": 2, "payload": "B"},
        {"id": "e3", "seq": 3, "payload": "c"},
    ]
    d5 = diff(expected, actual5)
    assert set(d5["changed"]) == {"e1", "e2"}
    assert d5["added"] == ["e3"]

    # empty both
    assert identical([], [])
    assert diff([], []) == {"added": [], "removed": [], "changed": []}

    # empty expected
    d6 = diff([], [{"id": "e1", "seq": 1}])
    assert d6["added"] == ["e1"]

    # empty actual
    d7 = diff([{"id": "e1", "seq": 1}], [])
    assert d7["removed"] == ["e1"]

    print("selftest PASS")
    print("  identical, added, removed")
    print("  changed, multiple, empty")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/replay_diff_harness_identity.py selftest && python3 - <<'PY'
p="tools/replay_diff_harness_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/replay_diff_harness_identity.py selftest && echo OK