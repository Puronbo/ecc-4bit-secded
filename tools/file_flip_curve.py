#!/usr/bin/env python3
"""The real-file flip curve.

The repair formula is for one block. A file has many blocks, and a refused
block aborts the whole file. This tool checks the formula against a real
file by flipping bits at a given rate, many times, and counting how often
the file still decodes to the exact datum.

Commands:
  curve [size] [p] [trials]   Monte Carlo on a generated file of `size` bytes
  curve FILE [p] [trials]     Monte Carlo on a real file
  selftest                    fixed checks

Exit 0 on success. No file is written.
"""

import argparse
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "bindings", "python"))
import ecc  # noqa: E402
sys.path.insert(0, HERE)
import price_of_zero as pz  # noqa: E402


def load_data(arg):
    if os.path.isfile(arg):
        with open(arg, "rb") as f:
            return f.read(), arg
    size = int(arg)
    rng = random.Random(7)
    return bytes(rng.randrange(256) for _ in range(size)), "generated(%d)" % size


def trial(data, p, rng):
    sealed = ecc.encode_bytes64_raw_len(data)
    broken = bytearray(sealed)
    for i in range(len(broken)):
        for bit in range(8):
            if rng.random() < p:
                broken[i] ^= 1 << bit
    try:
        out = ecc.decode_bytes64_raw_len(bytes(broken))
    except Exception:
        return "refused"
    return "exact" if out == data else "wrong"


def cmd_curve(arg, p, trials):
    data, label = load_data(arg)
    rng = random.Random(2025)
    counts = {"exact": 0, "refused": 0, "wrong": 0}
    for _ in range(trials):
        counts[trial(data, p, rng)] += 1

    nb = pz.n_blocks_for_bytes(len(data))
    formula_exact = pz.file_exact(nb, p)
    formula_wrong = pz.file_wrong(nb, p)
    formula_refused = 1.0 - formula_exact - formula_wrong

    print("file: %s (%d bytes, %d blocks)" % (label, len(data), nb))
    print("bit error rate p = %g, trials = %d" % (p, trials))
    print("")
    print("%10s %10s %10s" % ("outcome", "observed", "formula"))
    for k in ("exact", "refused", "wrong"):
        obs = counts[k] / trials
        fm = {"exact": formula_exact, "refused": formula_refused, "wrong": formula_wrong}[k]
        print("%10s %10.4g %10.4g" % (k, obs, fm))
    print("")
    print("observed exact rate vs formula: %.4g vs %.4g"
          % (counts["exact"] / trials, formula_exact))
    return 0


def selftest():
    # zero p: every trial exact
    data = b"abc" * 10
    rng = random.Random(1)
    for _ in range(5):
        assert trial(data, 0.0, rng) == "exact"
    # high p: at least one refused or wrong in 20 trials (almost certain)
    bad = 0
    rng2 = random.Random(2)
    for _ in range(20):
        if trial(data, 0.1, rng2) != "exact":
            bad += 1
    assert bad > 0
    # formula for a single block at p=0
    assert pz.file_exact(1, 0.0) == 1.0
    print("selftest PASS")
    print("  zero p gives exact every time")
    print("  high p produces non-exact trials")
    print("  formula is consistent at p = 0")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=["curve", "selftest"])
    ap.add_argument("arg1", nargs="?")
    ap.add_argument("arg2", nargs="?")
    ap.add_argument("arg3", nargs="?")
    a = ap.parse_args()

    if a.command == "selftest":
        return selftest()
    arg = a.arg1 if a.arg1 else "256"
    p = float(a.arg2) if a.arg2 else 1e-4
    trials = int(a.arg3) if a.arg3 else 200
    return cmd_curve(arg, p, trials)


if __name__ == "__main__":
    sys.exit(main())
