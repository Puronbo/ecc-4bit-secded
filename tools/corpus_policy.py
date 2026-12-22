#!/usr/bin/env python3
"""A policy for a corpus of files: pack size.

A corpus has many small files. Each sealed file needs its own sidecar datum.
Packing K files into one archive with one datum saves sidecar bytes, but a
single bad block in any file refuses the whole archive (every file must be
re-sent). This tool adds those two costs and finds the best pack size K.

  cost per file = datum_bytes / K + file_bytes * (1 - pe ** (K * blocks))

  pe is the measured per-block exact rate from tools/price_of_zero.py.

Commands:
  plan [p] [size] [files]  expected cost per file for each pack size
  selftest                 fixed checks

Exit 0 on success. No file is written.
"""

import argparse
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import price_of_zero as pz  # noqa: E402

DATUM_BYTES = 64          # raw SHA-256 as hex, or 32 raw bytes
DEFAULT_FILES = 1000
DEFAULT_SIZE = 64


def file_blocks(size):
    """64rawlen blocks for a datum of `size` bytes: 8-byte length + data."""
    return (size + 8 + 7) // 8


def cost_per_file(p, size, files, k):
    """Datum bytes per file plus expected re-sent bytes per file."""
    nb = file_blocks(size)
    pe = pz.block_exact(p)
    datum = DATUM_BYTES / float(k)
    resend = size * (1.0 - pe ** (k * nb))
    return datum + resend


def best_pack(p, size, files):
    scored = [(cost_per_file(p, size, files, k), k)
              for k in range(1, files + 1)]
    cost, k = min(scored, key=lambda item: (item[0], item[1]))
    return k, cost, scored


def plan(p, size, files):
    k, cost, scored = best_pack(p, size, files)
    nb = file_blocks(size)
    pe = pz.block_exact(p)
    print("corpus: %d files of %d bytes (%d blocks each), bit error rate p = %g"
          % (files, size, nb, p))
    print("datum per file: %d bytes; per-block exact rate: %.6g" % (DATUM_BYTES, pe))
    print("")
    print("%8s %14s %16s %16s" % ("pack K", "datum/file", "re-sent/file", "total/file"))
    shown = sorted({1, 2, 4, 8, 16, 32, 64, 128, max(1, k), files})
    for kk in shown:
        if kk > files:
            continue
        c = cost_per_file(p, size, files, kk)
        print("%8d %14.4g %16.4g %16.4g"
              % (kk, DATUM_BYTES / float(kk),
                 c - DATUM_BYTES / float(kk), c))
    print("")
    print("best pack size: K = %d -> %.4g bytes per file" % (k, cost))
    print("K = 1 (one sidecar per file): %.4g" % cost_per_file(p, size, files, 1))
    print("K = %d (one sidecar for all): %.4g"
          % (files, cost_per_file(p, size, files, files)))
    print("")
    print("small K pays more sidecar bytes; large K pays a larger re-send")
    print("when one block refuses. The best K balances the two.")
    return 0


def selftest():
    # p = 0: no re-send; one shared datum wins.
    k, _, _ = best_pack(0.0, DEFAULT_SIZE, DEFAULT_FILES)
    assert k == DEFAULT_FILES, "at p = 0 the largest pack is cheapest"
    assert cost_per_file(0.0, DEFAULT_SIZE, DEFAULT_FILES, k) == DATUM_BYTES / k
    # p > 0: an interior optimum exists, no worse than either end.
    p = 1e-4
    size = DEFAULT_SIZE
    files = DEFAULT_FILES
    k, cost, _ = best_pack(p, size, files)
    assert 1 < k < files
    assert cost <= cost_per_file(p, size, files, 1) + 1e-12
    assert cost <= cost_per_file(p, size, files, files) + 1e-12
    # larger p shrinks the best pack
    k_high, _, _ = best_pack(1e-3, size, files)
    assert k_high <= k
    # zero error: cost is just the sidecar share
    assert cost_per_file(0.0, size, files, 1) == DATUM_BYTES
    print("selftest PASS")
    print("  at p = 0 the largest pack is cheapest (sidecar only)")
    print("  at p > 0 the best pack is interior and beats both ends")
    print("  a higher p gives a smaller best pack")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=["plan", "selftest"])
    ap.add_argument("p", nargs="?")
    ap.add_argument("size", nargs="?")
    ap.add_argument("files", nargs="?")
    a = ap.parse_args()
    if a.command == "selftest":
        return selftest()
    return plan(float(a.p) if a.p else 1e-4,
                int(a.size) if a.size else DEFAULT_SIZE,
                int(a.files) if a.files else DEFAULT_FILES)


if __name__ == "__main__":
    sys.exit(main())
