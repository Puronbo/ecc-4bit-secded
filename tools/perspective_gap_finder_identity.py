#!/usr/bin/env python3
"""Perspective gap finder for the identity map.

The identity map matrix (section 3) has one cell per problem and per
perspective. A cell is `exact` when the tool measures that perspective,
`rhyme` when it is only a model, and `-` when it is not tested. This
tool scans the matrix and lists every cell that is not `exact`, so the
weak and untested spots become an actionable roadmap.

  text       map text (identity-map.md contents)
  audit      list of gap strings (one per non-exact cell)
  ok         True if every cell is exact
  gaps       dict row id -> list of (perspective, value) gaps
  summary    counts of exact, rhyme, and untested cells

Commands:
  run       scan the repo map
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import os
import re
import sys

PERSPECTIVES = ["R", "L", "O", "C", "N", "A", "H"]
PERSP_NAMES = {
    "R": "record", "L": "links", "O": "outside datum",
    "C": "cost", "N": "noise", "A": "adversary",
    "H": "human and time",
}


def _matrix_rows(text):
    rows = []
    for line in text.splitlines():
        if (line.startswith("| 7") or line.startswith("| 8")) \
                and line.count("|") == 9:
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) == 8:
                rows.append(cells)
    return rows


def gaps(text):
    out = {}
    for cells in _matrix_rows(text):
        rid = cells[0]
        row_gaps = []
        for idx, persp in enumerate(PERSPECTIVES):
            val = cells[idx + 1]
            if val != "exact":
                row_gaps.append((persp, val if val else "-"))
        if row_gaps:
            out[rid] = row_gaps
    return out


def audit(text):
    out = []
    for rid, row_gaps in gaps(text).items():
        for persp, val in row_gaps:
            label = "untested" if val == "-" else val
            out.append("%s: %s (%s) is %s"
                       % (rid, PERSP_NAMES[persp], persp, label))
    return out


def ok(text):
    return audit(text) == []


def summary(text):
    exact = 0
    rhyme = 0
    untested = 0
    rows = _matrix_rows(text)
    for cells in rows:
        for idx in range(7):
            val = cells[idx + 1]
            if val == "exact":
                exact += 1
            elif val == "rhyme":
                rhyme += 1
            else:
                untested += 1
    return {"rows": len(rows), "exact": exact,
            "rhyme": rhyme, "untested": untested}


def run():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    path = os.path.join(root, "docs", "identity-map.md")
    with open(path) as f:
        text = f.read()
    s = summary(text)
    g = gaps(text)
    print("map: %s" % path)
    print("rows: %d  exact: %d  rhyme: %d  untested: %d"
          % (s["rows"], s["exact"], s["rhyme"], s["untested"]))
    print("rows with gaps: %d" % len(g))
    print("")
    for rid in sorted(g, key=lambda x: int(x)):
        for persp, val in g[rid]:
            print("  %s %s: %s" % (rid, persp, val))
    print("")
    print("perspective gaps listed; exact cells are omitted.")
    return 0


def selftest():
    text = (
        "| 724 | exact | exact | exact | exact | exact | exact | rhyme |\n"
        "| 725 | exact | exact | exact | exact | - | - | rhyme |\n"
        "| 726 | exact | exact | exact | exact | exact | exact | exact |\n"
    )
    g = gaps(text)
    assert "724" in g
    assert g["724"] == [("H", "rhyme")]
    assert "725" in g
    assert ("N", "-") in g["725"]
    assert ("A", "-") in g["725"]
    assert "726" not in g
    a = audit(text)
    assert len(a) == 4
    assert any("724" in x and "human and time" in x for x in a)
    assert ok(text) is False
    perfect = "| 1 | exact | exact | exact | exact | exact | exact | exact |\n"
    assert ok(perfect) is True
    assert audit(perfect) == []
    assert gaps(perfect) == {}
    s = summary(text)
    assert s["rows"] == 3
    assert s["exact"] == 6 + 4 + 7
    assert s["rhyme"] == 1 + 1
    assert s["untested"] == 2
    # matrix row detection: 9 pipes only
    bad = "| 724 | q | `a.py` | x | y |\n"
    assert _matrix_rows(bad) == []
    # empty text
    assert gaps("") == {}
    assert audit("") == []
    assert ok("") is True
    print("selftest PASS")
    print("  gap list, exact/rhyme/untested counts")
    print("  matrix row detection, empty input")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
