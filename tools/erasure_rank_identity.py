#!/usr/bin/env python3
"""Erasure rank: which erasure patterns are recoverable.

For a linear code with generator matrix G (k rows, n columns), an
erasure pattern (surviving columns) is recoverable iff the submatrix of
G on those columns has rank k. This tool audits a list of patterns and
reports those that fail.

  G          k x n generator matrix (list of rows)
  survivors  list of surviving column indices
  rank       rank of the surviving columns
  recoverable  True iff rank == k

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys
from fractions import Fraction


def to_fraction_matrix(rows):
    return [[Fraction(x) for x in row] for row in rows]


def rank_matrix(rows):
    """Rank of a matrix (list of rows) over the rationals."""
    m = [row[:] for row in to_fraction_matrix(rows)]
    if not m:
        return 0
    rows_n = len(m)
    cols = len(m[0]) if rows_n else 0
    r = 0
    for c in range(cols):
        pivot = None
        for i in range(r, rows_n):
            if m[i][c] != 0:
                pivot = i
                break
        if pivot is None:
            continue
        m[r], m[pivot] = m[pivot], m[r]
        pv = m[r][c]
        m[r] = [x / pv for x in m[r]]
        for i in range(rows_n):
            if i != r and m[i][c] != 0:
                factor = m[i][c]
                m[i] = [m[i][j] - factor * m[r][j]
                        for j in range(cols)]
        r += 1
        if r == rows_n:
            break
    return r


def columns(matrix, indices):
    """Return submatrix (rows) restricted to given column indices."""
    return [[row[i] for i in indices] for row in matrix]


def erasure_recoverable(gen, survivors):
    k = len(gen)
    if not survivors:
        return k == 0
    sub = columns(gen, survivors)
    return rank_matrix(sub) == k


def audit_patterns(gen, patterns):
    """Return list of (pattern, recoverable) for each pattern."""
    out = []
    for p in patterns:
        out.append((list(p), erasure_recoverable(gen, p)))
    return out


def failing_patterns(gen, patterns):
    return [p for p in patterns if not erasure_recoverable(gen, p)]


def run():
    gen = [[1, 0, 1, 1],
           [0, 1, 1, 0]]
    patterns = [
        [0, 1],
        [0, 3],
        [2, 3],
        [0, 1, 2],
        [1, 3],
    ]
    print("generator:")
    for row in gen:
        print("  " + " ".join(str(x) for x in row))
    print("")
    for pat, ok in audit_patterns(gen, patterns):
        print("survivors %s: %s" % (pat, "recoverable" if ok
              else "FAIL"))
    print("")
    fails = failing_patterns(gen, patterns)
    print("failing patterns: %d" % len(fails))
    for p in fails:
        print("  %s" % p)
    return 0


def selftest():
    gen = [[1, 0, 1, 1],
           [0, 1, 1, 0]]
    assert rank_matrix(gen) == 2
    assert erasure_recoverable(gen, [0, 1]) is True
    assert erasure_recoverable(gen, [0, 2]) is True
    assert erasure_recoverable(gen, [0, 3]) is False
    assert erasure_recoverable(gen, [0]) is False
    assert erasure_recoverable(gen, [0, 1, 2]) is True
    res = audit_patterns(gen, [[0, 1], [0, 3]])
    assert res == [([0, 1], True), ([0, 3], False)]
    assert failing_patterns(gen, [[0, 1], [0, 3]]) == [[0, 3]]
    g2 = [[1, 0, 1], [0, 1, 1]]
    assert rank_matrix(g2) == 2
    assert erasure_recoverable(g2, [0, 1]) is True
    assert erasure_recoverable(g2, [1, 2]) is True
    assert erasure_recoverable(g2, [0, 2]) is True
    assert rank_matrix([]) == 0
    assert columns(gen, [0, 3]) == [[1, 1], [0, 0]]

    print("selftest PASS")
    print("  recoverable and failing patterns")
    print("  rank, audit, MDS identity")
    print("  empty, columns")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())

