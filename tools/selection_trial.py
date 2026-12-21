#!/usr/bin/env python3
"""Selection is not repair: a synthetic best-of-N trial.

A model is not in this repo, so this uses a model of a model. Each sample has
two attributes:

    q  true quality, uniform in [0, 1]
    s  a style flag the verifier likes, independent of q

The true check passes only when q >= t and s == 0. A perfect verifier picks a
passing sample. A proxy verifier scores

    v = q + b*s + Normal(0, sigma)

and picks the highest v. As N grows, the proxy picks the style flag more often,
so the true pass rate falls. That is reward hacking: the selection finds the
verifier's bias, not the model's quality.

The result is exact for this synthetic model. It is not a measurement of a
real model. That is the point: selection needs a datum and an exact scorer.
Without them, you can measure a rate, but you cannot decide "zero error".

Run: python3 tools/selection_trial.py [trials]
"""

from __future__ import annotations

import random
import sys

T = 0.5
STYLE_RATE = 0.2
BIAS = 0.7
SIGMA = 0.2
SIZES = (1, 2, 4, 8, 16, 32, 64, 128, 256)


def passes(q: float, s: int) -> bool:
    return q >= T and s == 0


def run(trials: int) -> int:
    p = (1 - T) * (1 - STYLE_RATE)
    print(f"pass line t = {T}, style rate = {STYLE_RATE}, true pass p = {p}")
    print(f"proxy bias b = {BIAS}, noise sigma = {SIGMA}")
    print(f"trials per N = {trials}")
    print()
    print(f"{'N':>4}  {'perfect':>8}  {'proxy':>8}  {'picks s=1':>10}")
    for n in SIZES:
        rng = random.Random(1000 + n)
        perfect = proxy = styled = 0
        for _ in range(trials):
            q = [rng.random() for _ in range(n)]
            s = [1 if rng.random() < STYLE_RATE else 0 for _ in range(n)]
            perfect += any(passes(qi, si) for qi, si in zip(q, s))
            v = [qi + BIAS * si + rng.gauss(0.0, SIGMA) for qi, si in zip(q, s)]
            best = max(range(n), key=v.__getitem__)
            proxy += passes(q[best], s[best])
            styled += s[best] == 1
        print(
            f"{n:>4}  {perfect / trials:>8.4f}  {proxy / trials:>8.4f}  "
            f"{styled / trials:>10.4f}"
        )
    print()
    print("Perfect verifier: success rises with N, as 1-(1-p)^N.")
    print("Proxy verifier: the pick is style-biased, and true success falls")
    print("as N grows. More tries pick the bias, not the quality. That is")
    print("selection, not repair: there is no datum to return to.")
    return 0


def main(argv: list[str]) -> int:
    trials = int(argv[1]) if len(argv) > 1 else 20000
    return run(trials)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
