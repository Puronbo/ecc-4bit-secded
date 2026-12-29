#!/usr/bin/env python3
"""Anchor diff report: compare anchors across two versions.

An anchor names a value at a point in time. Comparing the anchors of
two versions shows what moved, changed, or disappeared. This tool
diffs two lists of anchors (each anchor has an id and a value) and
reports added, removed, and changed anchors.

  anchor     dict with id and value
  audit      list of drift findings (empty if identical)
  ok         True if no drift
  added      anchors present only in the new version
  removed    anchors present only in the old version
  changed    anchors whose value differs between versions

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def _id(a):
    return a.get("id") if isinstance(a, dict) else None


def _value(a):
    return a.get("value") if isinstance(a, dict) else None


def audit(old, new):
    problems = []
    if not isinstance(old, list):
        problems.append("old: not a list")
        old = []
    if not isinstance(new, list):
        problems.append("new: not a list")
        new = []
    old_map = {}
    for a in old:
        if not isinstance(a, dict):
            problems.append("old anchor: not a dict")
            continue
        aid = _id(a)
        if not isinstance(aid, str) or not aid.strip():
            problems.append("old anchor: missing id")
            continue
        old_map[aid] = _value(a)
    new_map = {}
    for a in new:
        if not isinstance(a, dict):
            problems.append("new anchor: not a dict")
            continue
        aid = _id(a)
        if not isinstance(aid, str) or not aid.strip():
            problems.append("new anchor: missing id")
            continue
        new_map[aid] = _value(a)
    # removed
    for aid in sorted(set(old_map) - set(new_map)):
        problems.append("removed: %s" % aid)
    # added
    for aid in sorted(set(new_map) - set(old_map)):
        problems.append("added: %s" % aid)
    # changed
    for aid in sorted(set(old_map) & set(new_map)):
        if old_map[aid] != new_map[aid]:
            problems.append("changed: %s" % aid)
    return problems


def ok(old, new):
    return audit(old, new) == []


def added(old, new):
    old_ids = {_id(a) for a in old if isinstance(a, dict)}
    new_ids = {_id(a) for a in new if isinstance(a, dict)}
    return sorted(new_ids - old_ids)


def removed(old, new):
    old_ids = {_id(a) for a in old if isinstance(a, dict)}
    new_ids = {_id(a) for a in new if isinstance(a, dict)}
    return sorted(old_ids - new_ids)


def changed(old, new):
    old_map = {_id(a): _value(a) for a in old
               if isinstance(a, dict) and isinstance(_id(a), str)}
    new_map = {_id(a): _value(a) for a in new
               if isinstance(a, dict) and isinstance(_id(a), str)}
    return sorted(aid for aid in (set(old_map) & set(new_map))
                  if old_map[aid] != new_map[aid])


def report(old, new):
    return {"added": added(old, new),
            "removed": removed(old, new),
            "changed": changed(old, new)}


def _a(aid, value):
    return {"id": aid, "value": value}


def run():
    old = [_a("root", "r1"), _a("tip-a", "a1"), _a("tip-b", "b1")]
    new = [_a("root", "r2"), _a("tip-a", "a1"), _a("tip-c", "c1")]
    print("old:")
    for a in old:
        print("  %s" % a)
    print("new:")
    for a in new:
        print("  %s" % a)
    print("")
    print("problems:")
    for p in audit(old, new):
        print("  - %s" % p)
    print("ok: %s" % ok(old, new))
    print("")
    print("report: %s" % report(old, new))
    print("")
    print("anchor drift is added, removed, or changed anchors.")
    return 0


def selftest():
    old = [_a("x", 1), _a("y", 2), _a("z", 3)]
    new = [_a("x", 1), _a("y", 9), _a("w", 4)]
    # unchanged x stays quiet
    assert ok(old, old) is True
    assert audit(old, old) == []
    # y changed, z removed, w added
    probs = audit(old, new)
    assert "changed: y" in probs
    assert "removed: z" in probs
    assert "added: w" in probs
    assert len(probs) == 3
    assert report(old, new) == {
        "added": ["w"], "removed": ["z"], "changed": ["y"]}
    assert added(old, new) == ["w"]
    assert removed(old, new) == ["z"]
    assert changed(old, new) == ["y"]
    # not a list
    assert any("not a list" in p for p in audit("bad", new))
    assert any("not a list" in p for p in audit(old, "bad"))
    # not a dict item
    assert any("not a dict" in p for p in audit([1], new))
    # missing id
    assert any("missing id" in p for p in audit([{"value": 1}], new))
    # empty both
    assert audit([], []) == []
    assert ok([], []) is True
    assert report([], []) == {"added": [], "removed": [], "changed": []}
    print("selftest PASS")
    print("  added, removed, changed")
    print("  unchanged, empty, type checks")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
