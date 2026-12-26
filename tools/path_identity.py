#!/usr/bin/env python3
"""Path identity: check one node of a long line without the whole line.

The assumed USRT-REAL-739 follows the idea map (docs/identity-map.md, rank 1)
and the long line of REAL-736. A 200-decision line is 265644 sealed bytes. To
check one node, this tool builds a Merkle tree over the node hashes in line
order. The root and the node count are sealed and stored outside. A proof
carries one node and the sibling hashes on its path to the root.

  anchor   the root and the count name the whole line. Change any node
           elsewhere and the rebuilt root differs from the stored anchor.
  path     a proof of one node is small: the node plus about 8 hashes.
           The check recomputes the root and compares it with the anchor.
  node     the node is exact for its own record: the record hash and the
           leaf hash are checked. The parent links need more paths.
  limit    a forger who edits the line and rebuilds the root passes every
           path check. Only the stored anchor datum catches the change.
  length   the count in the anchor stops a shorter or longer line, but only
           as far as the stored anchor is trusted.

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

_STEPS = 200
_CHECK = (1, 100, 200)


def leaf(node):
    """Hash of one node: it covers id, parents, record and datum."""
    return bi.sha(bi.canonical(node))


def combine(left, right):
    return bi.sha(bytes.fromhex(left) + bytes.fromhex(right))


def merkle(nodes):
    """Return (root, levels). An odd last hash is carried up unchanged."""
    cur = [leaf(n) for n in nodes]
    levels = [cur]
    while len(cur) > 1:
        nxt = []
        for k in range(0, len(cur), 2):
            if k + 1 < len(cur):
                nxt.append(combine(cur[k], cur[k + 1]))
            else:
                nxt.append(cur[k])
        cur = nxt
        levels.append(cur)
    return cur[0], levels


def anchor_of(nodes):
    root, _levels = merkle(nodes)
    return {"count": len(nodes), "root": root}


def seal_obj(obj):
    raw = bi.canonical(obj)
    return bi.ecc.encode_bytes64_raw_len(raw), bi.sha(raw), raw


def make_path(nodes, index):
    """Proof for nodes[index]: the node and the sibling on each level."""
    _root, levels = merkle(nodes)
    cur = index
    siblings = []
    for lv in levels[:-1]:
        if cur % 2 == 0:
            siblings.append(["R", lv[cur + 1]] if cur + 1 < len(lv)
                            else None)
        else:
            siblings.append(["L", lv[cur - 1]])
        cur //= 2
    return {"index": index, "count": len(nodes), "node": nodes[index],
            "siblings": siblings}


def verify_path(proof, anchor):
    """Check one node against the anchor. Return a list of problems."""
    problems = []
    node = proof["node"]
    if proof.get("count") != anchor["count"]:
        problems.append("count mismatch: proof says %s, anchor says %s"
                        % (proof.get("count"), anchor["count"]))
    idx = proof.get("index")
    if not isinstance(idx, int) or not (0 <= idx < anchor["count"]):
        problems.append("index out of range: %s" % (idx,))
    if bi.sha(bi.canonical(node["record"])) != node["datum"]:
        problems.append("record hash mismatch at %s" % node["id"])
    h = leaf(node)
    for step in proof["siblings"]:
        if step is None:
            continue
        side, sib = step
        if side == "L":
            h = combine(sib, h)
        elif side == "R":
            h = combine(h, sib)
        else:
            problems.append("bad side %r" % (side,))
    if h != anchor["root"]:
        problems.append("root mismatch: proof gives %s, anchor says %s"
                        % (h[:16], anchor["root"][:16]))
    return problems


def edit_record(nodes, nid, update_datum):
    """Change the record of one node; optionally set its datum to match."""
    bad = copy.deepcopy(nodes)
    i = next(k for k, n in enumerate(bad) if n["id"] == nid)
    bad[i]["record"]["components"][2]["sha256"] = bi.sha(b"charlie-x")
    if update_datum:
        bad[i]["datum"] = bi.sha(bi.canonical(bad[i]["record"]))
    return bad


def proof_seal(nodes, index):
    proof = make_path(nodes, index)
    sealed, dl, raw = seal_obj({"proof": proof})
    return proof, sealed, dl, raw


def run():
    line = di.chain(_STEPS)
    l_seal, l_dl, l_raw = di.seal(line)
    anchor = anchor_of(line)
    a_seal, a_dl, a_raw = seal_obj({"anchor": anchor})
    print("line: %d nodes, %d raw bytes, %d blocks, %d sealed"
          % (len(line), len(l_raw), len(l_seal) // 9, len(l_seal)))
    print("anchor: count %d, root %s" % (anchor["count"],
                                         anchor["root"][:16]))
    print("  sealed %d bytes, datum %s" % (len(a_seal), a_dl[:16]))
    print("")

    # 1. Cost of one path against the whole line.
    print("index  node  siblings  raw    sealed  blocks  problems")
    first = None
    for idx in _CHECK:
        proof, p_seal, p_dl, p_raw = proof_seal(line, idx)
        if first is None:
            first = (p_raw, p_seal)
        print("%5d  %-4s  %8d  %5d  %6d  %6d  %s"
              % (idx, proof["node"]["id"], len(proof["siblings"]),
                 len(p_raw), len(p_seal), len(p_seal) // 9,
                 verify_path(proof, anchor) or "none"))
    p_raw, p_seal = first
    print("  one proof is %.1f times smaller than the sealed line"
          " (%d against %d bytes)"
          % (len(l_seal) / len(p_seal), len(p_seal), len(l_seal)))
    print("")

    # 2. Edit the record at R100, with and without a new datum.
    bad_old = edit_record(line, "R100", False)
    proof, _s, _d, _r = proof_seal(bad_old, 100)
    print("edit: change the record at R100")
    print("  old datum: %s" % verify_path(proof, anchor))
    bad_new = edit_record(line, "R100", True)
    proof, _s, _d, _r = proof_seal(bad_new, 100)
    print("  new datum: %s" % verify_path(proof, anchor))
    print("")

    # 3. Swap the node in a valid proof; tamper a sibling hash.
    proof = make_path(line, 100)
    swapped = copy.deepcopy(proof)
    swapped["node"] = line[101]
    print("swap: put the R101 node in the R100 proof")
    print("  problems: %s" % verify_path(swapped, anchor))
    tampered = copy.deepcopy(proof)
    tampered["siblings"][0][1] = bi.sha(b"x")
    print("tamper: change one sibling hash")
    print("  problems: %s" % verify_path(tampered, anchor))
    print("")

    # 4. Forge: edit R100 and rebuild the whole tree and the anchor.
    bad_anchor = anchor_of(bad_new)
    bad_a_seal, bad_a_dl, bad_a_raw = seal_obj({"anchor": bad_anchor})
    proof, _s, _d, _r = proof_seal(bad_new, 100)
    print("forge: rebuild the tree and the anchor after the edit")
    print("  proof against the forged anchor: %s"
          % (verify_path(proof, bad_anchor) or "none"))
    print("  stored anchor datum %s, forged anchor datum %s"
          % (a_dl[:16], bad_a_dl[:16]))
    print("  only the stored anchor datum catches it: %s" % (a_dl != bad_a_dl))
    print("")

    # 5. Loss: drop the tail, and drop a node in the middle.
    short = line[:200]
    short_anchor = anchor_of(short)
    short_proof = make_path(short, 100)
    print("tail: drop R200 and rebuild the anchor")
    print("  proof of R100 against the stored anchor: %s"
          % verify_path(short_proof, anchor))
    mid = [n for n in line if n["id"] != "R50"]
    mid_anchor = anchor_of(mid)
    mid_seal, mid_dl, _mid_raw = seal_obj({"anchor": mid_anchor})
    mid_proof = make_path(mid, 100)
    print("cut: drop R50 and rebuild the anchor")
    print("  proof of R100 against the rebuilt anchor: %s"
          % (verify_path(mid_proof, mid_anchor) or "none"))
    print("  rebuilt anchor datum %s differs from stored %s: %s"
          % (mid_dl[:16], a_dl[:16], mid_dl != a_dl))
    print("")

    # 6. Check a parent link with more paths.
    p100 = make_path(line, 100)
    parent_proofs = [make_path(line, 99), make_path(line, 0)]
    links_ok = all(verify_path(p, anchor) == [] for p in parent_proofs)
    by_datum = {p["node"]["datum"]: p["node"]["id"] for p in parent_proofs}
    named = [by_datum.get(d) for d in p100["node"]["parent_datums"]]
    sizes = [proof_seal(line, 99)[1], proof_seal(line, 0)[1]]
    print("parent: check the two parents of R100 with two more paths")
    print("  R100 parent datums: %s" % ", ".join(named))
    print("  all three proofs verify: %s"
          % (links_ok and verify_path(p100, anchor) == []))
    print("  two parent proofs are %d + %d sealed bytes"
          % (len(sizes[0]), len(sizes[1])))
    print("")

    # 7. A flip in the sealed proof.
    proof, p_seal, p_dl, p_raw = proof_seal(line, 100)
    ok = bi.ecc.decode_bytes64_raw_len(bi.flip_bits(p_seal, [0])) == p_raw
    try:
        bi.ecc.decode_bytes64_raw_len(bi.flip_bits(p_seal, [0, 1]))
        two = "decoded"
    except Exception as exc:
        two = "refused: %s" % exc
    print("fault: flip bits in the sealed proof of R100")
    print("  one flip repaired: %s   datum matches: %s"
          % (ok, bi.sha(bi.ecc.decode_bytes64_raw_len(
              bi.flip_bits(p_seal, [0]))) == p_dl))
    print("  two flips in one block: %s   (%d blocks)"
          % (two, len(p_seal) // 9))
    print("")
    print("one node can be checked with its own bytes and about 8 hashes.")
    print("the anchor names the whole line and its count. the path does not")
    print("check the rest of the line: only the stored anchor datum does.")
    print("a parent link needs one more path. a rebuilt root needs the")
    print("stored anchor datum to catch the change.")
    return 0


def selftest():
    line = di.chain(_STEPS)
    assert len(line) == 201
    root_a, _l1 = merkle(line)
    root_b, _l2 = merkle(copy.deepcopy(line))
    assert root_a == root_b
    anchor = anchor_of(line)
    assert anchor["count"] == 201 and anchor["root"] == root_a

    # 1. Paths for the first, middle and last node verify.
    for idx in _CHECK:
        proof, p_seal, p_dl, p_raw = proof_seal(line, idx)
        assert verify_path(proof, anchor) == []
        assert len(proof["siblings"]) == 8
        assert p_raw == bi.canonical({"proof": proof})
        assert bi.ecc.decode_bytes64_raw_len(p_seal) == p_raw
    proof, p_seal, _d, p_raw = proof_seal(line, 100)
    assert len(p_raw) * 100 < len(di.seal(line)[2])

    # 2. An edited record fails the record hash; with a new datum it fails
    # the root.
    bad_old = edit_record(line, "R100", False)
    proof_old, _s, _d, _r = proof_seal(bad_old, 100)
    probs = verify_path(proof_old, anchor)
    assert "record hash mismatch at R100" in probs
    assert any(p.startswith("root mismatch") for p in probs)
    bad_new = edit_record(line, "R100", True)
    proof_new, _s, _d, _r = proof_seal(bad_new, 100)
    probs = verify_path(proof_new, anchor)
    assert len(probs) == 1 and probs[0].startswith("root mismatch"), probs

    # 3. A swapped node or a changed sibling fails the root.
    swapped = copy.deepcopy(proof)
    swapped["node"] = line[101]
    assert any(p.startswith("root mismatch")
               for p in verify_path(swapped, anchor))
    tampered = copy.deepcopy(proof)
    tampered["siblings"][0][1] = bi.sha(b"x")
    assert any(p.startswith("root mismatch")
               for p in verify_path(tampered, anchor))

    # 4. A rebuilt tree passes its own anchor; the stored datum differs.
    _s1, a_dl, _r1 = seal_obj({"anchor": anchor})
    bad_anchor = anchor_of(bad_new)
    _s2, bad_a_dl, _r2 = seal_obj({"anchor": bad_anchor})
    assert verify_path(proof_new, bad_anchor) == []
    assert a_dl != bad_a_dl

    # 5. A tail loss fails count and root; a mid cut is caught only by the
    # anchor datum.
    short = line[:200]
    short_proof = make_path(short, 100)
    probs = verify_path(short_proof, anchor)
    assert any(p.startswith("count mismatch") for p in probs)
    assert any(p.startswith("root mismatch") for p in probs)
    mid = [n for n in line if n["id"] != "R50"]
    mid_anchor = anchor_of(mid)
    _s3, mid_dl, _r3 = seal_obj({"anchor": mid_anchor})
    assert verify_path(make_path(mid, 100), mid_anchor) == []
    assert mid_dl != a_dl

    # 6. Parent links: the two parents of R100 are in the anchored line.
    p100 = make_path(line, 100)
    by_datum = {}
    for idx in (99, 0):
        p = make_path(line, idx)
        assert verify_path(p, anchor) == []
        by_datum[p["node"]["datum"]] = p["node"]["id"]
    named = [by_datum.get(d) for d in p100["node"]["parent_datums"]]
    assert named == ["R99", "N0"], named

    # 7. A one-bit flip in the sealed proof is repaired; two in one block
    # are not.
    assert bi.ecc.decode_bytes64_raw_len(bi.flip_bits(p_seal, [0])) == p_raw
    try:
        bi.ecc.decode_bytes64_raw_len(bi.flip_bits(p_seal, [0, 1]))
        raise AssertionError("two flips must not decode")
    except AssertionError:
        raise
    except Exception:
        pass

    print("selftest PASS")
    print("  paths for R1, R100 and R200 verify against the anchor")
    print("  an edited record fails the record hash and the root")
    print("  a swapped node or a changed sibling fails the root")
    print("  a rebuilt tree passes its own anchor; the stored datum differs")
    print("  a tail loss fails count and root; a mid cut needs the anchor")
    print("  both parents of R100 verify with two more paths")
    print("  one flip in the sealed proof repairs; two in one block fail")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
