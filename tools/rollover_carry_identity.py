#!/usr/bin/env python3
"""Rollover carry-over: commits moved from parent to child.

When a ledger rolls over, commits may be carried, left unadopted or
added fresh. This tool compares parent and child commit sets.

  rollover   report carried, unadopted and extra commits
  reset      clear all commits
  empty      child with no commits

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def rollover(parent, child):
    pset = set(parent)
    cset = set(child)
    return {
        "carried": sorted(pset & cset),
        "unadopted": sorted(pset - cset),
        "extra": sorted(cset - pset),
    }


def reset(state):
    state["commits"] = []
    state["adopted"] = set()
    return state


def empty_child():
    return {"commits": [], "adopted": set()}


def run():
    parent = ["c1", "c2", "c3"]
    child = ["c1", "c3", "c4"]
    r = rollover(parent, child)
    print("carried:    %s" % r["carried"])
    print("unadopted:  %s" % r["unadopted"])
    print("extra:      %s" % r["extra"])
    print("")
    st = {"commits": ["c1"], "adopted": {"c1"}}
    reset(st)
    print("after reset: %s" % st)
    print("")
    print("rollover must account for every commit.")
    return 0


def selftest():
    r = rollover(["a", "b"], ["a", "c"])
    assert r["carried"] == ["a"]
    assert r["unadopted"] == ["b"]
    assert r["extra"] == ["c"]

    # full carry
    r2 = rollover(["a", "b"], ["a", "b"])
    assert r2["unadopted"] == []
    assert r2["extra"] == []
    assert r2["carried"] == ["a", "b"]

    # empty child
    r3 = rollover(["a", "b"], [])
    assert r3["carried"] == []
    assert r3["unadopted"] == ["a", "b"]
    assert r3["extra"] == []

    # reset
    st = {"commits": ["x"], "adopted": {"x"}}
    reset(st)
    assert st["commits"] == []
    assert st["adopted"] == set()

    # empty child factory
    ec = empty_child()
    assert ec["commits"] == []
    assert ec["adopted"] == set()

    print("selftest PASS")
    print("  carried, unadopted, extra")
    print("  full carry and empty child")
    print("  reset")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/rollover_carry_identity.py selftest && python3 - <<'PY'
p="tools/rollover_carry_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/rollover_carry_identity.py selftest && echo OK