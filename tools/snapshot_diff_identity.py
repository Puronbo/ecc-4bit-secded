#!/usr/bin/env python3
"""Snapshot diff: compare two identity snapshots.

Compares two snapshots (dicts mapping id -> value) and reports added,
removed and changed entries. Deterministic output.

  old        baseline snapshot
  new        updated snapshot
  diff       added, removed, changed
  identical  True if no differences

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def diff(old, new):
    added = sorted(set(new) - set(old))
    removed = sorted(set(old) - set(new))
    changed = []
    for key in sorted(set(old) & set(new)):
        if old[key] != new[key]:
            changed.append(key)
    return {"added": added, "removed": removed, "changed": changed}


def identical(old, new):
    d = diff(old, new)
    return d["added"] == [] and d["removed"] == [] and d["changed"] == []


def run():
    old = {"k1": "v1", "k2": "v2", "k3": "v3"}
    new = {"k1": "v1", "k2": "V2", "k4": "v4"}  # k3 removed, k4 added, k2 changed
    d = diff(old, new)
    print("added: %s" % d["added"])
    print("removed: %s" % d["removed"])
    print("changed: %s" % d["changed"])
    print("identical: %s" % identical(old, new))
    print("")
    print("compare two snapshots.")
    return 0


def selftest():
    old = {"a": 1, "b": 2}
    new = {"a": 1, "b": 2}
    assert identical(old, new)
    assert diff(old, new) == {"added": [], "removed": [], "changed": []}

    # added
    d2 = diff(old, {"a": 1, "b": 2, "c": 3})
    assert d2["added"] == ["c"]
    assert d2["removed"] == []
    assert d2["changed"] == []

    # removed
    d3 = diff(old, {"a": 1})
    assert d3["removed"] == ["b"]
    assert d3["added"] == []

    # changed
    d4 = diff(old, {"a": 9, "b": 2})
    assert d4["changed"] == ["a"]

    # multiple
    d5 = diff(old, {"a": 9, "c": 3})
    assert set(d5["changed"]) == {"a"}  # a changed
    # b removed, c added
    assert d5["removed"] == ["b"]
    assert d5["added"] == ["c"]

    # empty both
    assert identical({}, {})
    assert diff({}, {}) == {"added": [], "removed": [], "changed": []}

    # empty old
    d6 = diff({}, {"x": 1})
    assert d6["added"] == ["x"]

    # empty new
    d7 = diff({"x": 1}, {})
    assert d7["removed"] == ["x"]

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
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/snapshot_diff_identity.py selftest && python3 - <<'PY'
p="tools/snapshot_diff_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/snapshot_diff_identity.py selftest && echo OK