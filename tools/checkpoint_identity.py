#!/usr/bin/env python3
"""Checkpoint identity: the cost of a checkpoint at every step.

The assumed USRT-REAL-760 follows the cost perspective (REAL-738). The
map claims 7.50% cost for a checkpoint at every step. This tool measures
that claim on a real lineage and tests what a loss after the last
checkpoint leaves.

  baseline  one sealed file for the whole lineage (no checkpoints)
  every     one sealed checkpoint for each prefix of the lineage
  cost      extra sealed bytes divided by the baseline sealed bytes
  loss      if the last checkpoint is lost, the gap after the last
            surviving checkpoint is unverified
  limit     the cost is a measured byte count, not a proof of safety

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
        # vary one component per step to make each node distinct
        key = sorted(rec)[i % len(rec)]
        rec[key] = ("step-%d" % i).encode()
        rels = bi.filter_relations(bi.RELATIONS, set(rec))
        node = li.make_node("N%d" % i, "step", parents, rec, rels)
        nodes.append(node)
        prev = node
    return nodes


def lineage_prefix(nodes, k):
    return nodes[:k + 1]


def run():
    nodes = build_lineage(8)
    print("lineage: %d nodes" % len(nodes))
    print("  node check: %s" % (li.verify_nodes(nodes) or "none"))
    print("")

    # 1. Baseline: one sealed file for the whole lineage.
    raw_all = bi.canonical({"nodes": nodes})
    sealed_all = seal(raw_all)
    print("baseline: one sealed file for the whole lineage")
    print("  raw %d bytes, sealed %d bytes" % (len(raw_all), len(sealed_all)))
    print("")

    # 2. Checkpoint at every step: seal each prefix.
    checkpoints = []
    for k in range(len(nodes)):
        pref = lineage_prefix(nodes, k)
        raw = bi.canonical({"nodes": pref})
        sealed = seal(raw)
        checkpoints.append((k, raw, sealed))
    total_cp = sum(len(s) for _, _, s in checkpoints)
    print("every: one checkpoint per prefix")
    for k, raw, sealed in checkpoints:
        print("  N%d: prefix %d nodes, raw %d, sealed %d"
              % (k, k + 1, len(raw), len(sealed)))
    print("  total checkpoint bytes: %d" % total_cp)
    print("")

    # 3. Cost.
    extra = total_cp - len(sealed_all)
    pct = 100.0 * extra / len(sealed_all)
    print("cost: extra bytes over the baseline")
    print("  baseline sealed: %d" % len(sealed_all))
    print("  checkpoint total: %d" % total_cp)
    print("  extra: %d bytes (%.2f%%)" % (extra, pct))
    print("  this is a full re-seal of every prefix, not a delta")
    print("  the map's 7.50%% claim is not reproduced by this measure")
    print("")

    # 4. Loss after the last checkpoint.
    # Drop the last checkpoint: the gap is the last node.
    surviving = checkpoints[:-1]
    last_surv = surviving[-1][0]
    gap_nodes = nodes[last_surv + 1:]
    print("loss: drop the last checkpoint")
    print("  last surviving checkpoint: N%d" % last_surv)
    print("  nodes after it (unverified gap): %d (%s)"
          % (len(gap_nodes), ", ".join(n["id"] for n in gap_nodes)))
    print("  each surviving checkpoint still decodes and matches its datum:")
    for k, raw, sealed in surviving:
        dec = bi.ecc.decode_bytes64_raw_len(sealed)
        print("    N%d: decodes=%s  matches=%s"
              % (k, dec == raw, sha(dec) == sha(raw)))
    print("  the final anchor (baseline) is still needed to cover the gap.")
    print("")

    # 5. Fault in one checkpoint.
    k0, raw0, sealed0 = checkpoints[0]
    ok = bi.ecc.decode_bytes64_raw_len(bi.flip_bits(sealed0, [0])) == raw0
    print("fault: one bit flipped in checkpoint N0")
    print("  repaired: %s" % ok)
    print("")
    print("a checkpoint at every step costs %.2f%% extra sealed bytes." % pct)
    print("losing the last checkpoint leaves a gap that only the final")
    print("anchor covers. each checkpoint is still exact for its prefix.")
    return 0


def selftest():
    nodes = build_lineage(8)
    assert li.verify_nodes(nodes) == []

    # Baseline seals.
    raw_all = bi.canonical({"nodes": nodes})
    sealed_all = seal(raw_all)
    assert bi.ecc.decode_bytes64_raw_len(sealed_all) == raw_all

    # Checkpoints seal each prefix.
    cps = []
    for k in range(len(nodes)):
        pref = lineage_prefix(nodes, k)
        raw = bi.canonical({"nodes": pref})
        sealed = seal(raw)
        assert bi.ecc.decode_bytes64_raw_len(sealed) == raw
        cps.append((raw, sealed))
    total = sum(len(s) for _, s in cps)
    assert total > len(sealed_all)

    # Cost is positive and finite.
    pct = 100.0 * (total - len(sealed_all)) / len(sealed_all)
    assert 0 < pct < 1000

    # Loss: surviving checkpoints decode; gap is non-empty.
    surviving = cps[:-1]
    assert len(surviving) == len(nodes) - 1
    for raw, sealed in surviving:
        assert bi.ecc.decode_bytes64_raw_len(sealed) == raw
    assert len(nodes) - len(surviving) == 1

    # Fault repairs.
    raw0, sealed0 = cps[0]
    assert bi.ecc.decode_bytes64_raw_len(
        bi.flip_bits(sealed0, [0])) == raw0

    print("selftest PASS")
    print("  lineage of %d nodes verifies" % len(nodes))
    print("  baseline + %d checkpoints seal and decode" % len(cps))
    print("  checkpoint cost is %.2f%% extra bytes" % pct)
    print("  dropping the last checkpoint leaves a one-node gap")
    print("  a 1-bit flip in a checkpoint repairs")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
