#!/usr/bin/env python3
"""Merkle prefix: a multi-proof for the outside datum's claims.

The assumed USRT-REAL-767 follows the outside datum (REAL-757) and the
Merkle path (REAL-761). The outside datum has 10 dependent claims. This
tool builds a Merkle tree over those claims and records a multi-proof for a
prefix of them, with shared siblings counted once, and measures the byte
cost.

  claims    the outside datum's dependent claims, one leaf per claim
  tree      binary Merkle tree over the claims; one root
  prefix    a contiguous range of claims (indices 0..k)
  proof     multi-proof: union of each leaf's path, siblings deduplicated
  cost      individual proof bytes vs deduplicated proof bytes
  verify    every claim in the prefix recomputes the root
  limit     a proof shows membership, not that each claim is true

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


def claim_leaf(i):
    return sha(("outside-claim-%d" % i).encode())


def build_tree(leaves):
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


def dedup_proofs(proofs):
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
    leaves = [claim_leaf(i) for i in range(n)]
    levels = build_tree(leaves)
    root = levels[-1][0]
    print("outside claims: %d leaves, %d levels, root %s"
          % (n, len(levels), root.hex()[:16]))
    print("")

    # 1. Prefix of 4 claims.
    start, end = 0, 3
    indices = list(range(start, end + 1))
    proofs = [leaf_proof(levels, i) for i in indices]
    individual_bytes = sum(proof_bytes(p) for p in proofs)
    dedup = dedup_proofs(proofs)
    dedup_bytes = proof_bytes(dedup)
    saved = individual_bytes - dedup_bytes
    all_ok = all(verify_leaf(levels, i, leaves[i],
                             leaf_proof(levels, i)) for i in indices)
    print("prefix: claims %d..%d (%d claims)" % (start, end, len(indices)))
    print("  individual proof bytes (sum): %d" % individual_bytes)
    print("  deduplicated sibling entries: %d" % len(dedup))
    print("  deduplicated bytes: %d" % dedup_bytes)
    print("  bytes saved by dedup: %d" % saved)
    print("  all claims verify: %s" % all_ok)
    print("")

    # 2. Larger prefix of 6 claims.
    start2, end2 = 0, 5
    indices2 = list(range(start2, end2 + 1))
    proofs2 = [leaf_proof(levels, i) for i in indices2]
    ind2 = sum(proof_bytes(p) for p in proofs2)
    dedup2 = dedup_proofs(proofs2)
    ded2 = proof_bytes(dedup2)
    print("prefix: claims %d..%d (%d claims)" % (start2, end2, len(indices2)))
    print("  individual: %d bytes   dedup: %d bytes   saved: %d"
          % (ind2, ded2, ind2 - ded2))
    print("")

    # 3. Single claim proof for comparison.
    p = leaf_proof(levels, 0)
    print("single claim (0): %d siblings, %d bytes, verifies %s"
          % (len(p), proof_bytes(p),
             verify_leaf(levels, 0, leaves[0], p)))
    print("")

    # 4. Fault: a zeroed sibling fails.
    bad = list(p)
    if bad:
        lvl, si, _ = bad[0]
        bad[0] = (lvl, si, b"\x00" * 32)
    bad_ok = verify_leaf(levels, 0, leaves[0], bad)
    print("fault: one sibling replaced with zeros")
    print("  verifies: %s" % bad_ok)
    print("")
    print("a Merkle prefix proof covers a range of outside claims against")
    print("one root. deduplication lowers the byte cost. it shows membership,")
    print("not that each claim is true.")
    return 0


def selftest():
    n = 8
    leaves = [claim_leaf(i) for i in range(n)]
    levels = build_tree(leaves)
    assert len(levels[-1]) == 1

    # Every single claim verifies.
    for i in range(n):
        proof = leaf_proof(levels, i)
        assert verify_leaf(levels, i, leaves[i], proof)
        assert len(proof) == len(levels) - 1

    # Prefix of 4 dedups and saves bytes.
    indices = [0, 1, 2, 3]
    proofs = [leaf_proof(levels, i) for i in indices]
    individual = sum(proof_bytes(p) for p in proofs)
    dedup = dedup_proofs(proofs)
    dedup_b = proof_bytes(dedup)
    assert dedup_b < individual
    assert all(verify_leaf(levels, i, leaves[i],
                          leaf_proof(levels, i)) for i in indices)

    # Prefix of 6 also dedups.
    indices2 = [0, 1, 2, 3, 4, 5]
    proofs2 = [leaf_proof(levels, i) for i in indices2]
    dedup2 = dedup_proofs(proofs2)
    assert proof_bytes(dedup2) < sum(proof_bytes(p) for p in proofs2)

    # Fault: a zeroed sibling fails.
    p0 = leaf_proof(levels, 0)
    bad = list(p0)
    lvl, si, _ = bad[0]
    bad[0] = (lvl, si, b"\x00" * 32)
    assert not verify_leaf(levels, 0, leaves[0], bad)

    # Cost positive.
    assert proof_bytes(p0) > 0
    assert dedup_b > 0

    print("selftest PASS")
    print("  %d claims, root %s" % (n, levels[-1][0].hex()[:16]))
    print("  every claim proof verifies")
    print("  prefix of 4 dedups, saves %d bytes" % (individual - dedup_b))
    print("  a zeroed sibling fails verification")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
