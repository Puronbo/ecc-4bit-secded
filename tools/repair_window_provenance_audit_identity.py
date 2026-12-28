#!/usr/bin/env python3
"""Repair-window provenance: audit repair input windows.

A repair record declares a source window by first ESI and count. The
exact source symbols fed to the encoder must equal that contiguous
window. This tool flags gaps, stale symbols, and mismatched windows.

  first      first ESI of the declared window
  count      number of symbols in the window
  inputs     actual source ESIs fed to the encoder
  window     expected contiguous ESI list
  issues     list of problems found
  ok         True if inputs equal the window

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def expected_window(first, count):
    """Contiguous ESI list starting at first."""
    return [first + i for i in range(count)]


def audit_record(rec):
    first = rec["first"]
    count = rec["count"]
    inputs = rec["inputs"]
    window = expected_window(first, count)
    issues = []
    if len(inputs) != count:
        issues.append("count mismatch: %d inputs vs %d declared"
                      % (len(inputs), count))
    if inputs != window:
        # gaps or stale
        missing = [x for x in window if x not in inputs]
        extra = [x for x in inputs if x not in window]
        if missing:
            issues.append("gap: missing %s" % missing)
        if extra:
            issues.append("stale: extra %s" % extra)
        if not missing and not extra and len(inputs) == count:
            issues.append("order mismatch")
    return {
        "first": first,
        "count": count,
        "window": window,
        "inputs": list(inputs),
        "issues": issues,
        "ok": len(issues) == 0,
    }


def audit(records):
    return [audit_record(r) for r in records]


def failing(records):
    return [r for r in audit(records) if not r["ok"]]


def run():
    records = [
        {"first": 10, "count": 4, "inputs": [10, 11, 12, 13]},
        {"first": 10, "count": 4, "inputs": [10, 11, 13, 14]},
        {"first": 5, "count": 3, "inputs": [5, 6, 6]},
        {"first": 0, "count": 2, "inputs": [1, 0]},
    ]
    for r in audit(records):
        status = "ok" if r["ok"] else "FAIL"
        print("first=%d count=%d: %s" % (r["first"], r["count"], status))
        for issue in r["issues"]:
            print("  %s" % issue)
    print("")
    print("failing: %d" % len(failing(records)))
    return 0


def selftest():
    # clean window
    r = audit_record({"first": 0, "count": 3, "inputs": [0, 1, 2]})
    assert r["ok"] is True
    assert r["issues"] == []
    assert r["window"] == [0, 1, 2]
    # gap
    r = audit_record({"first": 0, "count": 3, "inputs": [0, 2, 3]})
    assert r["ok"] is False
    assert any("gap" in i for i in r["issues"])
    # stale
    r = audit_record({"first": 0, "count": 3, "inputs": [0, 1, 5]})
    assert r["ok"] is False
    assert any("stale" in i for i in r["issues"])
    # count mismatch
    r = audit_record({"first": 0, "count": 3, "inputs": [0, 1]})
    assert r["ok"] is False
    assert any("count mismatch" in i for i in r["issues"])
    # order mismatch
    r = audit_record({"first": 0, "count": 3, "inputs": [2, 1, 0]})
    assert r["ok"] is False
    assert any("order mismatch" in i for i in r["issues"])
    # duplicate stale+gap
    r = audit_record({"first": 10, "count": 2, "inputs": [10, 10]})
    assert r["ok"] is False
    # audit list
    recs = [{"first": 0, "count": 2, "inputs": [0, 1]},
            {"first": 5, "count": 2, "inputs": [5, 7]}]
    out = audit(recs)
    assert len(out) == 2
    assert out[0]["ok"] is True
    assert out[1]["ok"] is False
    assert len(failing(recs)) == 1

    print("selftest PASS")
    print("  clean, gap, stale, count, order")
    print("  audit list, failing")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())

