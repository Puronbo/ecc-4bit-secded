#!/usr/bin/env python3
"""Merkle snapshot: root and inclusion proof.

A Merkle tree commits a set of leaves to one root. This tool builds the
tree, computes the root and produces an inclusion proof for one leaf.

  leaf       sha256 of a data string
  root       top of the tree
  proof      list of (sibling_hash, side)
  verify     recompute root from leaf + proof

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import hashlib
import sys


def leaf_hash(data):
    return hashlib.sha256(data.encode("ascii")).hexdigest()


def hash_pair(a, b):
    return hashlib.sha256((a + b).encode("ascii")).hexdigest()


def build_tree(leaves):
    level = [leaf_hash(d) for d in leaves]
    if not level:
        return [[]]
    tree = [level]
    while len(level) > 1:
        nxt = []
        i = 0
        while i < len(level):
            left = level[i]
            right = level[i + 1] if i + 1 < len(level) else level[i]
            nxt.append(hash_pair(left, right))
            i += 2
        tree.append(nxt)
        level = nxt
    return tree


def root(tree):
    if not tree or not tree[-1]:
        return None
    return tree[-1][0]


def proof(tree, index):
    # returns list of (sibling_hash, side) where side is 'left'/'right'
    result = []
    idx = index
    for level in tree[:-1]:
        if idx % 2 == 0:
            sib_idx = idx + 1
            side = "right"
        else:
            sib_idx = idx - 1
            side = "left"
        if sib_idx < len(level):
            result.append((level[sib_idx], side))
        else:
            result.append((level[idx], side))  # duplicate
        idx //= 2
    return result


def verify(leaf, proof_list, expected_root):
    cur = leaf_hash(leaf) if not (len(leaf) == 64 and all(
        c in "0123456789abcdef" for c in leaf)) else leaf
    # treat leaf as data string unless it looks like a hash
    for sib, side in proof_list:
        if side == "left":
            cur = hash_pair(sib, cur)
        else:
            cur = hash_pair(cur, sib)
    return cur == expected_root


def run():
    leaves = ["a", "b", "c", "d"]
    tree = build_tree(leaves)
    r = root(tree)
    print("leaves: %d, root: %s" % (len(leaves), r[:16] + "..."))
    p = proof(tree, 1)
    print("proof for leaf 1: %d siblings" % len(p))
    # verify
    ok = verify(leaves[1], p, r)
    print("verify leaf 1: %s" % ok)
    print("")
    print("a Merkle root commits all leaves; a proof verifies one.")
    return 0


def selftest():
    leaves = ["a", "b", "c", "d"]
    tree = build_tree(leaves)
    r = root(tree)
    assert r is not None
    assert len(r) == 64

    for i, leaf in enumerate(leaves):
        p = proof(tree, i)
        assert verify(leaf, p, r), "verify failed for leaf %d" % i

    # tampered leaf fails
    p0 = proof(tree, 0)
    assert not verify("X", p0, r)

    # single leaf
    t1 = build_tree(["only"])
    r1 = root(t1)
    assert r1 == leaf_hash("only")
    p_single = proof(t1, 0)
    assert verify("only", p_single, r1)

    # empty
    te = build_tree([])
    assert root(te) is None

    # odd number of leaves
    t3 = build_tree(["a", "b", "c"])
    r3 = root(t3)
    for i in range(3):
        assert verify(["a", "b", "c"][i], proof(t3, i), r3)

    print("selftest PASS")
    print("  root and proof")
    print("  verify all leaves")
    print("  tampered fails")
    print("  single and odd counts")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/merkle_snapshot_identity.py selftest && python3 - <<'PY'
p="tools/merkle_snapshot_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/merkle_snapshot_identity.py selftest && echo OK