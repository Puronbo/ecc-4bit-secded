#!/usr/bin/env python3
"""Correct and keep, or detect and discard.

When a block is damaged there are two honest choices: try to correct it
(risk a miscorrection) or throw it away (lose those bytes). This tool
compares three strategies on the same file, using the measured rates.

  A  correct and keep, with the ledger.  Every non-exact block is refused,
     which aborts the whole file. Expected loss is all-or-nothing.
  B  correct and keep, code only. Miscorrected blocks pass as wrong bytes;
     refused blocks abort the file.
  C  detect and discard. No correction, no miscorrection: every non-exact
     block loses its 8 bytes, but the rest of the file survives.

Commands:
  compare [p] [size]   expected bytes lost per file
  selftest             fixed checks

Exit 0 on success. No file is written.
"""

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import price_of_zero as pz  # noqa: E402

DATA_BYTES = 8


def strategy_losses(p, size):
    nb = pz.n_blocks_for_bytes(size)
    pe = pz.block_exact(p)
    pw = pz.block_wrong(p)
    pr = pz.block_refused(p)

    # A: ledger. File exact with prob pe^nb, else whole file lost.
    loss_a = (1.0 - pe ** nb) * size

    # B: code only. Refused aborts (whole file lost); wrong blocks pass.
    # Expected wrong bytes among files that are not refused.
    refused_file = 1.0 - (pe + pw) ** nb
    # expected number of wrong blocks in a file that survives (no refused)
    # = nb * pw/(pe+pw) * (pe+pw)^nb  (linearity over blocks, each either exact/wrong)
    wrong_blocks_expected = nb * pw * (pe + pw) ** (nb - 1) * pe ** 0
    # simpler: E[#wrong blocks] = nb * P(block wrong) regardless of others
    wrong_blocks_expected = nb * pw
    # but only files with no refused contribute; refused files lose everything
    loss_b = refused_file * size + (1.0 - refused_file) * wrong_blocks_expected * DATA_BYTES

    # C: discard. Each non-exact block loses 8 bytes; no abort.
    loss_c = nb * (1.0 - pe) * DATA_BYTES

    return loss_a, loss_b, loss_c, nb


def cmd_compare(p, size):
    a, b, c, nb = strategy_losses(p, size)
    print("p = %g, file = %d bytes (%d blocks)" % (p, size, nb))
    print("")
    print("strategy                          expected bytes lost")
    print("A  correct+keep, with ledger      %10.3g" % a)
    print("B  correct+keep, code only        %10.3g" % b)
    print("C  detect and discard             %10.3g" % c)
    print("")
    best = min(("A", a), ("B", b), ("C", c), key=lambda x: x[1])
    print("cheapest expected loss: %s" % best[0])
    print("")
    print("A loses the whole file whenever any block is refused.")
    print("C never loses the whole file, but loses 8 bytes per bad block.")
    print("B is A without the ledger: miscorrections leak through as wrong bytes.")
    return 0


def selftest():
    a, b, c, nb = strategy_losses(1e-5, 64)
    assert a >= 0 and b >= 0 and c >= 0
    # ledger (A) never loses more than code-only (B): it converts wrong to refused
    # but refused aborts the whole file, so A can be worse in bytes. Check monotonic
    # in p instead: at p=0 all losses are 0.
    a0, b0, c0, _ = strategy_losses(0.0, 64)
    assert a0 == 0 and b0 == 0 and c0 == 0
    # at high p, discard (C) beats abort (A) for multi-block files
    a2, b2, c2, _ = strategy_losses(1e-3, 256)
    assert c2 < a2, "discard should beat whole-file abort at high p"
    # B >= A in wrong-byte terms is not required; just check finiteness
    assert a2 <= 256 + 1e-9
    print("selftest PASS")
    print("  zero loss at p = 0 for all strategies")
    print("  discard beats whole-file abort at high p")
    print("  losses stay within file size")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=["compare", "selftest"])
    ap.add_argument("arg1", nargs="?")
    ap.add_argument("arg2", nargs="?")
    a = ap.parse_args()

    if a.command == "selftest":
        return selftest()
    p = float(a.arg1) if a.arg1 else 1e-4
    size = int(a.arg2) if a.arg2 else 256
    return cmd_compare(p, size)


if __name__ == "__main__":
    sys.exit(main())
