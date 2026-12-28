#!/usr/bin/env python3
"""Wait time: human minutes spent on identity repair.

Repair takes human time. This tool sums wait minutes across steps and
compares the total to a patience window.

  step       a repair step with a name and minutes
  total      sum of minutes across steps
  within     True if total <= window
  longest    the step with the most minutes
  reduce     drop steps under a threshold

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


STEPS = [
    {"name": "verify identity", "minutes": 5},
    {"name": "file report", "minutes": 10},
    {"name": "wait for review", "minutes": 30},
    {"name": "re-issue credential", "minutes": 15},
    {"name": "confirm", "minutes": 2},
]

WINDOW = 45


def total(steps):
    return sum(s["minutes"] for s in steps)


def within(steps, window=WINDOW):
    return total(steps) <= window


def longest(steps):
    return max(steps, key=lambda s: s["minutes"]) if steps else None


def reduce_steps(steps, threshold):
    return [s for s in steps if s["minutes"] >= threshold]


def run():
    print("steps: %d" % len(STEPS))
    print("total minutes: %d" % total(STEPS))
    print("patience window: %d" % WINDOW)
    print("within window: %s" % within(STEPS))
    l = longest(STEPS)
    print("longest step: %s (%d min)" % (l["name"], l["minutes"]))
    print("")
    small = reduce_steps(STEPS, 10)
    print("steps >= 10 min: %d, total %d"
          % (len(small), total(small)))
    print("")
    print("wait time is a real cost; long waits break patience.")
    return 0


def selftest():
    assert total(STEPS) == 62
    assert not within(STEPS)
    assert within(STEPS, 100)
    l = longest(STEPS)
    assert l["name"] == "wait for review"
    assert l["minutes"] == 30

    small = reduce_steps(STEPS, 10)
    assert len(small) == 3
    assert total(small) == 55

    # empty
    assert total([]) == 0
    assert within([])
    assert longest([]) is None
    assert reduce_steps([], 5) == []

    # single
    one = [{"name": "x", "minutes": 7}]
    assert total(one) == 7
    assert within(one)

    print("selftest PASS")
    print("  total, within, longest")
    print("  reduce by threshold")
    print("  empty and single")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/wait_time_identity.py selftest && python3 - <<'PY'
p="tools/wait_time_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/wait_time_identity.py selftest && echo OK