#!/usr/bin/env python3
"""Fix-lifetime tracker: days from receipt to recurrence per class.

The assumed USRT-REAL-774 tracks how long a repair held. Each repair has a
receipt day and, if it came back, a recurrence day. Days held is the gap.
The report groups repairs by problem class and shows the mean days held.
A validated class that recurs inside 30 days is a relapse.

  repair     one closed repair with a class, receipt day and recurrence day
  days held  recurrence day minus receipt day (or open if no recurrence)
  class      the problem class the repair belongs to
  mean       average days held per class
  relapse    a recurrence inside 30 days
  limit      days are coarse; a real recurrence can be missed

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import os
import sys


def days_held(r):
    rec = r.get("recurrence")
    if rec is None:
        return None
    return rec - r["receipt"]


def by_class(repairs):
    out = {}
    for r in repairs:
        cls = r["cls"]
        out.setdefault(cls, []).append(r)
    return out


def mean_days(repairs):
    vals = [days_held(r) for r in repairs if days_held(r) is not None]
    if not vals:
        return None
    return sum(vals) / len(vals)


def relapses(repairs, threshold=30):
    out = []
    for r in repairs:
        d = days_held(r)
        if d is not None and d < threshold:
            out.append(r)
    return out


def run():
    repairs = [
        {"id": "R1", "cls": "A", "receipt": 0, "recurrence": 45},
        {"id": "R2", "cls": "A", "receipt": 10, "recurrence": None},
        {"id": "R3", "cls": "A", "receipt": 20, "recurrence": 25},
        {"id": "R4", "cls": "B", "receipt": 0, "recurrence": 60},
        {"id": "R5", "cls": "B", "receipt": 5, "recurrence": 5},
        {"id": "R6", "cls": "C", "receipt": 0, "recurrence": None},
        {"id": "R7", "cls": "C", "receipt": 3, "recurrence": 100},
    ]
    print("repairs: %d" % len(repairs))
    print("")
    for r in repairs:
        d = days_held(r)
        status = "open" if d is None else "%d days" % d
        print("  %s class=%s receipt=%3d recurrence=%s held=%s"
              % (r["id"], r["cls"], r["receipt"],
                 r["recurrence"] if r["recurrence"] is not None else "-",
                 status))
    print("")
    groups = by_class(repairs)
    print("per class:")
    for cls in sorted(groups):
        rs = groups[cls]
        m = mean_days(rs)
        rls = relapses(rs, 30)
        print("  class %s: count=%d mean held=%s relapses=%d"
              % (cls, len(rs),
                 ("%.1f" % m) if m is not None else "open",
                 len(rls)))
    print("")
    all_rel = relapses(repairs, 30)
    print("relapses inside 30 days: %d" % len(all_rel))
    for r in all_rel:
        print("  %s class=%s held=%d days" % (r["id"], r["cls"],
              days_held(r)))
    print("")
    print("a fix-lifetime tracker reports days held per class. a validated")
    print("class that recurs inside 30 days is a relapse.")
    return 0


def selftest():
    repairs = [
        {"id": "R1", "cls": "A", "receipt": 0, "recurrence": 45},
        {"id": "R2", "cls": "A", "receipt": 10, "recurrence": None},
        {"id": "R3", "cls": "A", "receipt": 20, "recurrence": 25},
        {"id": "R4", "cls": "B", "receipt": 0, "recurrence": 60},
        {"id": "R5", "cls": "B", "receipt": 5, "recurrence": 5},
        {"id": "R6", "cls": "C", "receipt": 0, "recurrence": None},
        {"id": "R7", "cls": "C", "receipt": 3, "recurrence": 100},
    ]
    assert days_held(repairs[0]) == 45
    assert days_held(repairs[1]) is None
    assert days_held(repairs[4]) == 0

    groups = by_class(repairs)
    assert set(groups.keys()) == {"A", "B", "C"}
    assert len(groups["A"]) == 3

    assert mean_days(groups["A"]) == (45 + 5) / 2
    assert mean_days(groups["B"]) == (60 + 0) / 2
    assert mean_days(groups["C"]) == 97.0

    # Open class has mean over closed only.
    open_only = [{"id": "O", "cls": "D", "receipt": 0, "recurrence": None}]
    assert mean_days(open_only) is None

    # Relapses inside 30 days.
    rls = relapses(repairs, 30)
    assert len(rls) == 2
    assert {r["id"] for r in rls} == {"R3", "R5"}

    # Threshold boundary: exactly 30 is not a relapse.
    boundary = [{"id": "B", "cls": "X", "receipt": 0, "recurrence": 30}]
    assert relapses(boundary, 30) == []

    # Empty input.
    assert by_class([]) == {}
    assert mean_days([]) is None
    assert relapses([], 30) == []

    # Single recurrence day 0.
    zero = [{"id": "Z", "cls": "Z", "receipt": 5, "recurrence": 5}]
    assert days_held(zero[0]) == 0
    assert relapses(zero, 30) == [zero[0]]

    print("selftest PASS")
    print("  days held computed per repair")
    print("  mean per class: A=%.1f B=%.1f C=%.1f"
          % (mean_days(groups["A"]), mean_days(groups["B"]),
             mean_days(groups["C"])))
    print("  %d relapses inside 30 days" % len(rls))
    print("  open and empty handled")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
