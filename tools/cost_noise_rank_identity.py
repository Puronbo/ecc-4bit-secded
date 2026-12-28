#!/usr/bin/env python3
"""Cost-noise ranker: score open items by cost per actionable signal.

The assumed USRT-REAL-773 ranks open repair items by one score: estimated
cost divided by the number of actionable signals the item produced. A high
score means the item costs a lot and says little. Ranking by this score
puts the top emitters first.

  item       an open repair item with an estimated cost and a signal count
  signals    number of actionable signals the item produced
  score      estimated cost / actionable signals (higher is worse)
  rank       items sorted by score, highest first
  coverage   share of rows produced by the top items
  limit      cost and signal counts are estimates, not measured

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import os
import sys


def score(item):
    sigs = item.get("signals", 0)
    if sigs <= 0:
        return float("inf")
    return item.get("cost", 0) / sigs


def rank_items(items):
    return sorted(items, key=lambda x: (-score(x), x.get("id", "")))


def coverage(items, top_n):
    total_rows = sum(i.get("rows", 0) for i in items)
    top_rows = sum(i.get("rows", 0) for i in rank_items(items)[:top_n])
    if total_rows == 0:
        return 0.0
    return top_rows / total_rows


def run():
    items = [
        {"id": "I1", "cost": 100, "signals": 2, "rows": 40},
        {"id": "I2", "cost": 60, "signals": 5, "rows": 25},
        {"id": "I3", "cost": 30, "signals": 10, "rows": 15},
        {"id": "I4", "cost": 200, "signals": 1, "rows": 10},
        {"id": "I5", "cost": 10, "signals": 20, "rows": 10},
    ]
    ranked = rank_items(items)
    print("items: %d" % len(items))
    print("")
    for r, it in enumerate(ranked, 1):
        print("  #%d %-3s score=%6.1f cost=%3d signals=%2d rows=%2d"
              % (r, it["id"], score(it), it["cost"],
                 it["signals"], it["rows"]))
    print("")
    print("coverage by top 3 items: %.0f%%" % (100 * coverage(items, 3)))
    print("rows nobody acts on (score < 5): %d"
          % sum(i.get("rows", 0) for i in items if score(i) < 5))
    print("")
    print("a cost-noise ranker scores items as cost / signals. a high score")
    print("means the item costs a lot and says little.")
    return 0


def selftest():
    items = [
        {"id": "I1", "cost": 100, "signals": 2, "rows": 40},
        {"id": "I2", "cost": 60, "signals": 5, "rows": 25},
        {"id": "I3", "cost": 30, "signals": 10, "rows": 15},
        {"id": "I4", "cost": 200, "signals": 1, "rows": 10},
        {"id": "I5", "cost": 10, "signals": 20, "rows": 10},
    ]
    assert score(items[0]) == 50.0
    assert score(items[3]) == 200.0
    assert score(items[4]) == 0.5

    ranked = rank_items(items)
    assert [i["id"] for i in ranked] == ["I4", "I1", "I2", "I3", "I5"]

    # Coverage by top 3 > 70%.
    assert coverage(items, 3) > 0.7

    # Zero signals -> infinite score, sorts first.
    zero = {"id": "Z", "cost": 5, "signals": 0, "rows": 1}
    assert score(zero) == float("inf")
    ranked2 = rank_items(items + [zero])
    assert ranked2[0]["id"] == "Z"

    # Empty list.
    assert rank_items([]) == []
    assert coverage([], 3) == 0.0

    # Single item.
    single = [{"id": "S", "cost": 10, "signals": 2, "rows": 5}]
    assert rank_items(single) == single
    assert coverage(single, 1) == 1.0

    # Tie broken by id.
    t1 = {"id": "A", "cost": 10, "signals": 2, "rows": 1}
    t2 = {"id": "B", "cost": 10, "signals": 2, "rows": 1}
    assert [i["id"] for i in rank_items([t2, t1])] == ["A", "B"]

    print("selftest PASS")
    print("  scores computed as cost / signals")
    print("  ranked highest first")
    print("  top 3 coverage %.0f%%" % (100 * coverage(items, 3)))
    print("  zero signals and empty handled")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
