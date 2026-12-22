#!/usr/bin/env python3
"""Where the dangerous bits are.

Every 3-bit pattern in one 72-bit block can be searched with no sampling.
This tool counts how often each bit position takes part in a silent
miscorrection, so the risky positions are visible.

Commands:
  run        exhaustive 3-bit scan of one 72-bit block (8 data bytes)
  selftest   fixed checks

Exit 0 on success. No file is written.
"""

import itertools
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "bindings", "python"))
import ecc  # noqa: E402

BITS = 72


def scan(datum=bytes(8)):
    """Return per-bit wrong counts for every 3-bit pattern, and the total."""
    sealed = ecc.encode_bytes64_raw(datum)
    counts = [0] * BITS
    wrong = 0
    examples = []
    for combo in itertools.combinations(range(BITS), 3):
        b = bytearray(sealed)
        for bit in combo:
            b[bit // 8] ^= 1 << (bit % 8)
        try:
            out = ecc.decode_bytes64_raw(bytes(b))
        except ValueError:
            continue
        if out != datum:
            wrong += 1
            for bit in combo:
                counts[bit] += 1
            if len(examples) < 3:
                examples.append(combo)
    return counts, wrong, examples


def run():
    counts, wrong, examples = scan()
    total_patterns = BITS * (BITS - 1) * (BITS - 2) // 6
    data_bits = sum(counts[:64])
    parity_bits = sum(counts[64:])
    print("one 72-bit block: 64 data bits (0..63), 8 parity bits (64..71)")
    print("all %d three-bit patterns searched" % total_patterns)
    print("silent miscorrections (wrong): %d" % wrong)
    print("bit appearances in wrong patterns: %d" % sum(counts))
    print("  data bits:   %d (%.1f%%)" % (data_bits, 100.0 * data_bits / sum(counts)))
    print("  parity bits: %d (%.1f%%)" % (parity_bits, 100.0 * parity_bits / sum(counts)))
    print("")
    ranked = sorted(range(BITS), key=lambda i: (-counts[i], i))
    print("most dangerous bit positions:")
    print("%6s %8s %s" % ("bit", "wrong", "role"))
    for bit in ranked[:10]:
        role = "parity" if bit >= 64 else "data byte %d" % (bit // 8)
        print("%6d %8d %s" % (bit, counts[bit], role))
    print("")
    print("least dangerous:")
    for bit in ranked[-3:]:
        role = "parity" if bit >= 64 else "data byte %d" % (bit // 8)
        print("%6d %8d %s" % (bit, counts[bit], role))
    print("")
    print("first wrong patterns: %s" % (examples,))
    print("the sum of appearances is 3 x wrong = %d" % (3 * wrong))
    print("no single position is safe or always wrong: the pattern matters.")
    return 0


def selftest():
    # A smaller, fixed set of claims: 1-bit flips are never wrong; a scan of
    # the block finds wrong patterns and the per-bit counts add up to 3 x N.
    datum = bytes(8)
    sealed = ecc.encode_bytes64_raw(datum)
    for bit in range(BITS):
        b = bytearray(sealed)
        b[bit // 8] ^= 1 << (bit % 8)
        assert ecc.decode_bytes64_raw(bytes(b)) == datum
    counts, wrong, _ = scan()
    assert wrong == 45304, "wrong pattern count must match adversary block"
    assert sum(counts) == 3 * wrong
    assert len(counts) == BITS
    assert all(c > 0 for c in counts), "every bit takes part in some wrong pattern"
    print("selftest PASS")
    print("  all 72 one-bit flips repair to the datum")
    print("  3-bit wrong patterns: %d" % wrong)
    print("  per-bit appearances sum to 3 x wrong")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
