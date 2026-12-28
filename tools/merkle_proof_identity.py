#!/usr/bin/env python3
"""Merkle proof: verify an inclusion proof.

Given a leaf hash, a proof path of sibling hashes and directions, compute
the root and compare it to the expected root.

  leaf       hash of the leaf
  path       list of (sibling_hash, side) where side is 'left' or 'right'
  root       computed root hash
  verify     True if computed root == expected root

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import hashlib
import sys


def hash_pair(left, right):
    h = hashlib.sha256()
    h.update(left.encode("ascii") if isinstance(left, str) else left)
    h.update(right.encode("ascii") if isinstance(right, str) else right)
    return h.hexdigest()


def compute_root(leaf, path):
    cur = leaf
    for sibling, side in path:
        if side == "left":
            cur = hash_pair(sibling, cur)
        else:
            cur = hash_pair(cur, sibling)
    return cur


def verify(leaf, path, expected_root):
    return compute_root(leaf, path) == expected_root


def run():
    # build a small tree: leaves a,b,c,d
    la = hashlib.sha256(b"a").hexdigest()
    lb = hashlib.sha256(b"b").hexdigest()
    lc = hashlib.sha256(b"c").hexdigest()
    ld = hashlib.sha256(b"d").hexdigest()
    n1 = hash_pair(la, lb)
    n2 = hash_pair(lc, ld)
    root = hash_pair(n1, n2)
    # proof for leaf c: sibling d (right), then n1 (left)
    path = [(ld, "right"), (n1, "left")]
    print("computed root: %s" % compute_root(lc, path))
    print("expected root: %s" % root)
    print("verify: %s" % verify(lc, path, root))
    print("")
    print("a proof must reproduce the root.")
    return 0


def selftest():
    def H(b):
        return hashlib.sha256(b).hexdigest()

    la, lb, lc, ld = H(b"a"), H(b"b"), H(b"c"), H(b"d")
    n1 = hash_pair(la, lb)
    n2 = hash_pair(lc, ld)
    root = hash_pair(n1, n2)

    # proof for a: sibling b (right), then n2 (right)
    path_a = [(lb, "right"), (n2, "right")]
    assert compute_root(la, path_a) == root
    assert verify(la, path_a, root)

    # proof for d: sibling c (left), then n1 (left)
    path_d = [(lc, "left"), (n1, "left")]
    assert compute_root(ld, path_d) == root
    assert verify(ld, path_d, root)

    # wrong expected root fails
    assert not verify(la, path_a, "0" * 64)

    # tampered leaf fails
    assert not verify(H(b"X"), path_a, root)

    # tampered sibling fails
    bad_path = [(lb, "right"), ("0" * 64, "right")]
    assert not verify(la, bad_path, root)

    # empty path (single leaf is root)
    single = H(b"only")
    assert compute_root(single, []) == single
    assert verify(single, [], single)

    # wrong side
    wrong_side = [(lb, "left"), (n2, "right")]
    assert compute_root(la, wrong_side) != root

    print("selftest PASS")
    print("  inclusion proofs")
    print("  wrong root/leaf/sibling")
    print("  empty path, wrong side")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/merkle_proof_identity.py selftest && python3 - <<'PY'
p="tools/merkle_proof_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/merkle_proof_identity.py selftest && echo OK