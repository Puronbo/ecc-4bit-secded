#!/usr/bin/env python3
"""The contract ledger.

The claim: a checker's positive is exact only for a property with a stored
datum. The checker ledger used the compiled code as the datum. This tool uses
the program's output as the datum: a contract of watched inputs plus the bytes
the program returns for them.

A contract datum is coarser than a code datum. It accepts any program that
agrees on the watched inputs, so a change outside them passes unseen. This
tool measures how often that happens on a real module.

Three checkers run on the same one-bit mutants:

  B1  runs.       A pass means "it did not crash on the watched inputs".
  B2  contract.   A pass means "the watched outputs equal the datum".
  B3  code datum. A pass means "the program is the same", line numbers ignored.

B3 is the rule from checker_ledger.py, kept here for a fair comparison.

To judge the passes, the tool also runs every mutant on a wider grid of 28
inputs. The grid is a measuring stick, not part of any checker. The checkers
only look at the watched inputs.

Commands:
  run [n] [seed]     flip bits, compare the three checkers
  selftest           fixed cases, no random sample

Exit 0 on success. No file is written.

Warning: B1 and B2 must run the mutant. The runner is a separate Python
process with a one-second alarm per mutant. That is a speed limit, not a
sandbox. Do not run this tool on a file you do not trust.
"""

import argparse
import base64
import json
import os
import random
import signal
import subprocess
import sys
import warnings

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from checker_ledger import compile_bytes, line_blind_digest  # noqa: E402

# A small module with two arguments and three branches.
BASE = b'''def classify(n, k):
    if n < 0:
        return "neg"
    total = 0
    for i in range(n):
        total += i * k
    return "even" if total % 2 == 0 else "odd"
'''

# The contract: the inputs a caller watched.
WATCHED = ((0, 1), (1, 1), (2, 2), (3, 1))

# The measuring stick: more inputs, at the edge of the module's range.
GRID = tuple((n, k) for n in range(7) for k in range(4))
WATCHED_INDEX = [GRID.index(p) for p in WATCHED]

RUNNER = r'''
import base64, io, json, signal, sys, warnings
warnings.simplefilter("ignore")


def _stop(signum, frame):
    raise TimeoutError("alarm")

signal.signal(signal.SIGALRM, _stop)
grid = json.loads(sys.argv[1])
real = sys.stdout

def call(src):
    ns = {}
    signal.setitimer(signal.ITIMER_REAL, 1.0)
    try:
        exec(compile(src, "m", "exec"), ns)
        f = ns.get("classify")
        if not callable(f):
            return None
        quiet = io.StringIO()
        old = sys.stdout
        sys.stdout = quiet
        try:
            return [f(*pair) for pair in grid]
        finally:
            sys.stdout = old
    except BaseException:
        return None
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)

for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    real.write(json.dumps(call(base64.b64decode(line))) + "\n")
    real.flush()
'''


def grid_outputs(sources):
    """Run each source in one child process. Return a list of output lists,
    or None where the source did not run."""
    payload = ["%s\n" % base64.b64encode(s).decode("ascii") for s in sources]
    proc = subprocess.run(
        [sys.executable, "-c", RUNNER, json.dumps(GRID)],
        input="".join(payload).encode("ascii"),
        stdout=subprocess.PIPE,
        timeout=60 + 2 * len(sources),
        check=False,
    )
    lines = proc.stdout.decode("ascii", "replace").splitlines()
    if len(lines) != len(sources):
        raise RuntimeError("the runner returned %d results for %d sources"
                           % (len(lines), len(sources)))
    return [json.loads(x) for x in lines]


