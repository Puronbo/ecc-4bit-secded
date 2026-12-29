#!/usr/bin/env python3
"""H (human and time) perspective audit.

The identity map matrix (section 3) has one H cell per problem. H stands
for the human and time perspective: expiry, clock skew, human factors.
This tool audits that column alone and reports rows where H is not exact.

  text       map text (identity-map.md contents)
  audit      list of H gap strings (one per non-exact H cell)
  ok         True if every H cell is exact
  counts     dict with exact, rhyme, untested totals for H
  rows       list of (row id, H value) pairs

Commands:
  run       scan the repo map
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import os
import sys


def _matrix_rows(text):
    rows = []
    for line in text.splitlines():
        if (line.startswith("| 7") or line.startswith("| 8")) \
                and line.count("|") == 9:
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) == 8:
                rows.append(cells)
    return rows


def rows(text):
    out = []
    for cells in _matrix_rows(text):
        out.append((cells[0], cells[7]))
    return out


def audit(text):
    out = []
    for rid, val in rows(text):
        if val != "exact":
            label = "untested" if val == "-" or not val else val
            out.append("%s: H is %s" % (rid, label))
    return out


def ok(text):
    return audit(text) == []


def counts(text):
    exact = 0
    rhyme = 0
    untested = 0
    for _, val in rows(text):
        if val == "exact":
            exact += 1
        elif val == "rhyme":
            rhyme += 1
        else:
            untested += 1
    return {"exact": exact, "rhyme": rhyme, "untested": untested}


def run():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    path = os.path.join(root, "docs", "identity-map.md")
    with open(path) as f:
        text = f.read()
    c = counts(text)
    g = audit(text)
    print("map: %s" % path)
    print("H exact: %d  rhyme: %d  untested: %d"
          % (c["exact"], c["rhyme"], c["untested"]))
    print("H gaps: %d" % len(g))
    print("")
    for line in g:
        print("  - %s" % line)
    print("")
    print("H perspective gaps listed; exact H cells are omitted.")
    return 0


def selftest():
    text = (
        "| 724 | exact | exact | exact | exact | exact | exact | exact |\n"
        "| 725 | exact | exact | exact | exact | exact | exact | rhyme |\n"
        "| 726 | exact | exact | exact | exact | exact | exact | - |\n"
    )
    r = rows(text)
    assert r == [("724", "exact"), ("725", "rhyme"), ("726", "-")]
    a = audit(text)
    assert len(a) == 2
    assert "725: H is rhyme" in a
    assert "726: H is untested" in a
    assert ok(text) is False
    perfect = "| 1 | exact | exact | exact | exact | exact | exact | exact |\n"
    assert ok(perfect) is True
    assert audit(perfect) == []
    c = counts(text)
    assert c == {"exact": 1, "rhyme": 1, "untested": 1}
    assert rows("") == []
    assert audit("") == []
    assert ok("") is True
    assert counts("") == {"exact": 0, "rhyme": 0, "untested": 0}
    # matrix row detection: 9 pipes only
    bad = "| 724 | q | `a.py` | x | y |\n"
    assert rows(bad) == []
    print("selftest PASS")
    print("  H column extraction, gaps, counts")
    print("  matrix row detection, empty input")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
