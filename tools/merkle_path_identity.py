#!/usr/bin/env python3
"""Merkle path identity: a multi-proof and its byte cost.

The assumed USRT-REAL-761 follows the cost perspective (REAL-736, 737).
A parent, a child, or a range of leaves can be proven against one Merkle
root. This tool builds a binary Merkle tree, records a proof for a single
leaf (parent path), for an internal node (child subtree), and for a range
of leaves (multi-proof with shared siblings removed), and measures the
byte cost of each.

  tree      binary Merkle tree over 8 leaves; root is one hash
  parent    proof for one leaf: the sibling hashes on the path to root
  child     proof for one internal node: siblings from that node to root
  range     proof for a contiguous range: union of leaf proofs with
            shared siblings counted once
  cost      bytes per proof and bytes saved by deduplication
  verify    each proof recomputes the root
  limit     a proof shows membership, not order beyond the tree shape

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import hashlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import branching_identity as bi  # noqa: E402


def sha(data):
    return hashlib.sha256(data).digest()


def leaf_hash(i):
    return sha(("leaf-%d" % i).encode())


def build_tree(leaves):
    """Return levels: levels[0] = leaves, levels[-1] = [root]."""
    levels = [list(leaves)]
    cur = list(leaves)
    while len(cur) > 1:
        nxt = []
        for i in range(0, len(cur), 2):
            left = cur[i]
            right = cur[i + 1] if i + 1 < len(cur) else cur[i]
            nxt.append(sha(left + right))
        levels.append(nxt)
        cur = nxt
    return levels


def sibling_index(i):
    return i ^ 1


def leaf_proof(levels, idx):
    """Return list of (level, sibling_index, sibling_hash) for one leaf."""
    out = []
    i = idx
    for level in range(len(levels) - 1):
        si = sibling_index(i)
        if si < len(levels[level]):
            out.append((level, si, levels[level][si]))
        else:
            out.append((level, i, levels[level][i]))
        i //= 2
    return out


def verify_leaf(levels, idx, leaf, proof):
    h = leaf
    i = idx
    for (level, si, sib) in proof:
        if i % 2 == 0:
            h = sha(h + sib)
        else:
            h = sha(sib + h)
        i //= 2
    return h == levels[-1][0]


def internal_proof(levels, node_level, node_index):
    """Proof from an internal node up to root."""
    out = []
    i = node_index
    level = node_level
    while level < len(levels) - 1:
        si = sibling_index(i)
        if si < len(levels[level]):
            out.append((level, si, levels[level][si]))
        else:
            out.append((level, i, levels[level][i]))
        i //= 2
        level += 1
    return out


def verify_internal(levels, node_level, node_index, node_hash, proof):
    h = node_hash
    i = node_index
    level = node_level
    for (lvl, si, sib) in proof:
        if i % 2 == 0:
            h = sha(h + sib)
        else:
            h = sha(sib + h)
        i //= 2
        level += 1
    return h == levels[-1][0]


def dedup_proofs(proofs):
    """Deduplicate sibling entries by (level, index). Return sorted list."""
    seen = set()
    out = []
    for proof in proofs:
        for (level, idx, h) in proof:
            key = (level, idx)
            if key not in seen:
                seen.add(key)
                out.append((level, idx, h))
    return out


def proof_bytes(proof):
    return len(proof) * 32


def run():
    n = 8
    leaves = [leaf_hash(i) for i in range(n)]
    levels = build_tree(leaves)
    root = levels[-1][0]
    print("tree: %d leaves, %d levels, root %s"
          % (n, len(levels), root.hex()[:16]))
    print("")

    # 1. Parent path: proof for one leaf.
    idx = 3
    p = leaf_proof(levels, idx)
    ok = verify_leaf(levels, idx, leaves[idx], p)
    print("parent: proof for leaf %d" % idx)
    print("  siblings on path: %d" % len(p))
    print("  bytes: %d" % proof_bytes(p))
    print("  verifies: %s" % ok)
    print("")

    # 2. Child subtree: proof for an internal node.
    # node at level 1, index 1 (covers leaves 2,3)
    node_hash = levels[1][1]
    cp = internal_proof(levels, 1, 1)
    cok = verify_internal(levels, 1, 1, node_hash, cp)
    print("child: proof for internal node (level 1, index 1)")
    print("  siblings on path: %d" % len(cp))
    print("  bytes: %d" % proof_bytes(cp))
    print("  verifies: %s" % cok)
    print("")

    # 3. Range: multi-proof for leaves 2..5.
    start, end = 2, 5
    indices = list(range(start, end + 1))
    proofs = [leaf_proof(levels, i) for i in indices]
    individual_bytes = sum(proof_bytes(p) for p in proofs)
    dedup = dedup_proofs(proofs)
    dedup_bytes = proof_bytes(dedup)
    saved = individual_bytes - dedup_bytes
    # verify each leaf individually
    all_ok = all(verify_leaf(levels, i, leaves[i],
                             leaf_proof(levels, i)) for i in indices)
    print("range: proof for leaves %d..%d" % (start, end))
    print("  leaves: %d" % len(indices))
    print("  individual proof bytes (sum): %d" % individual_bytes)
    print("  deduplicated sibling entries: %d" % len(dedup))
    print("  deduplicated bytes: %d" % dedup_bytes)
    print("  bytes saved by dedup: %d" % saved)
    print("  all leaves verify: %s" % all_ok)
    print("")

    # 4. Fault: wrong sibling breaks verification.
    bad_proof = [ (lvl, si, b"\x00" * 32) if lvl == 0 else e
                  for (lvl, si, e) in p ]
    # replace first sibling with zeros
    bad_proof = list(p)
    if bad_proof:
        lvl, si, _ = bad_proof[0]
        bad_proof[0] = (lvl, si, b"\x00" * 32)
    bad_ok = verify_leaf(levels, idx, leaves[idx], bad_proof)
    print("fault: one sibling replaced with zeros")
    print("  verifies: %s" % bad_ok)
    print("")

    # 5. Cost summary.
    print("cost summary (bytes, 32 per hash):")
    print("  parent (1 leaf):  %d" % proof_bytes(p))
    print("  child (subtree):  %d" % proof_bytes(cp))
    print("  range (%d leaves): %d dedup vs %d individual"
          % (len(indices), dedup_bytes, individual_bytes))
    print("")
    print("a Merkle proof shows membership against one root. sharing")
    print("siblings across a range lowers the byte cost. a proof does not")
    print("prove order beyond the tree shape.")
    return 0


def selftest():
    n = 8
    leaves = [leaf_hash(i) for i in range(n)]
    levels = build_tree(leaves)
    assert len(levels[-1]) == 1
    root = levels[-1][0]

    # Parent proof verifies for every leaf.
    for i in range(n):
        proof = leaf_proof(levels, i)
        assert verify_leaf(levels, i, leaves[i], proof)
        assert len(proof) == len(levels) - 1

    # Child proof verifies for an internal node.
    node_hash = levels[1][1]
    cp = internal_proof(levels, 1, 1)
    assert verify_internal(levels, 1, 1, node_hash, cp)

    # Range dedup saves bytes.
    indices = [2, 3, 4, 5]
    proofs = [leaf_proof(levels, i) for i in indices]
    individual = sum(proof_bytes(p) for p in proofs)
    dedup = dedup_proofs(proofs)
    dedup_b = proof_bytes(dedup)
    assert dedup_b < individual
    assert all(verify_leaf(levels, i, leaves[i],
                          leaf_proof(levels, i)) for i in indices)

    # Fault: a zeroed sibling fails.
    p0 = leaf_proof(levels, 3)
    bad = list(p0)
    lvl, si, _ = bad[0]
    bad[0] = (lvl, si, b"\x00" * 32)
    assert not verify_leaf(levels, 3, leaves[3], bad)

    # Cost is positive.
    assert proof_bytes(p0) > 0
    assert dedup_b > 0

    print("selftest PASS")
    print("  %d leaves, root %s" % (n, root.hex()[:16]))
    print("  every leaf proof verifies")
    print("  internal node proof verifies")
    print("  range dedup saves %d bytes" % (individual - dedup_b))
    print("  a zeroed sibling fails verification")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
