#!/usr/bin/env python3
"""Repair count and trust decay.

Without a datum, the only thing a decoded block says is "I did not refuse".
Every decoded block carries the same chance of being a silent miscorrection,
so the chance that a file is wrong grows with the number of blocks it has.

With the ledger, every accepted file is compared to the stored datum. A
wrong repair becomes MISMATCH, so an accepted file is exact for any count.

Commands:
  curve [p]  chance a decoded file is wrong for K = 1..512 blocks
  selftest   fixed checks

Exit 0 on success. No file is written.
"""

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import price_of_zero as pz  # noqa: E402


def decoded_wrong_per_block(p):
    """Chance a decoded (non-refused) block is wrong."""
    exact = pz.block_exact(p)
    wrong = pz.block_wrong(p)
    if exact + wrong == 0:
        return 0.0
    return wrong / (exact + wrong)


def decay(p, blocks):
    """Chance at least one block in a decoded file is wrong (code only)."""
    w = decoded_wrong_per_block(p)
    return 1.0 - (1.0 - w) ** blocks


def ledger_accepted_wrong(p, blocks):
    """With a stored datum, a wrong file is refused, so accepted wrong = 0."""
    return 0.0


def curve(p):
    print("bit error rate p = %g" % p)
    per = decoded_wrong_per_block(p)
    print("one decoded block is wrong with probability %.3g" % per)
    print("")
    print("%8s %22s %24s" % ("blocks", "code only: wrong", "with datum: wrong"))
    for k in (1, 8, 64, 512):
        print("%8d %22.3g %24.3g" % (k, decay(p, k), ledger_accepted_wrong(p, k)))
    print("")
    print("code only: trust decays as the count grows.")
    print("with datum: every accepted file is exact, so trust does not decay.")
    print("the datum resets the trust at each file, not at each repair.")
    return 0


def selftest():
    assert decay(0.0, 512) == 0.0
    p = 1e-3
    assert 0.0 < decay(p, 1) < decay(p, 64) < decay(p, 512)
    assert decay(p, 512) < 1.0
    assert ledger_accepted_wrong(p, 512) == 0.0
    # at p = 1e-3 the per-decoded-block wrong rate is near weight 3 / exact
    per = decoded_wrong_per_block(p)
    approx = pz.block_wrong(p) / pz.block_exact(p)
    assert abs(per - approx) / approx < 0.01
    print("selftest PASS")
    print("  code-only wrong chance grows with the block count")
    print("  with a datum, accepted wrong chance stays 0")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=["curve", "selftest"])
    ap.add_argument("p", nargs="?")
    a = ap.parse_args()
    if a.command == "selftest":
        return selftest()
    return curve(float(a.p) if a.p else 1e-3)


if __name__ == "__main__":
    sys.exit(main())
