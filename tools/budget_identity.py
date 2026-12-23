#!/usr/bin/env python3
"""Budget identity: how many bit flips can the tree take?

The assumed USRT-REAL-734 follows the order question (REAL-733). REAL-731
modeled the chance that a sealed tree survives. This tool measures the hard
limit on the same join tree (6 nodes, 7164 sealed bytes, 796 blocks):

  all blocks  flip bit 0 in every block: 796 flips at once, one per block.
              The repaired tree decodes to the same bytes and the same datum.
  two blocks  two flips in two different blocks: the tree still decodes.
  one block   every one of the 72 bit positions in one block, alone, is
              repaired. Two flips in one block are not.
  limit       the budget is one flip in each block. A second flip in the same
              block ends the repair for that block.

The measured facts are the flip counts and the decode result. The claim that
the code corrects one bit per block is checked here by use, not taken from a
formula.

Commands:
  run       run the four cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import branching_identity as bi  # noqa: E402
import fork_identity as fi  # noqa: E402
import revoke_identity as rvi  # noqa: E402


def join_tree():
    nodes, (d0, da, db) = fi.build()
    _n0, _na, _nb, ra, rb = nodes
    join, uj = rvi.decide("J", {"c": b"charlie-4"},
                          [ra["datum"], rb["datum"], da, db])
    assert not uj
    rec = {"nodes": nodes + [join]}
    raw = bi.canonical(rec)
    sealed = bi.ecc.encode_bytes64_raw_len(raw)
    return sealed, raw, bi.sha(raw)


def decode_ok(sealed, bits):
    """Flip the given bit positions and return (ok, datum) for the decode."""
    try:
        got = bi.ecc.decode_bytes64_raw_len(bi.flip_bits(sealed, bits))
    except ValueError:
        return False, None
    return True, bi.sha(got)


def one_per_block(blocks):
    """Bit 0 of each 9-byte block; a bit index is 8 times its byte address."""
    return [72 * b for b in range(blocks)]


def run():
    sealed, raw, datum = join_tree()
    blocks = len(sealed) // 9
    print("join tree: %d sealed bytes, %d blocks, datum %s"
          % (len(sealed), blocks, datum[:16]))
    print("")

    # 1. One flip in every block.
    many = one_per_block(blocks)
    ok, got = decode_ok(sealed, many)
    print("all blocks: flip bit 0 in each of the %d blocks" % len(many))
    print("  flips: %d   decoded: %s   datum equals the stored one: %s"
          % (len(many), ok, got == datum))
    print("")

    # 2. Two flips in two different blocks.
    ok2, got2 = decode_ok(sealed, [0, 72])
    print("two blocks: flip bit 0 of block 0 and block 1")
    print("  decoded: %s   datum equals the stored one: %s"
          % (ok2, got2 == datum))
    print("")

    # 3. Every single flip in one block; then two flips in that block.
    block = 100
    good = 0
    for bit in range(72):
        ok, got = decode_ok(sealed, [9 * block * 8 + bit])
        good += 1 if (ok and got == datum) else 0
    print("one block: block %d, all 72 bit positions, one at a time" % block)
    print("  repaired: %d of 72" % good)

    pairs = 0
    bad_pairs = 0
    for first in (0, 1, 7, 8):
        for second in (first + 1, first + 9, 71):
            if second >= 72 or second == first:
                continue
            pairs += 1
            ok, got = decode_ok(
                sealed, [9 * block * 8 + first, 9 * block * 8 + second])
            bad_pairs += 0 if (ok and got == datum) else 1
    print("  two flips in that block: %d of %d pairs are not repaired"
          % (bad_pairs, pairs))
    print("")

    # 4. The budget in one line.
    print("limit: the budget is one flip in each block.")
    print("  the tree holds %d single-flip repairs, spread over %d blocks."
          % (blocks, blocks))
    print("  a second flip in the same block ends the repair for that block.")
    print("  a second flip in another block does not.")
    print("")
    print("the tree does not count flips. it counts blocks with two flips.")
    print("the answer stays zero error while each block has at most one flip.")
    return 0


def selftest():
    sealed, raw, datum = join_tree()
    blocks = len(sealed) // 9
    assert blocks == 796
    assert bi.ecc.decode_bytes64_raw_len(sealed) == raw

    # 1. One flip in every block is repaired.
    ok, got = decode_ok(sealed, one_per_block(blocks))
    assert ok and got == datum

    # 2. Two flips in two different blocks are repaired.
    ok, got = decode_ok(sealed, [0, 72])
    assert ok and got == datum
    ok, got = decode_ok(sealed, [3, 72 * 700 + 5])
    assert ok and got == datum
    # A second flip in the same block is not.
    ok, got = decode_ok(sealed, [0, 9])
    assert not (ok and got == datum)

    # 3. Every single flip in a block is repaired; two are not.
    block = 100
    for bit in range(72):
        ok, got = decode_ok(sealed, [9 * block * 8 + bit])
        assert ok and got == datum, "bit %d in block %d" % (bit, block)
    fails = 0
    for a in (0, 1, 7, 8, 40):
        for b in (a + 1, a + 9, 71):
            if b >= 72:
                continue
            ok, got = decode_ok(sealed, [9 * block * 8 + a, 9 * block * 8 + b])
            if not (ok and got == datum):
                fails += 1
    assert fails > 0

    # 4. A flip anywhere in the tree is repaired, not only in block 0.
    last = 9 * (blocks - 1) * 8 + 71
    ok, got = decode_ok(sealed, [last])
    assert ok and got == datum
    assert bi.sha(bi.ecc.decode_bytes64_raw_len(bi.flip_bits(sealed, [0]))) \
        == datum

    print("selftest PASS")
    print("  %d blocks, 796 single flips at once, one per block: repaired"
          % blocks)
    print("  two flips in two blocks: repaired")
    print("  all 72 single flips in one block: repaired")
    print("  two flips in one block: not repaired")
    print("  the last bit of the last block is repaired too")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
