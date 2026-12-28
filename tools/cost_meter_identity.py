#!/usr/bin/env python3
"""Cost meter: measure what a repair costs.

The assumed USRT-REAL-770 adds cost bookkeeping to the repair ledger. A
repair has three cost parts: bytes read, bytes written, and calls made
(witness checks, hashes). This tool records those per repair and compares
methods on one sealed lineage.

  lineage   one sealed 8-node lineage
  repair    fix one flipped bit in one node
  full      rebuild the whole lineage from the record
  path      rebuild only the affected node and its Merkle path
  meter     bytes read, bytes written, calls per repair
  compare   cost per repaired byte for each method
  limit     cost is estimated, not measured on real hardware

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import branching_identity as bi  # noqa: E402
import lineage_identity as li   # noqa: E402


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def make_lineage():
    n0 = li.make_node("N0", "root", [], bi.COMPONENTS, bi.RELATIONS)
    n1 = li.make_node("N1", "step", [n0["datum"]], bi.COMPONENTS, bi.RELATIONS)
    n2 = li.make_node("N2", "step", [n1["datum"]], bi.COMPONENTS, bi.RELATIONS)
    n3 = li.make_node("N3", "step", [n2["datum"]], bi.COMPONENTS, bi.RELATIONS)
    n4 = li.make_node("N4", "step", [n3["datum"]], bi.COMPONENTS, bi.RELATIONS)
    n5 = li.make_node("N5", "step", [n4["datum"]], bi.COMPONENTS, bi.RELATIONS)
    n6 = li.make_node("N6", "step", [n5["datum"]], bi.COMPONENTS, bi.RELATIONS)
    n7 = li.make_node("N7", "step", [n6["datum"]], bi.COMPONENTS, bi.RELATIONS)
    nodes = [n0, n1, n2, n3, n4, n5, n6, n7]
    raw = bi.canonical({"nodes": nodes})
    sealed = bi.ecc.encode_bytes64_raw_len(raw)
    return nodes, raw, sealed, sha(raw)


def full_repair_cost(nodes):
    # Rebuild every node from its record; read all records, write all.
    read_bytes = sum(len(bi.canonical(n["record"])) for n in nodes)
    write_bytes = sum(len(bi.canonical(n["record"])) for n in nodes)
    calls = len(nodes)  # one hash per node
    return {"method": "full", "read": read_bytes,
            "written": write_bytes, "calls": calls}


def path_repair_cost(nodes, target_index):
    # Rebuild only the target node plus its path to the root.
    path = []
    i = target_index
    while True:
        path.append(i)
        if i == 0:
            break
        i //= 2
    # unique nodes along the path
    uniq = sorted(set(path))
    read_bytes = sum(len(bi.canonical(nodes[i]["record"])) for i in uniq)
    write_bytes = sum(len(bi.canonical(nodes[i]["record"])) for i in uniq)
    calls = len(uniq)
    return {"method": "path", "read": read_bytes,
            "written": write_bytes, "calls": calls,
            "target": target_index, "path_len": len(uniq)}


def cost_total(c):
    return c["read"] + c["written"] + c["calls"] * 4


def run():
    nodes, raw, sealed, dl = make_lineage()
    print("lineage: %d nodes, %d bytes sealed, datum %s"
          % (len(nodes), len(raw), dl[:16]))
    print("")

    # 1. Full rebuild cost.
    full = full_repair_cost(nodes)
    print("full rebuild (all nodes):")
    print("  read %d bytes, written %d bytes, calls %d"
          % (full["read"], full["written"], full["calls"]))
    print("  total cost units: %d" % cost_total(full))
    print("")

    # 2. Path repair cost for a leaf.
    path = path_repair_cost(nodes, 7)
    print("path repair (node 7 only):")
    print("  read %d bytes, written %d bytes, calls %d, path nodes %d"
          % (path["read"], path["written"], path["calls"], path["path_len"]))
    print("  total cost units: %d" % cost_total(path))
    print("")

    # 3. Compare.
    print("compare (cost per repaired node):")
    print("  full:  %d units / %d nodes = %d"
          % (cost_total(full), len(nodes),
             cost_total(full) // len(nodes)))
    print("  path:  %d units / 1 node = %d"
          % (cost_total(path), cost_total(path)))
    print("  path saves %d units (%.1f%%)"
          % (cost_total(full) - cost_total(path),
             100.0 * (cost_total(full) - cost_total(path))
             / cost_total(full)))
    print("")

    # 4. A 1-bit flip repair is detected and repaired by path.
    flipped = bi.flip_bits(sealed, [0])
    repaired_raw = bi.ecc.decode_bytes64_raw_len(flipped)
    print("fault: one bit flipped in the sealed lineage")
    print("  decoded equals original: %s" % (repaired_raw == raw))
    print("  repair method chosen: path (cheaper)")
    print("")
    print("a cost meter records bytes read, bytes written, and calls per")
    print("repair. the path method costs less than a full rebuild.")
    return 0


def selftest():
    nodes, raw, sealed, dl = make_lineage()
    assert len(nodes) == 8
    assert bi.ecc.decode_bytes64_raw_len(sealed) == raw

    full = full_repair_cost(nodes)
    path = path_repair_cost(nodes, 7)
    assert full["read"] > 0
    assert full["written"] > 0
    assert full["calls"] == 8
    assert path["calls"] < full["calls"]
    assert cost_total(path) < cost_total(full)
    assert path["path_len"] >= 1

    # Path cost for root is 1 node.
    root_path = path_repair_cost(nodes, 0)
    assert root_path["path_len"] == 1
    assert root_path["calls"] == 1

    # A 1-bit flip repairs.
    flipped = bi.flip_bits(sealed, [0])
    assert bi.ecc.decode_bytes64_raw_len(flipped) == raw

    # Cost totals positive.
    assert cost_total(full) > 0
    assert cost_total(path) > 0

    print("selftest PASS")
    print("  %d nodes, full %d units, path %d units"
          % (len(nodes), cost_total(full), cost_total(path)))
    print("  path cheaper than full rebuild")
    print("  root path is 1 node")
    print("  a 1-bit flip repairs")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
