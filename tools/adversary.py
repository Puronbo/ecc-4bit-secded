#!/usr/bin/env python3
"""Worst-case search: which bit flips fool the code?

The repair rate is measured with random flips. A random sample flatters a code
if the bad patterns are rare and structured. This tool searches the patterns
with no sampling, so the result is a floor, not an estimate.

Commands:
  block              all 1, 2, 3, and 4-bit patterns in one 72-bit block
  file BYTES [w]     all w-bit patterns over a sealed file of BYTES bytes
  selftest           fixed checks, no long run

A result is one of:
  exact     the decoder returned the datum
  refused   the decoder detected the error and stopped (exit 2 in the ledger)
  wrong     the decoder returned bytes that are not the datum (a silent error)

The last kind is the one the ledger catches with the SHA-256 record.

`block` looks at one 72-bit block with the raw decoder, so no length check is
in the way. `file` looks at a whole sealed file with the public decoder, which
adds the length guard. The two can disagree, and the difference is the point:
a guard on the length refuses a wrong length, but it cannot tell a wrong
length from a right one when the block decoder says "corrected".
"""

import itertools
import math
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "bindings" / "python"))

import ecc  # noqa: E402


def decode_file(blob: bytes) -> bytes:
    data, _ = ecc.decode_bytes64_raw_len_stats(blob)
    return data


def decode_block(blob: bytes) -> bytes:
    return ecc.decode_bytes64_raw(blob)


def classify(decode_fn, blob: bytes, datum: bytes) -> str:
    try:
        data = decode_fn(blob)
    except Exception:  # the binding raises ValueError on a detected error
        return "refused"
    return "exact" if data == datum else "wrong"


def search(sealed: bytes, datum: bytes, weight: int, decode_fn=decode_file,
           limit: int = 5):
    """Run every pattern of `weight` flips. Return counts and wrong examples."""
    bits = len(sealed) * 8
    base = bytearray(sealed)
    counts = {"exact": 0, "refused": 0, "wrong": 0}
    wrong = []
    for combo in itertools.combinations(range(bits), weight):
        broken = bytearray(base)
        for b in combo:
            broken[b // 8] ^= 1 << (b % 8)
        kind = classify(decode_fn, bytes(broken), datum)
        counts[kind] += 1
        if kind == "wrong" and len(wrong) < limit:
            wrong.append(combo)
    return counts, wrong


def block() -> int:
    datum = bytes(8)  # one block holds 8 data bytes
    sealed = ecc.encode_bytes64_raw(datum)
    print("one %d-byte block, %d bits, raw decoder (no length guard)"
          % (len(sealed), len(sealed) * 8))
    print()
    print("%6s %12s %8s %8s %8s" % ("flips", "patterns", "exact", "refused", "wrong"))
    worst = None
    for w in (1, 2, 3, 4):
        counts, wrong = search(sealed, datum, w, decode_fn=decode_block)
        total = counts["exact"] + counts["refused"] + counts["wrong"]
        print("%6d %12d %8d %8d %8d" % (w, total, counts["exact"], counts["refused"], counts["wrong"]))
        if counts["wrong"] and worst is None:
            worst = w
            for combo in wrong[:3]:
                print("       first wrong pattern: %s" % (combo,))
    print()
    if worst is None:
        print("No silent error in any pattern of 4 flips or fewer in one block.")
        print("One block repairs weight 1 and detects weight 2, 3, and 4.")
    else:
        print("The first silent error in one block has weight %d." % worst)
        print("Every wrong result is one flip away from a codeword, so the")
        print("decoder did its job: the received word is nearer to another")
        print("codeword than to the datum. That needs two codewords four bits")
        print("apart, so the minimum distance of the block is exactly 4.")
        print("The code corrects one error and detects two, as designed. It does")
        print("not promise to detect three, and it does not.")
    return 0


def file(size: int, weight: int) -> int:
    rng = random.Random(2024 + size)
    datum = bytes(rng.randrange(256) for _ in range(size))
    sealed = ecc.encode_bytes64_raw_len(datum)
    bits = len(sealed) * 8
    print("datum %d bytes, sealed %d bytes (%d bits), flips %d"
          % (size, len(sealed), bits, weight))
    print("patterns %d" % math.comb(bits, weight))
    print()
    counts, wrong = search(sealed, datum, weight)
    total = counts["exact"] + counts["refused"] + counts["wrong"]
    print("%12s %8s %8s %8s" % ("patterns", "exact", "refused", "wrong"))
    print("%12d %8d %8d %8d" % (total, counts["exact"], counts["refused"], counts["wrong"]))
    for combo in wrong:
        print("  silent error at bits %s" % (combo,))
        print("    bytes touched: %s" % sorted({b // 8 for b in combo}))
    return 0


def selftest() -> int:
    datum = bytes(8)
    sealed = ecc.encode_bytes64_raw(datum)
    print("selftest")

    # Every one-bit flip is repaired by the raw block decoder.
    ok = 0
    for bit in range(len(sealed) * 8):
        broken = bytearray(sealed)
        broken[bit // 8] ^= 1 << (bit % 8)
        ok += classify(decode_block, bytes(broken), datum) == "exact"
    print("  1-bit flips repaired: %d of %d" % (ok, len(sealed) * 8))
    assert ok == len(sealed) * 8

    # Every two-bit flip is refused, never silently wrong. This uses the raw
    # block decoder, so no length guard can hide a wrong correction.
    counts, _ = search(sealed, datum, 2, decode_fn=decode_block)
    print("  2-bit flips refused: %d, wrong: %d" % (counts["refused"], counts["wrong"]))
    assert counts["wrong"] == 0

    # The file decoder takes the length word from the first block. Eight zero
    # bytes mean an empty datum, so the raw block above decodes to b"".
    assert decode_file(sealed) == b"", "an empty length word must give empty data"
    datum16 = bytes(range(16))
    assert decode_file(ecc.encode_bytes64_raw_len(datum16)) == datum16
    print("  the file decoder reads the length word from the first block")

    print("selftest PASS")
    return 0


def main() -> int:
    ap_args = sys.argv[1:]
    if not ap_args:
        print(__doc__)
        return 1
    command = ap_args[0]
    if command == "block":
        return block()
    if command == "selftest":
        return selftest()
    if command == "file":
        if len(ap_args) < 2:
            print("file needs a byte count")
            return 1
        size = int(ap_args[1])
        weight = int(ap_args[2]) if len(ap_args) > 2 else 3
        if size < 1 or weight < 1:
            print("size and weight must be positive")
            return 1
        return file(size, weight)
    print("unknown command: %s" % command)
    return 1


if __name__ == "__main__":
    sys.exit(main())
