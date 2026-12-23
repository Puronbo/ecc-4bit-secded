#!/usr/bin/env python3
"""Decision cost: what one decision costs in bytes and in repair chance.

The assumed USRT-REAL-731 continues fork_identity.py (REAL-730). A decision
names a record with a 32-byte datum. But the decision also adds a node to the
tree, and the tree is what the code must carry and repair. This tool measures
that price on the same tie:

  tie   4 nodes  one decision  (RA)
  fork  5 nodes  two decisions (RA and RB)
  join  6 nodes  three decisions (RA, RB and J)

For each tree it records the raw bytes, the sealed bytes and the block count
(the 64-bit raw code uses 9 bytes for each 8 data bytes). Then it estimates
the chance that the whole sealed tree survives, when each bit is flipped with
probability e and each block corrects one bit:

  p_block(e) = (1 - e) ** 72 + 72 * e * (1 - e) ** 71
  p_tree(e)  = p_block(e) ** blocks

The estimate assumes independent bit flips and one corrected bit in each
block. It is a model, not a measurement of a real channel. The measured part
is the size and the block count. A 1-bit flip in a block is repaired; two
flips in one block are not, and selftest shows both.

Commands:
  run       print the table and the price of one decision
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

ERROR_RATES = (1e-4, 1e-3)


def p_block(e):
    """Chance that a 9-byte block (72 bits) needs no repair or a 1-bit repair."""
    return (1.0 - e) ** 72 + 72.0 * e * (1.0 - e) ** 71


def survive(blocks, e):
    return p_block(e) ** blocks


def measure(nodes):
    raw = bi.canonical({"nodes": nodes})
    sealed = bi.ecc.encode_bytes64_raw_len(raw)
    return {
        "nodes": len(nodes),
        "raw": len(raw),
        "sealed": len(sealed),
        "blocks": len(sealed) // 9,
        "sealed_bytes": sealed,
        "raw_bytes": raw,
    }


def trees():
    nodes, (d0, da, db) = fi.build()
    n0, na, nb, ra, rb = nodes
    join, uj = rvi.decide("J", {"c": b"charlie-4"},
                          [ra["datum"], rb["datum"], da, db])
    assert not uj
    return {
        "tie": [n0, na, nb, ra],
        "fork": list(nodes),
        "join": nodes + [join],
    }


def run():
    rows = trees()
    print("tree  nodes  raw bytes  sealed bytes  blocks   survive@1e-4  "
          "survive@1e-3")
    for name, nodes in rows.items():
        m = measure(nodes)
        print("%-5s %5d %10d %13d %7d %13.4f %13.4f"
              % (name, m["nodes"], m["raw"], m["sealed"], m["blocks"],
                 survive(m["blocks"], ERROR_RATES[0]),
                 survive(m["blocks"], ERROR_RATES[1])))
    print("")
    tie = measure(rows["tie"])
    fork = measure(rows["fork"])
    join = measure(rows["join"])
    print("the price of one decision (raw bytes, sealed bytes, blocks):")
    print("  first decision   tree after it: %d, %d, %d"
          % (tie["raw"], tie["sealed"], tie["blocks"]))
    print("  second decision      +%d, +%d, +%d"
          % (fork["raw"] - tie["raw"], fork["sealed"] - tie["sealed"],
             fork["blocks"] - tie["blocks"]))
    print("  join decision        +%d, +%d, +%d"
          % (join["raw"] - fork["raw"], join["sealed"] - fork["sealed"],
             join["blocks"] - fork["blocks"]))
    print("")
    print("survive@1e-3: tie %.4f  fork %.4f  join %.4f"
          % (survive(tie["blocks"], 1e-3), survive(fork["blocks"], 1e-3),
             survive(join["blocks"], 1e-3)))
    print("survive@1e-4: tie %.4f  fork %.4f  join %.4f"
          % (survive(tie["blocks"], 1e-4), survive(fork["blocks"], 1e-4),
             survive(join["blocks"], 1e-4)))
    print("")
    print("one decision costs about %d bytes of tree and %d blocks."
          % (fork["raw"] - tie["raw"], fork["blocks"] - tie["blocks"]))
    print("the record datum is still 32 bytes (64 hex chars): %d."
          % len(bi.sha(fork["raw_bytes"])))
    print("the price is in the tree, not in the name.")
    print("")
    print("check: a 1-bit flip in the fork tree is repaired: %s"
          % (bi.ecc.decode_bytes64_raw_len(bi.flip_bits(fork["sealed_bytes"],
                                                       [0]))
             == fork["raw_bytes"]))
    two = bi.flip_bits(fork["sealed_bytes"], [0, 1])
    try:
        got = bi.ecc.decode_bytes64_raw_len(two)
        print("check: two flips in one block are not repaired: %s"
              % (got != fork["raw_bytes"]))
    except ValueError as exc:
        print("check: two flips in one block are not repaired: True (%s)"
              % exc)
    return 0


def selftest():
    rows = trees()
    tie = measure(rows["tie"])
    fork = measure(rows["fork"])
    join = measure(rows["join"])

    # Measured sizes of the same nodes as REAL-727 and REAL-730 (no head
    # field, so the fork tree is 74 bytes shorter than in REAL-730).
    assert tie["nodes"] == 4 and fork["nodes"] == 5 and join["nodes"] == 6
    assert tie["raw"] == 3880 and tie["sealed"] == 4374
    assert fork["raw"] == 5051 and fork["sealed"] == 5697
    assert join["raw"] == 6357 and join["sealed"] == 7164
    assert [tie["blocks"], fork["blocks"], join["blocks"]] == \
        [486, 633, 796]
    assert len(join["raw_bytes"]) == join["raw"]

    # Each decision adds bytes and blocks.
    assert fork["raw"] > tie["raw"] and join["raw"] > fork["raw"]
    assert fork["blocks"] - tie["blocks"] > 0
    assert join["blocks"] - fork["blocks"] > 0
    assert 1000 < fork["raw"] - tie["raw"] < 1600

    # The model: chance falls as the tree grows, at both error rates.
    for e in ERROR_RATES:
        assert 0.0 < survive(join["blocks"], e) < survive(fork["blocks"], e) \
            < survive(tie["blocks"], e) < 1.0
    assert abs(p_block(0.0) - 1.0) < 1e-15
    assert p_block(1e-6) > 0.9999

    # The name does not grow (64 hex chars = 32 bytes), and sealing is
    # reversible.
    assert len(bi.sha(tie["raw_bytes"])) == 64
    assert len(bi.sha(join["raw_bytes"])) == 64
    assert bi.ecc.decode_bytes64_raw_len(join["sealed_bytes"]) \
        == join["raw_bytes"]

    # One bit in one block is repaired; two bits in one block are not.
    sealed = fork["sealed_bytes"]
    assert bi.ecc.decode_bytes64_raw_len(bi.flip_bits(sealed, [0])) \
        == fork["raw_bytes"]
    assert bi.ecc.decode_bytes64_raw_len(
        bi.flip_bits(sealed, [9 * 100 + 4])) == fork["raw_bytes"]
    two = bi.flip_bits(sealed, [0, 1])
    try:
        got = bi.ecc.decode_bytes64_raw_len(two)
        assert got != fork["raw_bytes"]
    except ValueError:
        pass

    print("selftest PASS")
    print("  tie 4 nodes %d bytes sealed %d blocks" % (tie["raw"],
                                                       tie["blocks"]))
    print("  fork 5 nodes %d bytes sealed %d blocks" % (fork["raw"],
                                                        fork["blocks"]))
    print("  join 6 nodes %d bytes sealed %d blocks" % (join["raw"],
                                                        join["blocks"]))
    print("  each decision adds bytes and blocks, and lowers the modeled"
          " chance to survive")
    print("  the record datum stays 32 bytes")
    print("  one bit per block is repaired; two bits in one block are not")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
