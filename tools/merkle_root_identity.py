#!/usr/bin/env python3
"""Merkle root: compute root from leaf hashes.

Builds a Merkle tree from a list of leaf hashes (hex strings) and returns
the root. Odd levels duplicate the last node.

  leaves     list of hex hash strings
  root       hex root hash (or None if empty)
  levels     number of tree levels

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import hashlib
import sys


def hash_pair(left, right):
    h = hashlib.sha256()
    h.update(bytes.fromhex(left))
    h.update(bytes.fromhex(right))
    return h.hexdigest()


def merkle_root(leaves):
    if not leaves:
        return None
    level = list(leaves)
    while len(level) > 1:
        if len(level) % 2 == 1:
            level.append(level[-1])
        nxt = []
        for i in range(0, len(level), 2):
            nxt.append(hash_pair(level[i], level[i + 1]))
        level = nxt
    return level[0]


def levels(leaves):
    if not leaves:
        return 0
    n = len(leaves)
    h = 0
    while n > 1:
        n = (n + 1) // 2
        h += 1
    return h + 1  # include leaf level? return levels count
    # simpler: count reductions
    return h


def tree_levels(leaves):
    if not leaves:
        return 0
    n = len(leaves)
    h = 1
    while n > 1:
        n = (n + 1) // 2
        h += 1
    return h


def run():
    leaves = [hashlib.sha256(b"%d" % i).hexdigest() for i in range(4)]
    root = merkle_root(leaves)
    print("leaves: %d" % len(leaves))
    print("root: %s" % root)
    print("levels: %d" % tree_levels(leaves))
    print("")
    # odd count
    leaves3 = leaves[:3]
    print("3 leaves root: %s" % merkle_root(leaves3))
    print("empty root: %s" % merkle_root([]))
    return 0


def selftest():
    def H(b):
        return hashlib.sha256(b).hexdigest()

    # single leaf is root
    single = [H(b"a")]
    assert merkle_root(single) == single[0]

    # two leaves
    la, lb = H(b"a"), H(b"b")
    expected2 = hash_pair(la, lb)
    assert merkle_root([la, lb]) == expected2

    # four leaves
    lc, ld = H(b"c"), H(b"d")
    n1 = hash_pair(la, lb)
    n2 = hash_pair(lc, ld)
    root4 = hash_pair(n1, n2)
    leaves4 = [la, lb, lc, ld]
    assert merkle_root(leaves4) == root4

    # three leaves (odd: duplicate last)
    leaves3 = [la, lb, lc]
    n1b = hash_pair(la, lb)
    n2b = hash_pair(lc, lc)
    root3 = hash_pair(n1b, n2b)
    assert merkle_root(leaves3) == root3

    # empty
    assert merkle_root([]) is None

    # levels
    assert tree_levels([]) == 0
    assert tree_levels([la]) == 1
    assert tree_levels([la, lb]) == 2
    assert tree_levels(leaves4) == 3

    # deterministic
    assert merkle_root(leaves4) == merkle_root(list(leaves4))

    print("selftest PASS")
    print("  single, two, four leaves")
    print("  odd count, empty")
    print("  levels, deterministic")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/merkle_root_identity.py selftest && python3 - <<'PY'
p="tools/merkle_root_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/merkle_root_identity.py selftest && echo OK