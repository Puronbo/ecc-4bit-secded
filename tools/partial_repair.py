#!/usr/bin/env python3
"""Partial repair: keep the good blocks.

A whole-file check is all or nothing: one refused block stops the decoder.
Per-block repair can keep the blocks that came back exact and mark the rest.
This tool encodes 32 bytes as four 9-byte blocks, damages three of them in
different ways, and prints the report with and without a per-block datum.

  code only       tells repaired from refused, but cannot tell wrong
  per-block datum tells exact, repaired, wrong, and refused apart

The report shows what a partial recovery keeps and what it must mark lost.

Commands:
  demo       four blocks with 0, 1, 2, and 3 bit flips
  selftest   fixed checks

Exit 0 on success. No file is written.
"""

import hashlib
import itertools
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "bindings", "python"))
import ecc  # noqa: E402

DATA_BYTES = 8


def blocks_of(sealed):
    return [sealed[i:i + 9] for i in range(0, len(sealed), 9)]


def flip_bits(block, bits):
    b = bytearray(block)
    for bit in bits:
        b[bit // 8] ^= 1 << (bit % 8)
    return bytes(b)


def classify(block, true_block, datum=None):
    """Return (status, out). With a datum, wrong is separate from repaired."""
    try:
        out, stats = ecc.decode_bytes64_raw_stats(block)
    except ValueError:
        return "refused", None
    if datum is not None and hashlib.sha256(out).hexdigest() != datum:
        return "wrong", out
    if stats["corrected_bits"]:
        return "repaired", out
    return ("exact", out) if out == true_block else ("repaired", out)


def find_miscorrect(block, true_block):
    """Find a 3-bit pattern in one block that decodes to wrong bytes."""
    for combo in itertools.combinations(range(72), 3):
        try:
            out = ecc.decode_bytes64_raw(flip_bits(block, combo))
        except ValueError:
            continue
        if out != true_block:
            return combo
    raise RuntimeError("no 3-bit miscorrection found")


def demo():
    data = bytes(range(32))
    sealed = ecc.encode_bytes64_raw(data)
    base = blocks_of(sealed)
    truths = [data[i:i + 8] for i in range(0, len(data), 8)]
    datums = [hashlib.sha256(t).hexdigest() for t in truths]
    assert len(base) == 4 and all(len(t) == 8 for t in truths)

    broken = list(base)
    broken[0] = flip_bits(base[0], (3,))            # one bit -> repaired
    broken[1] = flip_bits(base[1], (0, 9))           # two bits -> refused
    tri = find_miscorrect(base[2], truths[2])
    broken[2] = flip_bits(base[2], tri)              # three bits -> wrong
    # block 3 is clean

    print("4 blocks, 8 data bytes each; damage in blocks 0..2, block 3 clean")
    print("  block 0: 1 bit flipped")
    print("  block 1: 2 bits flipped")
    print("  block 2: 3 bits flipped at %s" % (tri,))
    print("")
    print("block  code-only  with-datum  kept")
    kept = []
    for i, blk in enumerate(broken):
        code_status, _ = classify(blk, truths[i])
        status, out = classify(blk, truths[i], datums[i])
        # with a datum: keep exact/repaired bytes; drop wrong/refused
        good = status in ("exact", "repaired")
        kept.append(out if good else None)
        print("%5d  %-9s  %-10s  %s"
              % (i, code_status, status, "yes" if good else "no"))
    print("")
    def show(pieces):
        return " ".join(p.hex() if p is not None else "??" * 8 for p in pieces)
    code_out = []
    for blk in broken:
        try:
            code_out.append(ecc.decode_bytes64_raw(blk))
        except ValueError:
            code_out.append(None)
    print("code:    %s" % show(code_out))
    print("kept:    %s" % show(kept))
    print("mark ?? for a lost block; the three good blocks keep their bytes.")
    print("")
    print("code only calls block 2 'repaired'; it cannot tell it is wrong.")
    print("the per-block datum is what separates wrong from repaired.")
    return 0


def selftest():
    data = bytes(range(32))
    truths = [data[i:i + 8] for i in range(0, len(data), 8)]
    datums = [hashlib.sha256(t).hexdigest() for t in truths]
    sealed = ecc.encode_bytes64_raw(data)
    base = blocks_of(sealed)
    # clean
    assert all(classify(b, t, d)[0] == "exact"
               for b, t, d in zip(base, truths, datums))
    # one bit in each block: repaired
    for i, b in enumerate(base):
        bad = flip_bits(b, (i,))
        assert classify(bad, truths[i], datums[i])[0] == "repaired"
    # two bits: refused
    bad = flip_bits(base[1], (0, 9))
    assert classify(bad, truths[1], datums[1])[0] == "refused"
    # three bits: find a miscorrection, and the datum marks it wrong
    tri = find_miscorrect(base[2], truths[2])
    bad = flip_bits(base[2], tri)
    status, out = classify(bad, truths[2], datums[2])
    assert status == "wrong" and out != truths[2]
    # without a datum the same block looks repaired, not refused
    code_status, _ = classify(bad, truths[2])
    assert code_status == "repaired"
    # the clean block still comes back exact in partial recovery
    assert classify(base[3], truths[3], datums[3])[0] == "exact"
    print("selftest PASS")
    print("  clean blocks are exact, 1-bit blocks are repaired")
    print("  2-bit blocks are refused, 3-bit miscorrections are wrong")
    print("  code only calls the wrong block 'repaired'; the datum catches it")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("demo", "selftest"):
        print(__doc__)
        return 1
    return demo() if sys.argv[1] == "demo" else selftest()


if __name__ == "__main__":
    sys.exit(main())
