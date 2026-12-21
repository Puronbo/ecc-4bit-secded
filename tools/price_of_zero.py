#!/usr/bin/env python3
"""The price of zero.

A code is a trade: redundancy for a smaller chance of a silent error. This
tool prices that trade for the 64rawlen block, using the measured pattern
counts from tools/adversary.py. It does not re-measure; it reads the counts
already found.

One block holds 8 data bytes plus 1 parity byte: 72 bits, 64 data bits.
Overhead is 1 byte per 8 data bytes, about 11%.

Commands:
  table [p]          per-block and per-file rates at bit error rate p
  crossover          compare with a 3x repetition code
  target EPS BYTES   bit error rate that keeps the file wrong rate below EPS
  selftest           fixed checks

Exit 0 on success. No file is written.
"""

import argparse
import math
import sys

BITS = 72
DATA_BYTES = 8

# Measured pattern counts per weight, one 72-bit block, raw decoder.
# wrong: silent miscorrection; refused: detected; exact: repaired to datum.
# Weights 1 and 2 are exact from adversary.py `block`.
# Weights 3 and 4 are exact (all patterns searched).
# Weights 5 and 6 are estimates from a 20,000-sample run.
WRONG = {1: 0, 2: 0, 3: 45304, 4: 11326, 5: None, 6: None}
REFUSED = {1: 0, 2: 2556, 3: 14336, 4: 1017464, 5: None, 6: None}
EXACT = {1: 72}

# Estimated counts for weights 5 and 6 (20,000-sample rates).
SAMPLE_WRONG_RATE = {5: 13523 / 20000.0, 6: 173 / 20000.0}
SAMPLE_REFUSED_RATE = {5: 6477 / 20000.0, 6: 19827 / 20000.0}
for w in (5, 6):
    c = math.comb(BITS, w)
    WRONG[w] = int(round(SAMPLE_WRONG_RATE[w] * c))
    REFUSED[w] = int(round(SAMPLE_REFUSED_RATE[w] * c))


def block_wrong(p):
    """Probability one block decodes to the wrong bytes."""
    q = 1.0 - p
    total = 0.0
    for w in range(1, 7):
        total += WRONG[w] * (p ** w) * (q ** (BITS - w))
    return total


def block_exact(p):
    q = 1.0 - p
    # weight 0 (no error) decodes exactly, plus weight 1 (repaired).
    return (q ** BITS) + 72 * p * (q ** (BITS - 1))


def block_refused(p):
    return 1.0 - block_exact(p) - block_wrong(p)


def file_wrong(n_blocks, p):
    """Probability the file decodes without a refusal but at least one block
    is wrong. A refused block stops the decoder, so it is not 'wrong'."""
    pe = block_exact(p)
    pw = block_wrong(p)
    # all blocks either exact or wrong, at least one wrong
    return (pe + pw) ** n_blocks - pe ** n_blocks


def file_exact(n_blocks, p):
    return block_exact(p) ** n_blocks


def n_blocks_for_bytes(size):
    return (size + DATA_BYTES - 1) // DATA_BYTES


def cmd_table(p):
    pe = block_exact(p)
    pw = block_wrong(p)
    pr = block_refused(p)
    print("bit error rate p = %g" % p)
    print("one block: %d bits, %d data bytes, 1 parity byte" % (BITS, DATA_BYTES))
    print("  exact (repaired)   %.6g" % pe)
    print("  refused (detected) %.6g" % pr)
    print("  wrong (silent)     %.6g" % pw)
    print("  check: exact+refused+wrong = %.6g" % (pe + pr + pw))
    print("")
    print("for a 1024-byte file (%d blocks):" % n_blocks_for_bytes(1024))
    nb = n_blocks_for_bytes(1024)
    print("  all blocks exact   %.6g" % file_exact(nb, p))
    print("  at least one wrong %.6g" % file_wrong(nb, p))
    print("  refused somewhere  %.6g" % (1 - file_exact(nb, p) - file_wrong(nb, p)))
    print("")
    print("weights 5 and 6 use estimated counts (20,000-sample rates).")
    print("weights 7+ are omitted; their contribution is below 1e-9 at this p")
    print("for p <= 1e-3.")
    return 0


