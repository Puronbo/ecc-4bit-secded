#!/usr/bin/env python3
"""Quiet window: collapse repeated observations into one entry.

The assumed USRT-REAL-771 reduces noise in the repair ledger. Repeated
identical observations of the same problem inside one time window collapse
into one entry with a repeat count. Distinct state changes are kept.

  observations  a list of (time, problem class) pairs
  window        a time span in seconds; repeats inside it collapse
  entry         one row: problem class, first time, repeat count
  reduction     rows before vs rows after
  fidelity      every distinct state change still appears once
  limit         a real change inside the window can be hidden by the count

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import os
import sys


def collapse(obs, window):
    """Collapse repeats of the same problem within window seconds."""
    if not obs:
        return []
    out = []
    cur = None
    for t, cls in sorted(obs, key=lambda x: x[0]):
        if (cur is not None and cur["class"] == cls
                and t - cur["first"] < window):
            cur["count"] += 1
            cur["last"] = t
        else:
            if cur is not None:
                out.append(cur)
            cur = {"class": cls, "first": t, "last": t, "count": 1}
    if cur is not None:
        out.append(cur)
    return out


def distinct_changes(obs):
    """State changes = adjacent different classes in time order."""
    changes = 0
    prev = None
    for t, cls in sorted(obs, key=lambda x: x[0]):
        if prev is not None and cls != prev:
            changes += 1
        prev = cls
    return changes


def distinct_changes_entries(entries):
    # An entry per distinct problem class that ever changed.
    return len(entries)


def run():
    # 1. A noisy stream: same problem repeated, then a change.
    obs = [
        (0, "A"), (5, "A"), (10, "A"), (15, "A"),
        (20, "B"), (25, "B"),
        (40, "A"), (45, "A"),
        (60, "C"),
    ]
    window = 30
    entries = collapse(obs, window)
    before = len(obs)
    after = len(entries)
    print("stream: %d observations, window %d s" % (before, window))
    print("  rows before: %d   rows after: %d   reduction: %d (%.0f%%)"
          % (before, after, before - after,
             100.0 * (before - after) / before))
    for e in entries:
        print("  %-3s first=%2d last=%2d count=%d"
              % (e["class"], e["first"], e["last"], e["count"]))
    print("")

    # 2. Fidelity: distinct state changes preserved.
    changes = distinct_changes(obs)
    print("distinct state changes in stream: %d" % changes)
    print("distinct problem classes in entries: %d" % len(entries))
    print("")

    # 3. Window too small: nothing collapses.
    small = collapse(obs, 1)
    print("window 1 s: rows %d (no collapse)" % len(small))
    print("")

    # 4. Window very large: everything of one class collapses.
    big = collapse(obs, 1000)
    print("window 1000 s: rows %d" % len(big))
    print("")

    print("a quiet window collapses repeats inside the window. distinct")
    print("state changes are kept as separate entries.")
    return 0


def selftest():
    obs = [
        (0, "A"), (5, "A"), (10, "A"), (15, "A"),
        (20, "B"), (25, "B"),
        (40, "A"), (45, "A"),
        (60, "C"),
    ]
    window = 30
    entries = collapse(obs, window)
    assert len(entries) < len(obs)
    assert len(entries) >= 3  # A, B, A, C at least
    # First entry is A with count 4.
    assert entries[0]["class"] == "A"
    assert entries[0]["count"] == 4
    assert entries[0]["first"] == 0
    assert entries[0]["last"] == 15

    # Fidelity: distinct problem classes present.
    classes = [e["class"] for e in entries]
    assert "A" in classes and "B" in classes and "C" in classes

    # Small window: no collapse.
    small = collapse(obs, 1)
    assert len(small) == len(obs)

    # Empty input.
    assert collapse([], 30) == []

    # Single observation.
    one = collapse([(7, "X")], 30)
    assert len(one) == 1 and one[0]["count"] == 1

    # Reduction > 50% on this stream.
    reduction = (len(obs) - len(entries)) / len(obs)
    assert reduction > 0.5

    # Window boundary: exactly window apart does not collapse.
    edge = collapse([(0, "A"), (30, "A")], 30)
    assert len(edge) == 2

    print("selftest PASS")
    print("  %d obs -> %d entries (%.0f%% reduction)"
          % (len(obs), len(entries), 100 * reduction))
    print("  distinct classes preserved")
    print("  small window: no collapse")
    print("  empty and single handled")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
