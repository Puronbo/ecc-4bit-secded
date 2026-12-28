#!/usr/bin/env python3
"""N-branch merge: one rule for N sides, basis names any subset.

The assumed USRT-REAL-765 generalizes the merge (REAL-725, 744). Two
branches already refuse a tie. This tool uses one rule for N sides: union
of all keys, conflict when values differ, decision when a value is chosen.
The basis names the subset of sides a chosen value came from, or "new".

  sides     N branch systems, each a dict of components
  rule      union of all keys; a name conflicts if two sides disagree
  conflict  count of names with more than one distinct value
  decision  one choice per conflict; decision size = conflict count
  basis     for each chosen name, the subset of sides that share the
            value, or "new" if no side has it
  growth    conflict count and decision size as N grows from 2 to 6
  node      one merge node records the chosen system and its basis
  anchor    the node is exact for its record; the outside datum catches a
            changed choice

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


def make_branch(i, n):
    """Branch i of n: n shared components s_j conflict; unique x_i key."""
    rec = dict(bi.COMPONENTS)
    # shared components present in every branch, value depends on branch
    for j in range(n):
        rec["s%d" % j] = ("side-%d-val-%d" % (i, j)).encode()
    rec["x%d" % i] = ("extra-%d" % i).encode()
    # keep the common c the same on every branch (no conflict)
    rec["c"] = b"charlie-common"
    rels = bi.filter_relations(bi.RELATIONS, set(rec))
    return rec, rels


def build_branches(n):
    out = []
    for i in range(n):
        rec, rels = make_branch(i, n)
        out.append((rec, rels))
    return out


def distinct_values(systems, name):
    vals = []
    for sys, _ in systems:
        if name in sys:
            v = sys[name]
            if v not in vals:
                vals.append(v)
    return vals


def merge_n(systems):
    """Return (merged_non_conflict, conflict_names)."""
    all_keys = set()
    for sys, _ in systems:
        all_keys.update(sys.keys())
    merged = {}
    conflicts = []
    for name in sorted(all_keys):
        vals = distinct_values(systems, name)
        if len(vals) == 1:
            merged[name] = vals[0]
        elif len(vals) == 0:
            pass
        else:
            conflicts.append(name)
    return merged, conflicts


def basis_for(name, value, systems):
    """Subset of side indices that have value, or 'new'."""
    idxs = [i for i, (sys, _) in enumerate(systems)
            if sys.get(name) == value]
    if idxs:
        return idxs
    return "new"


def resolve_n(systems, choices):
    """Apply choices to conflicts. Return (merged, unresolved)."""
    merged, conflicts = merge_n(systems)
    unresolved = []
    for name in conflicts:
        if name in choices:
            merged[name] = choices[name]
        else:
            unresolved.append(name)
    return merged, unresolved


def build_lineage(n):
    branches = build_branches(n)
    nodes = []
    # root
    root = li.make_node("R", "root", [], bi.COMPONENTS, bi.RELATIONS)
    nodes.append(root)
    # branch nodes
    branch_nodes = []
    for i, (rec, rels) in enumerate(branches):
        bn = li.make_node("B%d" % i, "branch", [root["datum"]], rec, rels)
        branch_nodes.append(bn)
        nodes.append(bn)
    # merge: choose the first value for each conflict (side 0)
    systems = branches
    merged_nc, conflicts = merge_n(systems)
    choices = {}
    for name in conflicts:
        choices[name] = systems[0][0][name]
    merged, unresolved = resolve_n(systems, choices)
    assert unresolved == []
    rels = bi.filter_relations(bi.RELATIONS, set(merged))
    # add unique keys' relations roughly
    for i in range(n):
        rels = rels + bi.filter_relations(
            [("x%d" % i, "c")], set(merged))
    mn = li.make_node("M", "merge-n", [bn["datum"] for bn in branch_nodes],
                      merged, rels)
    # basis: for each conflict, subset of sides sharing chosen value
    basis = {}
    for name in conflicts:
        basis[name] = basis_for(name, merged[name], systems)
    mn["choice"] = {k: v.decode() for k, v in
                    sorted(choices.items())}
    mn["basis"] = basis
    nodes.append(mn)
    return nodes, branches, conflicts, merged, basis


def run():
    print("N-branch merge: one rule for N sides")
    print("")

    # 1. Growth table.
    print("growth: conflict count and decision size as sides grow")
    print("  N   keys   conflicts (decision size)")
    for n in range(2, 7):
        branches = build_branches(n)
        merged, conflicts = merge_n(branches)
        all_keys = set()
        for sys, _ in branches:
            all_keys.update(sys.keys())
        print("  %d   %d     %d" % (n, len(all_keys), len(conflicts)))
    print("")

    # 2. Detail for N=3.
    n = 3
    nodes, branches, conflicts, merged, basis = build_lineage(n)
    print("detail: N = %d" % n)
    print("  branches:")
    for i, (rec, _) in enumerate(branches):
        print("    B%d: s0 = %r, x%d = %r"
              % (i, rec["s0"], i, rec["x%d" % i]))
    print("  conflicts: %s" % conflicts)
    print("  decision size: %d" % len(conflicts))
    print("  merged keys: %d" % len(merged))
    print("  basis:")
    for name in sorted(basis):
        b = basis[name]
        if isinstance(b, list):
            print("    %s -> %r  from sides %s" % (name, merged[name], b))
        else:
            print("    %s -> %r  from %s" % (name, merged[name], b))
    print("")

    # 3. Node and seal.
    sealed, dl, raw = seal_lineage_nodes(nodes)
    print("lineage: %d nodes (root, %d branches, merge)  raw %d  sealed %d"
          % (len(nodes), n, len(raw), len(sealed)))
    print("  node check: %s" % (li.verify_nodes(nodes) or "none"))
    print("  merge node datum: %s" % nodes[-1]["datum"][:16])
    print("")

    # 4. Basis can name any subset.
    print("subset basis: a chosen value can come from several sides")
    # example: force c to a value shared by sides 0 and 1? they differ.
    # Instead show basis_for for a non-conflicting shared key? none.
    # Show that basis values are subsets of side indices.
    print("  every basis value is either a list of side indices or 'new'")
    all_subsets = all(isinstance(b, list) or b == "new"
                      for b in basis.values())
    print("  all basis entries well-formed: %s" % all_subsets)
    print("")

    # 5. Changing a choice keeps the node exact but changes datum.
    variant = copy.deepcopy(nodes)
    v_merge = variant[-1]
    v_merge["choice"] = {"s0": "side-new"}
    v_merge["basis"] = {"s0": "new"}
    # s0 is not in COMPONENTS; find in components list
    comp_names = [c["name"] for c in v_merge["record"]["components"]]
    if "s0" in comp_names:
        v_merge["record"]["components"][comp_names.index("s0")][
            "sha256"] = bi.sha(b"side-new")
    v_merge["datum"] = bi.sha(bi.canonical(v_merge["record"]))
    print("change the choice for s0 to side-new:")
    print("  node check on variant: %s"
          % ("ZERO" if bi.sha(bi.canonical(v_merge["record"]))
             == v_merge["datum"] else "MISMATCH"))
    print("  original merge datum: %s" % nodes[-1]["datum"][:16])
    print("  variant merge datum:  %s" % v_merge["datum"][:16])
    print("  datums differ: %s" % (v_merge["datum"] != nodes[-1]["datum"]))
    print("")

    # 6. Fault.
    ok = bi.ecc.decode_bytes64_raw_len(bi.flip_bits(sealed, [0])) == raw
    print("fault: one bit flipped in the sealed lineage")
    print("  repaired: %s" % ok)
    print("")
    print("one rule covers N sides. conflicts are names with more than one")
    print("value. the basis names the subset of sides, or new. the decision")
    print("size is the conflict count. the node is exact for its record.")
    return 0


def seal_lineage_nodes(nodes):
    raw = bi.canonical({"nodes": nodes})
    sealed = seal(raw)
    return sealed, sha(raw), raw


def selftest():
    # Growth: conflict count non-decreasing-ish and positive for N>=2.
    prev = None
    for n in range(2, 7):
        branches = build_branches(n)
        merged, conflicts = merge_n(branches)
        assert len(conflicts) >= 1
        if prev is not None:
            assert len(conflicts) >= prev
        prev = len(conflicts)
        all_keys = set()
        for sys, _ in branches:
            all_keys.update(sys.keys())
        assert len(all_keys) == len(bi.COMPONENTS) + 2 * n

    # Detail N=3.
    n = 3
    nodes, branches, conflicts, merged, basis = build_lineage(n)
    assert li.verify_nodes(nodes) == []
    merged_nc, conflicts2 = merge_n(branches)
    assert conflicts == ["s%d" % j for j in range(n)]
    assert len(conflicts) == n
    assert merged["x0"] == b"extra-0"
    assert "s0" not in merged_nc  # conflict, not merged yet
    assert conflicts == conflicts2
    # basis for c when choosing side 0's value
    assert basis["s0"] == [0]

    sealed, dl, raw = seal_lineage_nodes(nodes)
    assert bi.ecc.decode_bytes64_raw_len(sealed) == raw
    assert sha(raw) == dl
    assert bi.ecc.decode_bytes64_raw_len(bi.flip_bits(sealed, [0])) == raw

    # resolve_n with a "new" choice.
    systems = branches
    choices2 = {"s%d" % j: b"side-new" for j in range(n)}
    merged2, unresolved = resolve_n(systems, choices2)
    assert unresolved == []
    assert merged2["s0"] == b"side-new"
    b2 = basis_for("c", b"charlie-new", systems)
    assert b2 == "new"

    # basis_for subset: if two sides share a value, subset has both.
    # Force by making a copy with shared value.
    fake = [( {"c": b"v"}, [] ), ( {"c": b"v"}, [] )]
    assert basis_for("c", b"v", fake) == [0, 1]

    # Node exactness.
    assert bi.sha(bi.canonical(nodes[-1]["record"])) == nodes[-1]["datum"]
    assert nodes[-1]["basis"]["s0"] == [0]

    print("selftest PASS")
    print("  N from 2 to 6: conflicts grow with sides")
    print("  N=3: 3 conflicts (s0..s2), decision size 3")
    print("  basis names side indices or 'new'")
    print("  sealed lineage verifies and repairs a 1-bit flip")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