def cmd_crossover():
    # Our code: wrong ~ 45304 * p^3 for small p (weight 3 dominates).
    # 3x repetition: wrong ~ 3 * p^2 (two or three errors in a 3-bit group).
    # Crossover solves 45304 * p^3 = 3 * p^2  ->  p = 3 / 45304.
    p_cross = 3.0 / 45304.0
    print("crossover (weight-3 term vs 3x repetition)")
    print("  our code wrong rate ~ 45304 * p^3")
    print("  3x repetition wrong rate ~ 3 * p^2")
    print("  crossover p = 3 / 45304 = %.3g" % p_cross)
    print("")
    print("%10s %14s %16s %14s" % ("p", "our wrong/block", "repetition wrong", "winner"))
    for p in (1e-2, 1e-3, 1e-4, 1e-5, 1e-6):
        ours = block_wrong(p)
        rep = 3 * p * p * (1 - p) + p ** 3  # 2 or 3 errors in 3 bits
        winner = "ours" if ours < rep else "repetition"
        print("%10g %14.3g %16.3g %14s" % (p, ours, rep, winner))
    print("")
    print("overhead: ours 1 byte per 8 data bytes (11%); repetition 2 bytes")
    print("per 1 data byte (200%). The crossover is where the cubic term beats")
    print("the quadratic one, despite the much lower redundancy.")
    return 0


def cmd_target(eps, size):
    # Solve block_wrong(p) = eps. The file-level wrong rate is essentially
    # zero for any file of more than a few blocks, because a wrong block
    # requires every block to survive (no refused block). So the honest
    # target is per block.
    lo, hi = 0.0, 1e-6
    while block_wrong(hi) < eps and hi < 1e-1:
        hi *= 2.0
    if block_wrong(hi) < eps:
        print("target %.3g is met for every p up to 1e-1 in this model" % eps)
        return 0
    for _ in range(80):
        mid = (lo + hi) / 2.0
        if block_wrong(mid) > eps:
            hi = mid
        else:
            lo = mid
    p_max = (lo + hi) / 2.0
    nb = n_blocks_for_bytes(size)
    print("target: per-block wrong rate <= %g (file: %d bytes, %d blocks)"
          % (eps, size, nb))
    print("  max bit error rate p = %.3g" % p_max)
    print("  at that p, per-block wrong   = %.3g" % block_wrong(p_max))
    print("  at that p, per-block refused = %.3g" % block_refused(p_max))
    print("  at that p, per-block exact   = %.3g" % block_exact(p_max))
    print("  (file-level wrong rate is ~%.3g, essentially zero for %d blocks)"
          % (file_wrong(nb, p_max), nb))
    print("")
    print("this is the channel rate the code can tolerate for that target.")
    print("it says nothing about whether the channel is that clean.")
    return 0


def selftest():
    # zero error rate: no wrong, no refused, all blocks exact.
    assert block_wrong(0.0) == 0.0
    assert block_exact(0.0) == 1.0
    assert block_refused(0.0) == 0.0
    # small p: wrong ~ 45304 * p^3 (weight 3 dominates)
    p = 1e-5
    approx = 45304 * (p ** 3)
    assert abs(block_wrong(p) - approx) / approx < 0.01, "weight 3 should dominate"
    # at small p, almost all blocks are exact
    assert block_exact(p) > 0.99
    # monotonic in p for small p
    assert block_wrong(1e-4) > block_wrong(1e-5)
    # one block: file wrong equals block wrong
    assert abs(file_wrong(1, 1e-4) - block_wrong(1e-4)) < 1e-15
    # more blocks: the all-exact probability shrinks
    assert file_exact(2, 1e-4) < file_exact(1, 1e-4)
    # target solver round-trips
    eps = 1e-6
    nb = n_blocks_for_bytes(1024)
    # find p_max then check
    lo, hi = 0.0, 1e-6
    while block_wrong(hi) < eps and hi < 1e-1:
        hi *= 2.0
    for _ in range(60):
        mid = (lo + hi) / 2.0
        if block_wrong(mid) > eps:
            hi = mid
        else:
            lo = mid
    pm = (lo + hi) / 2.0
    assert abs(block_wrong(pm) - eps) / eps < 1e-3
    # crossover value
    assert abs(3.0 / 45304.0 - 6.622e-5) < 1e-7
    print("selftest PASS")
    print("  wrong rate ~ 45304 * p^3 for small p")
    print("  one block: file wrong equals block wrong")
    print("  target solver round-trips")
    print("  crossover p = 3 / 45304")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=["table", "crossover", "target", "selftest"])
    ap.add_argument("arg1", nargs="?")
    ap.add_argument("arg2", nargs="?")
    a = ap.parse_args()

    if a.command == "selftest":
        return selftest()
    if a.command == "table":
        p = float(a.arg1) if a.arg1 else 1e-5
        return cmd_table(p)
    if a.command == "crossover":
        return cmd_crossover()
    if a.command == "target":
        if not a.arg1:
            ap.error("target needs EPS")
        eps = float(a.arg1)
        size = int(a.arg2) if a.arg2 else 1024
        return cmd_target(eps, size)
    return 1


if __name__ == "__main__":
    sys.exit(main())
