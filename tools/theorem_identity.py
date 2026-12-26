#!/usr/bin/env python3
"""Theorem identity: the general claims of the tools, checked by exhaustion.

The assumed USRT-REAL-745 collects the claims that the earlier identity
tools (REAL-724 to REAL-744) made from single cases. Each claim is stated as
a theorem over a small finite domain and checked over every case in it.

  T1 two sides    a name with two branch values and an ancestor value in a
                  three-value alphabet conflicts exactly when the three
                  values are all different. Otherwise the merge takes the
                  value that differs from the ancestor (or the ancestor when
                  both agree). 27 cases.
  T2 three sides  with three branch values, a conflict holds exactly when
                  two or more distinct values differ from the ancestor. A
                  majority is only one of these cases. 81 cases.
  T3 width        the node check cannot see the width: the merge record
                  datum is the same for all 8 parent subsets, and the node
                  check reports no problem. The sealed lineage datum is
                  different for all 8. 8 cases.
  T4 leaf edit    an edited leaf with a matching datum passes the node
                  check for all 14 edits (7 parts, 2 values); every sealed
                  lineage datum differs from the stored one. 14 cases.
  T5 drop         5 nodes in the triple lineage, one dropped at a time: the
                  problem list is exactly one missing-parent problem for
                  each remaining node that names the dropped datum. 5 cases.
  T6 repair       a 3-block sealed message (27 bytes): all 216 single-bit
                  flips repair; all 7668 same-block pairs are refused; all
                  15552 pairs in two different blocks repair. 3 cases over
                  23436 inputs.
  T7 tail         a 7-node anchored line: for all 6 suffixes and all 21
                  remaining nodes, the proof gives a count mismatch and a
                  root mismatch. A mid cut passes its own rebuilt anchor;
                  only the stored anchor datum catches it. 21 cases.

The checks are exact for the finite domains above. They are not a proof for
all sizes. The repair rule per block and the collision resistance of
SHA-256 are assumptions of the design, not theorems proved here.

Commands:
  run       print every theorem and its case count
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import copy
import itertools
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import branching_identity as bi  # noqa: E402
import depth_identity as di  # noqa: E402
import lineage_identity as li  # noqa: E402
import path_identity as pa  # noqa: E402
import triple_identity as ti  # noqa: E402

ALPHA = (b"0", b"1", b"2")
NAME = "x"


def theorem_two_side():
    """T1: two branch values and an ancestor value, 27 cases."""
    cases = 0
    bad = []
    for v0, a, b in itertools.product(ALPHA, repeat=3):
        merged, conflicts, _dec = li.three_way(
            {NAME: a}, {NAME: b}, {NAME: v0})
        want_conflict = len({v0, a, b}) == 3
        want_val = a if a != v0 else b
        cases += 1
        if bool(conflicts) != want_conflict:
            bad.append((v0, a, b))
        elif want_conflict:
            if merged:
                bad.append((v0, a, b))
        elif merged.get(NAME) != want_val:
            bad.append((v0, a, b))
    return {"cases": cases, "bad": bad}


def theorem_three_side():
    """T2: three branch values and an ancestor value, 81 cases."""
    cases = 0
    bad = []
    for v0, a, b, c in itertools.product(ALPHA, repeat=4):
        merged, conflicts, decisions = ti.three_side(
            [{NAME: a}, {NAME: b}, {NAME: c}], {NAME: v0})
        changed = {x for x in (a, b, c) if x != v0}
        want_conflict = len(changed) >= 2
        cases += 1
        if bool(conflicts) != want_conflict or (conflicts and decisions):
            bad.append((v0, a, b, c))
        elif want_conflict:
            if merged:
                bad.append((v0, a, b, c))
        else:
            want_val = next(iter(changed)) if changed else v0
            if merged.get(NAME) != want_val:
                bad.append((v0, a, b, c))
    return {"cases": cases, "bad": bad}


def theorem_width():
    """T3: the record datum and the node check for all 8 parent subsets."""
    nodes, r3, _notes, (n0, na, nb, nc) = ti.build()
    parents = [na["datum"], nb["datum"], nc["datum"]]
    cases = 0
    bad = []
    datums = set()
    for mask in itertools.product((0, 1), repeat=3):
        sel = [parents[i] for i in range(3) if mask[i]]
        one = copy.deepcopy(nodes)
        one[4]["parent_datums"] = sel
        cases += 1
        own = bi.sha(bi.canonical(one[4]["record"]))
        if one[4]["datum"] != r3["datum"] or own != one[4]["datum"]:
            bad.append(mask)
        elif li.verify_nodes(one) != []:
            bad.append(mask)
        _s, dl_one, _r = ti.seal_lineage(one)
        datums.add(dl_one)
    return {"cases": cases, "bad": bad, "distinct": len(datums),
            "node_datum": r3["datum"]}


def theorem_leaf():
    """T4: an edited leaf with a new datum, 6 parts and 2 values each."""
    nodes, r3, _notes, _p = ti.build()
    _s, dl, _r = ti.seal_lineage(nodes)
    parts = len(r3["record"]["components"])
    cases = 0
    bad = []
    seen = set()
    for i in range(parts):
        for alt in (b"tamper-1", b"tamper-2"):
            one = copy.deepcopy(nodes)
            one[4]["record"]["components"][i]["sha256"] = bi.sha(alt)
            one[4]["datum"] = bi.sha(bi.canonical(one[4]["record"]))
            _s2, dl2, _r2 = ti.seal_lineage(one)
            cases += 1
            if li.verify_nodes(one) != [] or dl2 == dl:
                bad.append((i, alt))
            seen.add(dl2)
    return {"cases": cases, "bad": bad, "distinct": len(seen),
            "parts": parts, "datum": dl}


def theorem_drop():
    """T5: drop each node of the triple lineage, one at a time."""
    nodes, _r3, _notes, _p = ti.build()
    cases = 0
    bad = []
    total = 0
    counts = {}
    for j, dropped in enumerate(nodes):
        rem = [n for k, n in enumerate(nodes) if k != j]
        want = []
        for n in rem:
            if dropped["datum"] in n["parent_datums"]:
                want.append("missing parent datum at %s: %s"
                            % (n["id"], dropped["datum"][:16]))
        probs = li.verify_nodes(rem)
        cases += 1
        total += len(probs)
        counts[dropped["id"]] = len(probs)
        if probs != want:
            bad.append(dropped["id"])
    return {"cases": cases, "bad": bad, "total": total, "counts": counts}


def _refused(blob):
    try:
        bi.ecc.decode_bytes64_raw_len(blob)
        return False
    except ValueError:
        return True


def _decodes(blob, raw):
    try:
        return bi.ecc.decode_bytes64_raw_len(blob) == raw
    except ValueError:
        return False


def theorem_repair():
    """T6: 1 flip per block repairs; 2 flips in one block are refused."""
    raw = b"theorem-identity"
    sealed = bi.ecc.encode_bytes64_raw_len(raw)
    blocks = len(sealed) // 9
    total = len(sealed) * 8
    one_ok = sum(1 for bit in range(total)
                 if _decodes(bi.flip_bits(sealed, [bit]), raw))
    same_refused = 0
    same_tot = 0
    for blk in range(blocks):
        base = blk * 72
        for p in range(72):
            for q in range(p + 1, 72):
                same_tot += 1
                if _refused(bi.flip_bits(sealed, [base + p, base + q])):
                    same_refused += 1
    cross_ok = 0
    cross_tot = 0
    for b1 in range(blocks):
        for b2 in range(b1 + 1, blocks):
            for p in range(72):
                for q in range(72):
                    cross_tot += 1
                    blob = bi.flip_bits(sealed, [b1 * 72 + p, b2 * 72 + q])
                    if _decodes(blob, raw):
                        cross_ok += 1
    return {"raw": len(raw), "sealed": len(sealed), "blocks": blocks,
            "one_ok": one_ok, "one_tot": total,
            "same_refused": same_refused, "same_tot": same_tot,
            "cross_ok": cross_ok, "cross_tot": cross_tot}


def theorem_tail():
    """T7: suffix loss fails count and root for every remaining node."""
    line = di.chain(6)
    anchor = pa.anchor_of(line)
    _as, a_dl, _ar = pa.seal_obj({"anchor": anchor})
    cases = 0
    bad = 0
    for k in range(1, len(line)):
        short = line[:-k]
        for idx in range(len(short)):
            probs = pa.verify_path(pa.make_path(short, idx), anchor)
            cases += 1
            has_count = any(p.startswith("count mismatch") for p in probs)
            has_root = any(p.startswith("root mismatch") for p in probs)
            if not (has_count and has_root):
                bad += 1
    mid = line[:3] + line[4:]
    mid_anchor = pa.anchor_of(mid)
    _ms, mid_dl, _mr = pa.seal_obj({"anchor": mid_anchor})
    own_ok = all(pa.verify_path(pa.make_path(mid, i), mid_anchor) == []
                 for i in range(len(mid)))
    return {"nodes": len(line), "cases": cases, "bad": bad,
            "mid_own_ok": own_ok, "mid_datum_differs": mid_dl != a_dl,
            "anchor_datum": a_dl, "mid_datum": mid_dl}


def check_all():
    return {
        "two": theorem_two_side(),
        "three": theorem_three_side(),
        "width": theorem_width(),
        "leaf": theorem_leaf(),
        "drop": theorem_drop(),
        "repair": theorem_repair(),
        "tail": theorem_tail(),
    }


def run():
    r = check_all()
    t = r["two"]
    print("T1 two sides: two branch values and an ancestor value")
    print("  domain: 3 values, %d cases   counterexamples: %d"
          % (t["cases"], len(t["bad"])))
    print("  a conflict holds exactly when the three values are all"
          " different; else the merged value is the value that differs"
          " from the ancestor.")
    print("")
    t = r["three"]
    print("T2 three sides: three branch values and an ancestor value")
    print("  domain: 3 values, %d cases   counterexamples: %d"
          % (t["cases"], len(t["bad"])))
    print("  a conflict holds exactly when two or more distinct values differ")
    print("  from the ancestor; a majority is only one of those cases.")
    print("")
    t = r["width"]
    print("T3 width: the node check over all 8 parent subsets of the merge")
    print("  cases: %d   counterexamples: %d   record datum %s"
          % (t["cases"], len(t["bad"]), t["node_datum"][:16]))
    print("  same record datum and no node problem for all 8;"
          " %d of 8 sealed datums are different." % t["distinct"])
    print("")
    t = r["leaf"]
    print("T4 leaf edit: %d parts, 2 edits each" % t["parts"])
    print("  cases: %d   counterexamples: %d   all sealed datums differ: %s"
          % (t["cases"], len(t["bad"]), t["distinct"] == t["cases"]))
    print("  every edit passes the node check with a matching datum;")
    print("  only the stored sealed lineage datum %s catches it."
          % t["datum"][:16])
    print("")
    t = r["drop"]
    print("T5 drop one node of the 5-node triple lineage")
    print("  cases: %d   counterexamples: %d   problems in total: %d"
          % (t["cases"], len(t["bad"]), t["total"]))
    print("  problems per dropped node: %s"
          % ", ".join("%s %d" % (k, v) for k, v in t["counts"].items()))
    print("  the problem list is exactly one missing-parent problem for each")
    print("  remaining node that names the dropped datum.")
    print("")
    t = r["repair"]
    print("T6 repair: a %d-byte raw message, %d sealed bytes, %d blocks"
          % (t["raw"], t["sealed"], t["blocks"]))
    print("  one flip: %d of %d repair" % (t["one_ok"], t["one_tot"]))
    print("  two flips in one block: %d of %d refused"
          % (t["same_refused"], t["same_tot"]))
    print("  two flips in different blocks: %d of %d repair"
          % (t["cross_ok"], t["cross_tot"]))
    print("  inputs checked: %d"
          % (t["one_tot"] + t["same_tot"] + t["cross_tot"]))
    print("")
    t = r["tail"]
    print("T7 tail: a %d-node anchored line" % t["nodes"])
    print("  suffix and node cases: %d   failures: %d"
          % (t["cases"], t["bad"]))
    print("  every suffix loss gives a count mismatch and a root mismatch.")
    print("  a mid cut passes its own rebuilt anchor: %s" % t["mid_own_ok"])
    print("  stored anchor datum %s, mid-cut datum %s, differs: %s"
          % (t["anchor_datum"][:16], t["mid_datum"][:16],
             t["mid_datum_differs"]))
    print("")
    print("these theorems are checked by exhaustion over small domains.")
    print("they are not a proof for all sizes. the per-block repair rule and")
    print("the collision resistance of SHA-256 stay assumptions.")
    return 0


def selftest():
    r = check_all()
    t = r["two"]
    assert t["cases"] == 27 and t["bad"] == []
    t = r["three"]
    assert t["cases"] == 81 and t["bad"] == []
    t = r["width"]
    assert t["cases"] == 8 and t["bad"] == [] and t["distinct"] == 8
    t = r["leaf"]
    assert t["cases"] == 14 and t["bad"] == [] and t["distinct"] == 14
    assert t["parts"] == 7
    t = r["drop"]
    assert t["cases"] == 5 and t["bad"] == [] and t["total"] == 6
    assert t["counts"] == {"N0": 3, "NA": 1, "NB": 1, "NC": 1, "R3": 0}
    t = r["repair"]
    assert t["blocks"] == 3 and t["one_ok"] == t["one_tot"] == 216
    assert t["same_refused"] == t["same_tot"] == 7668
    assert t["cross_ok"] == t["cross_tot"] == 15552
    t = r["tail"]
    assert t["nodes"] == 7 and t["cases"] == 21 and t["bad"] == 0
    assert t["mid_own_ok"] and t["mid_datum_differs"]

    print("selftest PASS")
    print("  T1 27 of 27 two-side cases follow the merge rule")
    print("  T2 81 of 81 three-side cases follow the same rule; no majority")
    print("  T3 all 8 parent subsets share one record datum; 8 sealed datums")
    print("  T4 all 14 leaf edits pass the node check; 14 datums differ")
    print("  T5 dropping 5 nodes gives exactly 6 missing-parent problems")
    print("  T6 216 single flips repair, 7668 same-block pairs refuse,")
    print("     15552 pairs in two blocks repair")
    print("  T7 all 21 suffix cases fail count and root; a mid cut needs the")
    print("     stored anchor datum")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
