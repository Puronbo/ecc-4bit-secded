#!/usr/bin/env python3
"""Archive prefix: the pruned part of a line kept under its own anchor.

The assumed USRT-REAL-762 follows the pruning work. Pruning keeps 27% of a
line and discards the rest. This tool archives the pruned prefix under its
own sealed file and anchor, so the removed part stays checkable instead of
becoming a rhyme.

  full      one sealed file for the whole lineage (reference)
  prune     drop the first K nodes from the active line
  archive   the pruned prefix sealed on its own, with its own datum
  active    the remaining nodes sealed on their own, with its own datum
  verify    the prefix verifies alone; the active line has one dangling parent
  rebuild   prefix + active reconstruct the full lineage and its datum
  loss      if the archive is lost, the prefix is unverified
  cost      archive bytes + active bytes vs full bytes

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import copy
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import branching_identity as bi  # noqa: E402
import lineage_identity as li  # noqa: E402


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def seal(raw):
    return bi.ecc.encode_bytes64_raw_len(raw)


def build_lineage(n=8):
    nodes = []
    prev = None
    for i in range(n):
        parents = [prev["datum"]] if prev else []
        rec = dict(bi.COMPONENTS)
        key = sorted(rec)[i % len(rec)]
        rec[key] = ("step-%d" % i).encode()
        rels = bi.filter_relations(bi.RELATIONS, set(rec))
        node = li.make_node("N%d" % i, "step", parents, rec, rels)
        nodes.append(node)
        prev = node
    return nodes


def run():
    nodes = build_lineage(8)
    k = 3
    prefix = nodes[:k]
    active = nodes[k:]
    print("lineage: %d nodes, prune first %d" % (len(nodes), k))
    print("  node check (full): %s" % (li.verify_nodes(nodes) or "none"))
    print("")

    # 1. Full reference.
    raw_full = bi.canonical({"nodes": nodes})
    sealed_full = seal(raw_full)
    dl_full = sha(raw_full)
    print("full: one sealed file for the whole lineage")
    print("  raw %d, sealed %d, datum %s"
          % (len(raw_full), len(sealed_full), dl_full[:16]))
    print("")

    # 2. Archive the pruned prefix on its own.
    raw_p = bi.canonical({"nodes": prefix})
    sealed_p = seal(raw_p)
    dl_p = sha(raw_p)
    print("archive: the pruned prefix sealed on its own")
    print("  nodes %d, raw %d, sealed %d, datum %s"
          % (len(prefix), len(raw_p), len(sealed_p), dl_p[:16]))
    print("  prefix verifies alone: %s"
          % (li.verify_nodes(prefix) or "none"))
    print("")

    # 3. Active line on its own.
    raw_a = bi.canonical({"nodes": active})
    sealed_a = seal(raw_a)
    dl_a = sha(raw_a)
    print("active: the remaining nodes sealed on their own")
    print("  nodes %d, raw %d, sealed %d, datum %s"
          % (len(active), len(raw_a), len(sealed_a), dl_a[:16]))
    print("  active alone: problems %s (the first active node's parent is"
          " in the archive)" % li.verify_nodes(active))
    print("")

    # 4. Rebuild: prefix + active reconstruct the full lineage and datum.
    rebuilt = prefix + active
    raw_r = bi.canonical({"nodes": rebuilt})
    print("rebuild: prefix + active")
    print("  node count matches full: %s" % (len(rebuilt) == len(nodes)))
    print("  rebuilt datum equals full datum: %s" % (sha(raw_r) == dl_full))
    print("  rebuilt raw equals full raw: %s" % (raw_r == raw_full))
    print("")

    # 5. Loss: archive gone -> prefix unverified.
    print("loss: archive lost")
    print("  active line keeps its dangling parent problem: %s"
          % li.verify_nodes(active))
    print("  prefix nodes present: 0 (unverified)")
    print("  full datum still needed to name the prefix")
    print("")

    # 6. Cost.
    total = len(sealed_p) + len(sealed_a)
    extra = total - len(sealed_full)
    pct = 100.0 * extra / len(sealed_full)
    print("cost: archive + active vs full")
    print("  full sealed: %d" % len(sealed_full))
    print("  archive + active: %d" % total)
    print("  extra: %d bytes (%.2f%%)" % (extra, pct))
    print("")

    # 7. Fault in archive.
    ok = bi.ecc.decode_bytes64_raw_len(
        bi.flip_bits(sealed_p, [0])) == raw_p
    print("fault: one bit flipped in the archived prefix")
    print("  repaired: %s" % ok)
    print("")
    print("the pruned prefix is archived under its own anchor. it verifies")
    print("alone, and prefix + active rebuild the full lineage and datum.")
    print("losing the archive loses the prefix check.")
    return 0


def selftest():
    nodes = build_lineage(8)
    k = 3
    prefix = nodes[:k]
    active = nodes[k:]

    assert li.verify_nodes(nodes) == []
    assert li.verify_nodes(prefix) == []
    assert len(li.verify_nodes(active)) == 1

    raw_full = bi.canonical({"nodes": nodes})
    sealed_full = seal(raw_full)
    assert bi.ecc.decode_bytes64_raw_len(sealed_full) == raw_full

    raw_p = bi.canonical({"nodes": prefix})
    sealed_p = seal(raw_p)
    assert bi.ecc.decode_bytes64_raw_len(sealed_p) == raw_p

    raw_a = bi.canonical({"nodes": active})
    sealed_a = seal(raw_a)
    assert bi.ecc.decode_bytes64_raw_len(sealed_a) == raw_a

    rebuilt = prefix + active
    raw_r = bi.canonical({"nodes": rebuilt})
    assert raw_r == raw_full
    assert sha(raw_r) == sha(raw_full)

    # Fault repairs.
    assert bi.ecc.decode_bytes64_raw_len(
        bi.flip_bits(sealed_p, [0])) == raw_p

    # Cost positive.
    total = len(sealed_p) + len(sealed_a)
    assert total > len(sealed_full)

    print("selftest PASS")
    print("  prefix verifies alone; active has one dangling parent")
    print("  prefix + active rebuild the full lineage and datum")
    print("  archived prefix repairs a 1-bit flip")
    print("  archive + active costs more than full (%d vs %d bytes)"
          % (total, len(sealed_full)))
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
