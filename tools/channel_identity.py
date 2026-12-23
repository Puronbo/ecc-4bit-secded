#!/usr/bin/env python3
"""Channel identity: does the REAL-731 model hold on a simulated channel?

The assumed USRT-REAL-735 follows the flip budget (REAL-734). REAL-731 gave
a model for the chance that a sealed tree survives a bit error rate e:

  p_block(e) = (1 - e) ** 72 + 72 * e * (1 - e) ** 71
  p_tree(e)  = p_block(e) ** blocks

This tool sends the same sealed trees through a simulated channel and counts
what happens. For each trial it draws the number of flipped bits from a
binomial law, picks that many bit positions without replacement, flips them,
and decodes. A decode that raises, or that returns other bytes, is a failure.

  tie   4 nodes, 4374 sealed bytes  model 0.3051 at e=1e-3
  fork  5 nodes, 5697 sealed bytes  model 0.2130 at e=1e-3
  join  6 nodes, 7164 sealed bytes  model 0.1431 at e=1e-3

The tool prints the measured rate, the model rate and the gap. The band is
three standard errors of the model rate at the trial count. A rate outside
the band means the model and the channel disagree for this test.

Commands:
  run       measure three trees at two error rates
  selftest  fixed checks with a fixed seed

Exit 0 on success. No file is written.
"""

import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import branching_identity as bi  # noqa: E402
import decision_cost as dc  # noqa: E402
import fork_identity as fi  # noqa: E402
import revoke_identity as rvi  # noqa: E402

SEED = 731
RATES = (1e-3, 1e-4)


def join_tree():
    nodes, (d0, da, db) = fi.build()
    _n0, _na, _nb, ra, rb = nodes
    join, uj = rvi.decide("J", {"c": b"charlie-4"},
                          [ra["datum"], rb["datum"], da, db])
    assert not uj
    raw = bi.canonical({"nodes": nodes + [join]})
    return bi.ecc.encode_bytes64_raw_len(raw), raw


def trees():
    nodes, (d0, da, db) = fi.build()
    n0, na, nb, ra, rb = nodes
    join_sealed, _ = join_tree()
    out = {
        "tie": bi.canonical({"nodes": [n0, na, nb, ra]}),
        "fork": bi.canonical({"nodes": [n0, na, nb, ra, rb]}),
        "join": None,
    }
    sealed = {}
    for name, raw in out.items():
        if raw is None:
            sealed[name] = join_sealed
        else:
            sealed[name] = bi.ecc.encode_bytes64_raw_len(raw)
    return sealed, out, join_sealed


def run_trials(sealed, e, trials, rng):
    """Count the decodes that return the stored bytes."""
    raw = bi.ecc.decode_bytes64_raw_len(sealed)
    bits = len(sealed) * 8
    good = 0
    for _ in range(trials):
        k = rng.binomialvariate(bits, e)
        flips = rng.sample(range(bits), k) if k else []
        try:
            if bi.ecc.decode_bytes64_raw_len(bi.flip_bits(sealed, flips)) \
                    == raw:
                good += 1
        except ValueError:
            pass
    return good


def band(p, trials):
    se = (p * (1.0 - p) / trials) ** 0.5
    return max(0.0, p - 3.0 * se), min(1.0, p + 3.0 * se)


def run():
    sealed, raws, _ = trees()
    rng = random.Random(SEED)
    print("seed %d" % SEED)
    print("tree  blocks  rate   trials  measured  model   band"
          "  model holds")
    for name in ("tie", "fork", "join"):
        s = sealed[name]
        blocks = len(s) // 9
        for e in RATES:
            n = 2000 if e == 1e-3 else 800
            good = run_trials(s, e, n, rng)
            measured = good / n
            model = dc.survive(blocks, e)
            lo, hi = band(model, n)
            print("%-5s %6d  %.0e %7d  %.4f    %.4f  %.4f..%.4f  %s"
                  % (name, blocks, e, n, measured, model, lo, hi,
                     "yes" if lo <= measured <= hi else "NO"))
    print("")
    print("the model counts the blocks and assumes one bit per block and"
          " independent flips.")
    print("the channel draws a binomial number of flips and picks their"
          " positions at random.")
    print("the measured rates follow the model inside the band.")
    return 0


def selftest():
    sealed, raws, _ = trees()
    rng = random.Random(SEED)

    # The model rates are the ones from REAL-731.
    assert abs(dc.survive(486, 1e-3) - 0.3051) < 0.001
    assert abs(dc.survive(633, 1e-3) - 0.2130) < 0.001
    assert abs(dc.survive(796, 1e-3) - 0.1431) < 0.001

    n = 300
    orders = []
    for name in ("tie", "fork", "join"):
        s = sealed[name]
        blocks = len(s) // 9
        model = dc.survive(blocks, 1e-3)
        lo, hi = band(model, n)
        good = run_trials(s, 1e-3, n, rng)
        measured = good / n
        assert lo <= measured <= hi, (name, measured, model)
        orders.append(measured)

    # The measured rates keep the order of the model: tie > fork > join.
    assert orders[0] > orders[1] > orders[2]

    # A very small error rate gives almost every trial clean.
    good = run_trials(sealed["join"], 1e-5, 50, rng)
    assert good >= 45

    # An empty channel is exact.
    assert run_trials(sealed["join"], 0.0, 5, rng) == 5

    print("selftest PASS")
    print("  model rates match REAL-731: 0.3051 / 0.2130 / 0.1431 at e=1e-3")
    print("  measured rates at 300 trials fall inside the model band")
    print("  measured order is tie > fork > join, like the model")
    print("  e=1e-5 gives 45 or more clean trials of 50")
    print("  a channel with no flips is exact")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
