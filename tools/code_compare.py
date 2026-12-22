#!/usr/bin/env python3
"""Comparing codes on the same footing.

Three ways to protect one block of 8 data bytes:

  no code      0% overhead; any bit error is a silent error
  SECDED       12.5% overhead; 8 data bytes + 1 parity byte (this code)
  3x repetition 200% overhead; each bit stored three times

The table gives the per-block silent-error rate at a bit error rate p.
The SECDED numbers come from the measured pattern counts in
tools/price_of_zero.py, not from a new run.

Commands:
  table [p]  compare at one or more p values (default: a fixed list)
  selftest   fixed checks

Exit 0 on success. No file is written.
"""

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import price_of_zero as pz  # noqa: E402

OVERHEAD = {"no code": 0.0, "SECDED": 1.0 / 8.0, "3x repetition": 2.0}


def nocode_wrong(p):
    """No code: any bit error in the 64 data bits is silently accepted."""
    return 1.0 - (1.0 - p) ** 64


def rep_wrong(p):
    """3x repetition on one unit: two or three errors in three copies."""
    return 3.0 * p * p * (1.0 - p) + p ** 3


def secded_wrong(p):
    return pz.block_wrong(p)


def table(p_values):
    print("%-10s %14s %14s %16s %10s"
          % ("p", "no code", "SECDED", "3x repetition", "winner"))
    for p in p_values:
        rates = [
            ("no code", nocode_wrong(p)),
            ("SECDED", secded_wrong(p)),
            ("3x repetition", rep_wrong(p)),
        ]
        winner = min(rates, key=lambda item: item[1])[0]
        print("%-10g %14.3g %14.3g %16.3g %10s"
              % (p, rates[0][1], rates[1][1], rates[2][1], winner))
    print("")
    print("overhead: no code 0%%, SECDED %.1f%%, 3x repetition %.0f%%"
          % (100 * OVERHEAD["SECDED"], 100 * OVERHEAD["3x repetition"]))
    print("SECDED uses the measured pattern counts (weights 7+ omitted).")
    print("At lower p the cubic SECDED term wins; at higher p repetition wins.")
    return 0


def selftest():
    # p = 0: no silent errors for any code.
    assert nocode_wrong(0.0) == 0.0
    assert secded_wrong(0.0) == 0.0
    assert rep_wrong(0.0) == 0.0
    # small p: no code ~ 64p; repetition ~ 3p^2; SECDED ~ 45304 p^3.
    p = 1e-6
    assert abs(nocode_wrong(p) - 64 * p) / (64 * p) < 1e-4
    assert abs(rep_wrong(p) - 3 * p * p) / (3 * p * p) < 1e-4
    assert secded_wrong(p) < rep_wrong(p) < nocode_wrong(p)
    # at p = 1e-3, repetition beats SECDED (cubic vs quadratic term).
    p = 1e-3
    assert rep_wrong(p) < secded_wrong(p) < nocode_wrong(p)
    # overhead ordering
    assert 0.0 < OVERHEAD["SECDED"] < OVERHEAD["3x repetition"]
    print("selftest PASS")
    print("  at small p: SECDED < repetition < no code")
    print("  at p = 1e-3: repetition < SECDED < no code")
    print("  overhead 0 < 12.5% < 200%")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=["table", "selftest"])
    ap.add_argument("p", nargs="*")
    a = ap.parse_args()
    if a.command == "selftest":
        return selftest()
    values = [float(x) for x in a.p] if a.p else [1e-3, 1e-4, 6.6e-5, 1e-5, 1e-6]
    return table(values)


if __name__ == "__main__":
    sys.exit(main())
