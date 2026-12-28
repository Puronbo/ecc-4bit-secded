#!/usr/bin/env python3
"""Interruption counter: count human touches per closed case.

The assumed USRT-REAL-772 counts how many times a person is pulled back
into a repair. Each closed case carries a list of touches. A touch is
either machine (auto) or human. Human touches after the first are "extra"
and each is tagged with a cause. The goal is at most one human touch for
80% of low-risk repairs.

  case       a closed repair case with a risk level and a touch list
  touch      one event: kind (auto/human) and, for human, a cause tag
  count      number of human touches in the case
  extra      human touches after the first, each tagged by cause
  low-risk   cases marked low risk
  goal       at most one human touch for 80% of low-risk cases
  limit      tags are free text; a vague cause hides the real reason

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import os
import sys


def human_touches(case):
    return [t for t in case["touches"] if t.get("kind") == "human"]


def count_human(case):
    return len(human_touches(case))


def extra_touches(case):
    hs = human_touches(case)
    if len(hs) <= 1:
        return []
    return [{"cause": t.get("cause", "unknown")} for t in hs[1:]]


def tag_counts(cases):
    out = {}
    for c in cases:
        for e in extra_touches(c):
            cause = e["cause"]
            out[cause] = out.get(cause, 0) + 1
    return out


def low_risk_ok(cases):
    lows = [c for c in cases if c.get("risk") == "low"]
    if not lows:
        return 0.0, 0
    ok = sum(1 for c in lows if count_human(c) <= 1)
    return ok / len(lows), len(lows)


def run():
    cases = [
        {"id": "C1", "risk": "low",
         "touches": [{"kind": "auto"}, {"kind": "human", "cause": "confirm"}]},
        {"id": "C2", "risk": "low",
         "touches": [{"kind": "auto"}, {"kind": "human", "cause": "confirm"}]},
        {"id": "C3", "risk": "low",
         "touches": [{"kind": "auto"}, {"kind": "human", "cause": "confirm"},
                     {"kind": "human", "cause": "missing info"}]},
        {"id": "C4", "risk": "low",
         "touches": [{"kind": "auto"}, {"kind": "auto"},
                     {"kind": "human", "cause": "approval"}]},
        {"id": "C5", "risk": "high",
         "touches": [{"kind": "auto"}, {"kind": "human", "cause": "review"},
                     {"kind": "human", "cause": "review"},
                     {"kind": "human", "cause": "sign-off"}]},
        {"id": "C6", "risk": "low",
         "touches": [{"kind": "auto"}]},
    ]
    print("cases: %d" % len(cases))
    print("")
    for c in cases:
        hs = count_human(c)
        extras = extra_touches(c)
        causes = [e["cause"] for e in extras]
        print("  %s risk=%-4s human=%d extra=%d causes=%s"
              % (c["id"], c["risk"], hs, len(extras), causes))
    print("")
    share, n = low_risk_ok(cases)
    print("low-risk cases: %d" % n)
    print("share with <=1 human touch: %.0f%%" % (100 * share))
    print("goal: 80%%")
    print("")
    print("extra touch causes (all cases):")
    for cause, n in sorted(tag_counts(cases).items()):
        print("  %-14s %d" % (cause, n))
    print("")
    print("an interruption counter counts human touches per case and tags")
    print("each extra touch by cause. vague causes hide the real reason.")
    return 0


def selftest():
    cases = [
        {"id": "C1", "risk": "low",
         "touches": [{"kind": "auto"}, {"kind": "human", "cause": "confirm"}]},
        {"id": "C2", "risk": "low",
         "touches": [{"kind": "auto"}, {"kind": "human", "cause": "confirm"}]},
        {"id": "C3", "risk": "low",
         "touches": [{"kind": "auto"}, {"kind": "human", "cause": "confirm"},
                     {"kind": "human", "cause": "missing info"}]},
        {"id": "C4", "risk": "low",
         "touches": [{"kind": "auto"}, {"kind": "auto"},
                     {"kind": "human", "cause": "approval"}]},
        {"id": "C5", "risk": "high",
         "touches": [{"kind": "auto"}, {"kind": "human", "cause": "review"},
                     {"kind": "human", "cause": "review"},
                     {"kind": "human", "cause": "sign-off"}]},
        {"id": "C6", "risk": "low",
         "touches": [{"kind": "auto"}]},
    ]
    assert count_human(cases[0]) == 1
    assert count_human(cases[2]) == 2
    assert count_human(cases[4]) == 3
    assert count_human(cases[5]) == 0

    assert extra_touches(cases[0]) == []
    assert extra_touches(cases[2]) == [{"cause": "missing info"}]
    assert len(extra_touches(cases[4])) == 2

    # Tag counts.
    tc = tag_counts(cases)
    assert tc["missing info"] == 1
    assert tc["review"] == 1
    assert tc["sign-off"] == 1

    # Low-risk share.
    share, n = low_risk_ok(cases)
    assert n == 5
    assert share == 4 / 5

    # Empty touches.
    empty = {"id": "E", "risk": "low", "touches": []}
    assert count_human(empty) == 0
    assert extra_touches(empty) == []

    # Human touch without cause gets "unknown".
    nocause = {"id": "N", "risk": "low",
               "touches": [{"kind": "human"}]}
    assert extra_touches(nocause) == []
    assert count_human(nocause) == 1

    # Two human touches, second without cause.
    two = {"id": "T", "risk": "low",
           "touches": [{"kind": "human", "cause": "a"},
                       {"kind": "human"}]}
    assert extra_touches(two) == [{"cause": "unknown"}]

    print("selftest PASS")
    print("  human touches counted per case")
    print("  extra touches tagged by cause")
    print("  low-risk share %.0f%%" % (100 * share))
    print("  empty and missing-cause handled")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
