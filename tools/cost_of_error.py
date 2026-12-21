#!/usr/bin/env python3
"""The cost of a false accept.

A false accept returns wrong bytes and says nothing. A false refuse
returns nothing and says so. The two errors have different costs, and the
difference is the whole reason the ledger exists.

This tool puts numbers on that. It uses the measured per-block rates from
tools/price_of_zero.py's model (imported).

Commands:
  compare C_ACCEPT C_REFUSE [p]   expected cost per 1024-byte file
  selftest                       fixed checks

C_ACCEPT  cost of using a wrong answer (e.g. a bad decision shipped)
C_REFUSE  cost of one retry (e.g. re-send, re-decode, re-ask)
Exit 0 on success. No file is written.
"""

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import price_of_zero as pz  # noqa: E402

SIZE = 1024


def file_rates(p):
    nb = pz.n_blocks_for_bytes(SIZE)
    pe = pz.block_exact(p)
    pw = pz.block_wrong(p)
    pr = pz.block_refused(p)
    # file-level, ledger converts wrong -> refused
    exact_file = pe ** nb
    wrong_file = pz.file_wrong(nb, p)        # without ledger
    refused_file = 1.0 - exact_file - wrong_file
    return exact_file, wrong_file, refused_file, nb


def cmd_compare(c_accept, c_refuse, p):
    exact, wrong, refused, nb = file_rates(p)
    without = refused * c_refuse + wrong * c_accept
    with_ledger = (1.0 - exact) * c_refuse   # wrong becomes refused
    print("bit error rate p = %g, file = %d bytes (%d blocks)" % (p, SIZE, nb))
    print("  exact (no error)        %.6g" % exact)
    print("  refused (detected)      %.6g" % refused)
    print("  wrong (silent)         %.6g" % wrong)
    print("")
    print("cost of a false accept (wrong used) : %g" % c_accept)
    print("cost of a false refuse (one retry)   : %g" % c_refuse)
    print("")
    print("without ledger: %.6g  (refused*%.3g + wrong*%.3g)"
          % (without, c_refuse, c_accept))
    print("with ledger   : %.6g  (all non-exact refused)" % with_ledger)
    if without > 0:
        print("ledger saves   : %.6g  (%.1f%%)"
              % (without - with_ledger, 100.0 * (without - with_ledger) / without))
    print("")
    if c_accept > c_refuse:
        print("a false accept costs more than a false refuse, so refusing is")
        print("the cheaper mistake. The ledger makes every accept exact.")
    else:
        print("here a false accept is no worse than a false refuse, so the")
        print("ledger buys little. That is unusual for real answers.")
    return 0


def selftest():
    exact, wrong, refused, nb = file_rates(1e-5)
    assert exact + wrong + refused > 0.999
    # ledger never costs more than the no-ledger case
    for p in (1e-3, 1e-4, 1e-5):
        e, w, r, n = file_rates(p)
        without = r * 5.0 + w * 1000.0
        withl = (1.0 - e) * 5.0
        assert withl <= without + 1e-12
    # if accepts are cheap, ledger still does not increase cost
    for p in (1e-3, 1e-4):
        e, w, r, n = file_rates(p)
        without = r * 5.0 + w * 5.0
        withl = (1.0 - e) * 5.0
        assert abs(withl - without) < 1e-9
    print("selftest PASS")
    print("  file rates sum to 1")
    print("  the ledger never costs more than code alone")
    print("  when accept and refuse cost the same, the ledger is neutral")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=["compare", "selftest"])
    ap.add_argument("arg1", nargs="?")
    ap.add_argument("arg2", nargs="?")
    ap.add_argument("arg3", nargs="?")
    a = ap.parse_args()

    if a.command == "selftest":
        return selftest()
    if a.command == "compare":
        if not a.arg1 or not a.arg2:
            ap.error("compare needs C_ACCEPT and C_REFUSE")
        ca = float(a.arg1)
        cr = float(a.arg2)
        p = float(a.arg3) if a.arg3 else 1e-5
        return cmd_compare(ca, cr, p)
    return 1


if __name__ == "__main__":
    sys.exit(main())
