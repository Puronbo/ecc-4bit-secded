#!/usr/bin/env python3
"""Prune identity: keep the root and the last part of a long line.

The assumed USRT-REAL-743 continues the checkpoint question (REAL-738), the
path question (REAL-739) and the real-history trial (REAL-742), and follows
the idea map (rank 1): pruning and retention. A 200-decision line is kept as
its root N0 and its last 50 decisions: R151 to R200. R1 to R150 are pruned.

Every decision names N0 as a parent, so N0 stays in the kept file. R151 names
two parents: R150 (pruned) and N0 (kept), so the node check on the pruned
file alone reports one missing parent datum at R151. Two Merkle paths against
the original anchor (root and count of the full line) travel with the file:

  - a path for R150 shows the pruned parent is a real node of the anchor;
  - a path for R151 binds its parent link to the anchor.

  cost      the kept file plus two paths plus the anchor is much smaller
            than the full sealed line.
  check     the prune check passes on the clean suffix; a cut inside the kept
            part fails at its child.
  edit      an edit inside the kept suffix with a moved link still needs the
            stored datum of the pruned file.
  boundary  a changed parent link at R151 fails its path; a swapped boundary
            proof leaves R151's parent missing.
  loss      a smaller suffix is accepted when it carries the proof of its new
            first node; only the stored pruned-file datum names which suffix
            is current.
  limit     the pruned prefix cannot be checked node by node any more. The
            original anchor names its count and root, and the paths bind the
            boundary, not every pruned node.

Commands:
  run       run the six cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import copy
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import branching_identity as bi  # noqa: E402
import depth_identity as di  # noqa: E402
import lineage_identity as li  # noqa: E402
import path_identity as pi  # noqa: E402

_STEPS = 200
_KEEP = 50


def build():
    """Return (line, kept, proofs, anchor) for the 200-decision line."""
    line = di.chain(_STEPS)
    anchor = pi.anchor_of(line)
    kept = [line[0]] + line[-_KEEP:]
    proofs = [pi.make_path(line, 150), pi.make_path(line, 151)]
    return line, kept, proofs, anchor


def prune_check(kept, proofs, anchor):
    """Check a kept suffix with its boundary proofs. Return problems."""
    problems = []
    kept_d = {n["datum"] for n in kept}
    proof_nodes = {}
    for proof in proofs:
        for p in pi.verify_path(proof, anchor):
            problems.append("boundary proof: " + p)
        proof_nodes[proof["node"]["datum"]] = proof["node"]
    for n in kept:
        if bi.sha(bi.canonical(n["record"])) != n["datum"]:
            problems.append("record hash mismatch at %s" % n["id"])
    for n in kept:
        pn = proof_nodes.get(n["datum"])
        if pn is not None and bi.canonical(n) != bi.canonical(pn):
            problems.append(
                "kept node %s differs from its anchored proof" % n["id"])
    bound = {d: n for d, n in proof_nodes.items() if d not in kept_d}
    for d, n in bound.items():
        if not any(d in k["parent_datums"] for k in kept):
            problems.append(
                "pruned boundary node %s is not a parent of any kept node"
                % n["id"])
    for n in kept:
        for pd in n["parent_datums"]:
            if pd not in kept_d and pd not in bound:
                problems.append("missing parent datum at %s: %s"
                                % (n["id"], pd[:16]))
        if any(pd in bound for pd in n["parent_datums"]) \
                and n["datum"] not in proof_nodes:
            problems.append(
                "kept boundary node %s has no proof against the anchor"
                % n["id"])
    return problems


def proof_seal(proof):
    return pi.seal_obj({"proof": proof})


def run():
    line, kept, proofs, anchor = build()
    f_seal, f_dl, f_raw = di.seal(line)
    a_seal, a_dl, a_raw = pi.seal_obj({"anchor": anchor})
    k_seal, k_dl, k_raw = di.seal(kept)
    p_sizes = [proof_seal(p) for p in proofs]
    total_sealed = len(k_seal) + sum(len(s) for s, _d, _r in p_sizes) \
        + len(a_seal)
    print("full line: %d nodes, %d raw bytes, %d blocks, %d sealed"
          % (len(line), len(f_raw), len(f_seal) // 9, len(f_seal)))
    print("pruned file: N0 and the last %d decisions (%s to %s), %d nodes,"
          " %d raw, %d blocks, %d sealed"
          % (_KEEP, kept[1]["id"], kept[-1]["id"], len(kept), len(k_raw),
             len(k_seal) // 9, len(k_seal)))
    print("  full node check on the pruned file alone: %s"
          % li.verify_nodes(kept))
    print("")
    print("boundary proofs against the original anchor (count %d, root %s):"
          % (anchor["count"], anchor["root"][:16]))
    for proof, (s, dl, raw) in zip(proofs, p_sizes):
        print("  %-4s  %d siblings  raw %d  sealed %d  blocks %d  check %s"
              % (proof["node"]["id"], len(proof["siblings"]), len(raw),
                 len(s), len(s) // 9, pi.verify_path(proof, anchor) or "none"))
    print("  anchor sealed %d bytes, datum %s" % (len(a_seal), a_dl[:16]))
    print("  total kept + proofs + anchor: %d sealed bytes, %d blocks"
          % (total_sealed, total_sealed // 9))
    print("  against %d sealed for the full line: saves %d bytes (%.1f%%)"
          % (len(f_seal), len(f_seal) - total_sealed,
             100.0 * (len(f_seal) - total_sealed) / len(f_seal)))
    print("  prune check: %s" % (prune_check(kept, proofs, anchor) or "none"))
    print("  lookup R100 in the pruned file: %s"
          % ("absent" if all(n["id"] != "R100" for n in kept) else "present"))
    print("")

    # 1. A cut inside the kept suffix.
    inner_cut = [n for n in kept if n["id"] != "R175"]
    print("cut: drop R175 from the kept suffix")
    print("  prune check: %s" % prune_check(inner_cut, proofs, anchor))
    print("")

    # 2. An edit inside the kept suffix with a moved link.
    bad = copy.deepcopy(kept)
    i = next(k for k, n in enumerate(bad) if n["id"] == "R175")
    old = bad[i]["datum"]
    bad[i]["record"]["components"][2]["sha256"] = bi.sha(b"charlie-x")
    bad[i]["datum"] = bi.sha(bi.canonical(bad[i]["record"]))
    bad[i]["choice"] = {"c": "charlie-x"}
    bad[i]["basis"] = {"c": "new"}
    bad[i + 1]["parent_datums"] = [bad[i]["datum"] if p == old else p
                                   for p in bad[i + 1]["parent_datums"]]
    b_seal, b_dl, _b_raw = di.seal(bad)
    print("edit: change R175 and move the link at R176")
    print("  prune check: %s" % (prune_check(bad, proofs, anchor) or "none"))
    print("  stored pruned-file datum %s, edited datum %s, differs: %s"
          % (k_dl[:16], b_dl[:16], k_dl != b_dl))
    print("")

    # 3. Tamper the boundary: point R151 at a node from the middle of the
    # line, and swap a boundary proof.
    tamper = copy.deepcopy(kept)
    r50 = next(n for n in line if n["id"] == "R50")
    tamper[1]["parent_datums"] = [r50["datum"], line[0]["datum"]]
    print("boundary: change R151's first parent to the R50 datum")
    print("  prune check: %s" % prune_check(tamper, proofs, anchor))
    swapped = [pi.make_path(line, 50), proofs[1]]
    print("boundary: replace R150's proof with R50's proof")
    print("  prune check: %s" % prune_check(kept, swapped, anchor))
    print("")

    # 4. A cut at the boundary, and a smaller suffix with its own proofs.
    less = [kept[0]] + kept[2:]
    l_seal, l_dl, l_raw = di.seal(less)
    print("loss: drop the boundary node R151 (keep N0 and R152 to R200)")
    print("  prune check without a new proof: %s"
          % prune_check(less, proofs, anchor))
    less_proofs = [pi.make_path(line, 151), pi.make_path(line, 152)]
    print("  prune check with proofs for R151 and R152: %s"
          % (prune_check(less, less_proofs, anchor) or "none"))
    print("  sealed %d bytes, datum %s; stored datum differs: %s"
          % (len(l_seal), l_dl[:16], l_dl != k_dl))
    print("")

    # 5. A flip in the sealed pruned file.
    ok = bi.ecc.decode_bytes64_raw_len(bi.flip_bits(k_seal, [0])) == k_raw
    print("fault: one bit flipped in the sealed pruned file")
    print("  repaired: %s   datum matches: %s   blocks: %d"
          % (ok, bi.sha(bi.ecc.decode_bytes64_raw_len(
              bi.flip_bits(k_seal, [0]))) == k_dl, len(k_seal) // 9))
    print("")
    print("pruning saves most of the line. the boundary stays exact with two")
    print("paths against the original anchor: the pruned parent R150 and the")
    print("first kept node R151. the pruned prefix R1 to R150 is no longer")
    print("checkable node by node; the anchor names its count and root, and")
    print("the stored datum of the pruned file names the chosen suffix.")
    return 0


def selftest():
    line, kept, proofs, anchor = build()
    assert len(line) == 201 and len(kept) == _KEEP + 1
    assert kept[0]["id"] == "N0" and kept[1]["id"] == "R151"
    assert kept[-1]["id"] == "R200"
    f_seal, _f_dl, _f_raw = di.seal(line)
    k_seal, k_dl, k_raw = di.seal(kept)
    assert len(k_seal) < len(f_seal) // 3
    assert bi.ecc.decode_bytes64_raw_len(k_seal) == k_raw
    assert bi.ecc.decode_bytes64_raw_len(bi.flip_bits(k_seal, [0])) == k_raw

    # The pruned file alone shows one boundary link as missing.
    probs = li.verify_nodes(kept)
    assert probs == ["missing parent datum at R151: %s"
                     % line[150]["datum"][:16]], probs

    # 1. The clean suffix passes the prune check with its proofs.
    for proof in proofs:
        assert pi.verify_path(proof, anchor) == []
    assert prune_check(kept, proofs, anchor) == []
    total = len(k_seal) + sum(len(proof_seal(p)[0]) for p in proofs) \
        + len(pi.seal_obj({"anchor": anchor})[0])
    assert total * 3 < len(f_seal)

    # 2. A cut inside the kept suffix fails at the child.
    inner_cut = [n for n in kept if n["id"] != "R175"]
    probs = prune_check(inner_cut, proofs, anchor)
    assert len(probs) == 1
    assert probs[0].startswith("missing parent datum at R176: ")

    # 3. An edit inside the kept suffix passes; the stored datum differs.
    bad = copy.deepcopy(kept)
    i = next(k for k, n in enumerate(bad) if n["id"] == "R175")
    old = bad[i]["datum"]
    bad[i]["record"]["components"][2]["sha256"] = bi.sha(b"charlie-x")
    bad[i]["datum"] = bi.sha(bi.canonical(bad[i]["record"]))
    bad[i + 1]["parent_datums"] = [bad[i]["datum"] if p == old else p
                                   for p in bad[i + 1]["parent_datums"]]
    assert prune_check(bad, proofs, anchor) == []
    _s, b_dl, _r = di.seal(bad)
    assert b_dl != k_dl

    # 4. A changed boundary parent fails its proof; a swapped proof leaves
    # the parent missing.
    tamper = copy.deepcopy(kept)
    r50 = next(n for n in line if n["id"] == "R50")
    tamper[1]["parent_datums"] = [r50["datum"], line[0]["datum"]]
    probs = prune_check(tamper, proofs, anchor)
    assert any("kept node R151 differs from its anchored proof" in p
               for p in probs)
    assert any("pruned boundary node R150 is not a parent" in p
               for p in probs)
    assert any(p.startswith("missing parent datum at R151") for p in probs)
    swapped = [pi.make_path(line, 50), proofs[1]]
    probs = prune_check(kept, swapped, anchor)
    assert any("pruned boundary node R50 is not a parent" in p
               for p in probs)
    assert any(p.startswith("missing parent datum at R151") for p in probs)

    # 5. A boundary cut needs a new proof; then the smaller suffix verifies
    # against the anchor, and its own datum differs.
    less = [kept[0]] + kept[2:]
    probs = prune_check(less, proofs, anchor)
    assert probs == [
        "pruned boundary node R150 is not a parent of any kept node",
        "kept boundary node R152 has no proof against the anchor"], probs
    less_proofs = [pi.make_path(line, 151), pi.make_path(line, 152)]
    assert prune_check(less, less_proofs, anchor) == []
    _s, l_dl, _r = di.seal(less)
    assert l_dl != k_dl

    # 6. The pruned prefix is gone; the anchor still names the full line.
    assert all(n["id"] != "R100" for n in kept)
    assert anchor["count"] == 201
    assert len(line) - len(kept) == 150

    print("selftest PASS")
    print("  the root and the last 50 of 200 decisions are kept; 150 pruned")
    print("  the pruned file alone reports one missing parent at R151")
    print("  two boundary proofs make the prune check clean")
    print("  total size is below one third of the full sealed line")
    print("  a cut inside the kept suffix fails at its child")
    print("  an edit inside the suffix needs the stored pruned-file datum")
    print("  a changed boundary parent and a swapped proof both fail")
    print("  a smaller suffix verifies with new proofs; its datum differs")
    print("  the sealed pruned file repairs a one-bit flip")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