def mutate(src, rng):
    data = bytearray(src)
    bit = rng.randrange(len(data) * 8)
    data[bit // 8] ^= 1 << (bit % 8)
    return bytes(data)


def verdicts(src, code_datum):
    """Return True/False/None for B3 on one source."""
    code, _err = compile_bytes(src, "m")
    if code is None:
        return None
    return line_blind_digest(code) == code_datum


def run(n, rng):
    code, err = compile_bytes(BASE, "m")
    if code is None:
        print("the base module does not compile: %s" % err)
        return 1
    code_datum = line_blind_digest(code)

    ref = grid_outputs([BASE])[0]
    if ref is None:
        print("the base module did not run")
        return 1
    watched_datum = [ref[i] for i in WATCHED_INDEX]

    mutants = []
    while len(mutants) < n:
        m = mutate(BASE, rng)
        if m not in mutants:
            mutants.append(m)
    outs = grid_outputs(mutants)

    # Per checker: [passes, passes with the same grid behaviour, hidden change]
    rows = {"B1": [0, 0, 0], "B2": [0, 0, 0], "B3": [0, 0, 0]}
    broken = 0
    for src, out in zip(mutants, outs):
        b3 = verdicts(src, code_datum)
        if b3 is None:
            broken += 1
            continue
        if out is None:
            continue
        same_grid = out == ref
        passes = (
            ("B1", True),
            ("B2", [out[i] for i in WATCHED_INDEX] == watched_datum),
            ("B3", b3),
        )
        for label, ok in passes:
            if not ok:
                continue
            rows[label][0] += 1
            if same_grid:
                rows[label][1] += 1
            else:
                rows[label][2] += 1

    print("module    %d bytes, watched inputs %d of %d" % (len(BASE), len(WATCHED), len(GRID)))
    print("mutants   %d (one flipped bit each), %d do not compile" % (n, broken))
    print("")
    print("%-3s %-14s %8s %10s %8s" % ("", "checker", "passes", "same output", "hidden"))
    for label, what in (("B1", "runs"), ("B2", "contract"), ("B3", "code datum")):
        passes, same, hidden = rows[label]
        print("%-3s %-14s %8d %10d %8d" % (label, what, passes, same, hidden))
    print("")
    print("'same output'  the mutant passes and agrees with the datum on all")
    print("               %d grid inputs." % len(GRID))
    print("'hidden'       the mutant passes but disagrees on at least one grid")
    print("               input. The checker said yes to a different answer.")
    print("")
    print("B1 says yes to almost every mutant that still runs, so it is no")
    print("datum at all. B2 is exact for the watched inputs and blind outside")
    print("them. B3 is exact for the code, so it has no hidden pass.")
    print("")
    print("The watched input set is part of the datum. A contract that watches")
    print("4 of %d inputs leaves the rest unmeasured: %.0f%% of the grid."
          % (len(GRID), 100.0 * (len(GRID) - len(WATCHED)) / len(GRID)))
    print("Even the %d-input grid is a proxy, not a proof: two programs can"
          % len(GRID))
    print("agree on all of it and differ on an input it does not hold.")
    print("")
    print("B2 also runs untrusted code. The runner here has a one-second alarm")
    print("and no other protection. That is a real cost of an output datum.")
    return 0


def selftest():
    code, err = compile_bytes(BASE, "m")
    assert err is None, err
    code_datum = line_blind_digest(code)
    ref = grid_outputs([BASE])[0]
    assert ref is not None

    def watched(src):
        out = grid_outputs([src])[0]
        return None if out is None else [out[i] for i in WATCHED_INDEX]

    # The original passes every checker.
    assert verdicts(BASE, code_datum)
    assert watched(BASE) == [ref[i] for i in WATCHED_INDEX]

    # A change outside the module's range: same watched output, new grid output.
    edge = BASE.replace(b"if n < 0:", b"if n < 0 or n == 6:")
    assert watched(edge) == watched(BASE), "the edge case must be outside the watch"
    assert grid_outputs([edge])[0] != ref, "the edge case must change the grid"
    assert verdicts(edge, code_datum) is False, "B3 must refuse a new program"

    # A change inside the range: the watched output moves, so B2 refuses it.
    inner = BASE.replace(b"total % 2 == 0", b"total % 2 == 1")
    assert watched(inner) != watched(BASE), "the swap must change the watched output"
    assert verdicts(inner, code_datum) is False

    # A comment on a new first line: same program for B2, a new one for B3.
    shifted = b"# note\n" + BASE
    assert watched(shifted) == watched(BASE), "a comment must not change behaviour"
    assert verdicts(shifted, code_datum) is True, "B3 accepts a line shift by rule"

    # Broken syntax and a crash both fail every behaviour checker.
    broken = b"def classify(:\n"
    assert verdicts(broken, code_datum) is None
    crash = BASE.replace(b"total += i * k", b"raise SystemExit(total)")
    assert watched(crash) is None, "a crash must not count as a pass"

    # An endless loop must stop on the alarm, not hang the tool.
    hang = BASE.replace(b"total += i * k", b"while True:\n            pass")
    assert watched(hang) is None, "the alarm must stop an endless loop"

    # The mutator always changes the text.
    rng = random.Random(3)
    for _ in range(200):
        assert mutate(BASE, rng) != BASE

    print("selftest PASS")
    print("  a change at n == 6 keeps the watched output and moves the grid")
    print("  a change inside the watched range is refused by the contract")
    print("  a comment passes the contract; B3 accepts a line shift")
    print("  (a strict code datum would refuse it; B3 is line-blind by rule)")
    print("  broken syntax, a crash and an endless loop all fail")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=["run", "selftest"])
    ap.add_argument("n", nargs="?", type=int, default=400)
    ap.add_argument("seed", nargs="?", type=int, default=1)
    a = ap.parse_args()

    if a.command == "selftest":
        return selftest()
    if a.n <= 0:
        ap.error("n must be positive")
    return run(a.n, random.Random(a.seed))


if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.default_int_handler)
    sys.exit(main())
