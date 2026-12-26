#!/usr/bin/env python3
"""Application identity: an approval ledger for the docs of this repo.

The assumed USRT-REAL-746 applies the identity tool set to one real task:
keep a small ledger that names which version of three repository docs was
reviewed and approved. The docs stay in the repository. The ledger holds
only their SHA-256 hashes, in a lineage of nodes.

  files       read three real files at a fixed commit (the REAL-741 commit
              e7b94cf): docs/repair-ledger.md, docs/identity-map.md and
              tools/README.md. The root record V0 holds their hashes.
  round 1     editor A changes identity-map; editor B changes repair-ledger.
              A three-way merge with V0 takes both changes with no conflict.
  round 2     editors C and D both change tools/README.md. The merge refuses.
              A reviewer named alice picks D's value; the resolve node R1
              stores the choice, the basis (side B, editor D) and the actor.
  seal        the 7-node lineage and the anchor (count and root) are sealed.
              An auditor holds only the anchor and a few proofs: the head
              proof, the two parent proofs, and the root proof.
  tamper      another valid decision, a dropped parent link, and a renamed
              actor all pass the node check; the stored anchor datum and the
              allow list catch them.
  limit       the name alice is in the record, not a proof of the hand; no
              key signs it. The record says what was picked, not that it was
              right. The docs are bound by hash, not stored in the ledger.

Commands:
  run       run the ledger from root to audit
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import copy
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import authority_identity as ai  # noqa: E402
import branching_identity as bi  # noqa: E402
import lineage_identity as li  # noqa: E402
import path_identity as pa  # noqa: E402
import resolve_identity as ri  # noqa: E402

_REV = "e7b94cffa6a17fe8e56196cac4749e7e4ddf363c"
FILES = [
    ("repair-ledger", "docs/repair-ledger.md"),
    ("identity-map", "docs/identity-map.md"),
    ("tools-readme", "tools/README.md"),
]
REL = [
    ("tools-readme", "identity-map"),
    ("identity-map", "repair-ledger"),
    ("tools-readme", "repair-ledger"),
]
NOTE_A = b"\n<!-- A: reviewer note for the identity map -->\n"
NOTE_B = b"\n<!-- B: reviewer note for the repair ledger -->\n"
NOTE_C = b"\n<!-- C: application row, first draft -->\n"
NOTE_D = b"\n<!-- D: application row, reviewer edit -->\n"
ALLOWED = {"alice"}
HEAD = "R1"


def read_docs(rev=_REV):
    """Read the three files as bytes at a fixed commit."""
    out = {}
    for name, path in FILES:
        out[name] = subprocess.check_output(
            ["git", "-C", ROOT, "show", "%s:%s" % (rev, path)])
    return out


def seal(nodes):
    raw = bi.canonical({"nodes": nodes})
    sealed = bi.ecc.encode_bytes64_raw_len(raw)
    return sealed, bi.sha(raw), raw


def build():
    """Return (docs, nodes, info) for the full approval ledger."""
    docs = read_docs()
    rels = list(REL)
    v0 = li.make_node("V0", "root", [], docs, rels)

    # Round 1: A edits identity-map, B edits repair-ledger.
    doc_a = dict(docs)
    doc_a["identity-map"] = docs["identity-map"] + NOTE_A
    doc_b = dict(docs)
    doc_b["repair-ledger"] = docs["repair-ledger"] + NOTE_B
    na = li.make_node("NA", "split", [v0["datum"]], doc_a, rels)
    nb = li.make_node("NB", "split", [v0["datum"]], doc_b, rels)
    merged, conflicts_1, decisions_1 = li.three_way(doc_a, doc_b, docs)
    rels_m = li.restore_relations(set(merged), [rels])
    m = li.make_node("M", "merge", [na["datum"], nb["datum"]], merged,
                     rels_m)

    # Round 2: C and D both edit tools/README.md.
    doc_c = dict(merged)
    doc_c["tools-readme"] = merged["tools-readme"] + NOTE_C
    doc_d = dict(merged)
    doc_d["tools-readme"] = merged["tools-readme"] + NOTE_D
    nc = li.make_node("NC", "split", [m["datum"]], doc_c, rels_m)
    nd = li.make_node("ND", "split", [m["datum"]], doc_d, rels_m)
    _m2, conflicts_2, _d2 = li.three_way(doc_c, doc_d, merged)
    _r, r1, unresolved = ri.make_resolution(
        doc_c, doc_d, merged, {"tools-readme": doc_d["tools-readme"]},
        [nc["datum"], nd["datum"]], [rels_m])
    if unresolved:
        raise AssertionError(unresolved)
    r1["id"] = HEAD
    r1 = ai.with_actor(r1, "alice")

    nodes = [v0, na, nb, m, nc, nd, r1]
    info = {"docs": docs, "doc_a": doc_a, "doc_b": doc_b, "doc_c": doc_c,
            "doc_d": doc_d, "merged": merged, "conflicts_1": conflicts_1,
            "decisions_1": decisions_1, "conflicts_2": conflicts_2,
            "rels_m": rels_m}
    return docs, nodes, info


def pick_nodes(info, docs):
    """The three picks for tools/README.md, built on the same two parents."""
    out = {}
    nc_datum = li.make_node("NC", "split", [], info["doc_c"],
                            info["rels_m"])["datum"]
    nd_datum = li.make_node("ND", "split", [], info["doc_d"],
                            info["rels_m"])["datum"]
    base = info["merged"]
    picks = {
        "C": {"tools-readme": info["doc_c"]["tools-readme"]},
        "D": {"tools-readme": info["doc_d"]["tools-readme"]},
        "new": {"tools-readme": base["tools-readme"] + NOTE_C + NOTE_D},
    }
    for label, choice in picks.items():
        _m, node, unp = ri.make_resolution(
            info["doc_c"], info["doc_d"], base, choice,
            [nc_datum, nd_datum], [info["rels_m"]])
        if unp:
            raise AssertionError(unp)
        out[label] = node
    return out


def disk_check(v0, docs):
    """Compare the root record hashes with the real file bytes."""
    by_name = {c["name"]: c["sha256"]
               for c in v0["record"]["components"]}
    hits = 0
    for name, _path in FILES:
        if by_name[name] == bi.sha(docs[name]):
            hits += 1
    return hits


def head_disk_check(head, docs):
    """How many file hashes of the head record equal the commit file bytes."""
    by_name = {c["name"]: c["sha256"]
               for c in head["record"]["components"]}
    return sum(1 for name, _p in FILES if by_name[name] == bi.sha(docs[name]))


def run():
    docs, nodes, info = build()
    v0, na, nb, m, nc, nd, r1 = nodes
    sealed, dl, raw = seal(nodes)
    anchor = pa.anchor_of(nodes)
    a_seal, a_dl, _a_raw = pa.seal_obj({"anchor": anchor})
    doc_bytes = sum(len(v) for v in docs.values())
    rec_raw = len(bi.canonical(v0["record"]))
    print("root V0: %d files at commit %s, %d bytes on disk"
          % (len(FILES), _REV[:7], doc_bytes))
    for name, path in FILES:
        print("  %-14s %-22s %6d bytes  sha256 %s"
              % (name, path, len(docs[name]), bi.sha(docs[name])[:16]))
    print("  record raw: %d bytes (hashes only)   root datum %s"
          % (rec_raw, v0["datum"][:16]))
    print("  record hashes equal the file bytes: %d of %d"
          % (disk_check(v0, docs), len(FILES)))
    print("")

    print("round 1: editor A changes identity-map, editor B changes"
          " repair-ledger")
    print("  conflicts: %s   decisions: %s"
          % (info["conflicts_1"], info["decisions_1"]))
    by_name = {c["name"]: c["sha256"] for c in m["record"]["components"]}
    print("  merge M holds A's map: %s   holds B's ledger: %s"
          % (by_name["identity-map"] == bi.sha(info["doc_a"]["identity-map"]),
             by_name["repair-ledger"]
             == bi.sha(info["doc_b"]["repair-ledger"])))
    print("  merge M datum %s   node check: %s"
          % (m["datum"][:16], li.verify_nodes(nodes) or "none"))
    print("")

    print("round 2: editors C and D both change tools/README.md")
    print("  merge conflict: %s" % info["conflicts_2"])
    picks = pick_nodes(info, docs)
    for label in ("C", "D", "new"):
        node = picks[label]
        print("  pick %-3s -> basis %s   datum %s"
              % (label, node["basis"]["tools-readme"], node["datum"][:8]))
    print("  approved: %s, by alice, choice on tools/README.md, basis %s,"
          " datum %s"
          % (HEAD, r1["basis"]["tools-readme"], r1["datum"][:8]))
    print("  allow list %s: %s" % (sorted(ALLOWED),
                                   ai.allowed(r1, ALLOWED) or "ok"))
    print("")

    print("sealed ledger: %d nodes (V0, NA, NB, M, NC, ND, R1)"
          % len(nodes))
    print("  raw %d bytes, %d blocks, %d sealed bytes, datum %s"
          % (len(raw), len(sealed) // 9, len(sealed), dl[:16]))
    print("  anchor: count %d, root %s" % (anchor["count"],
                                           anchor["root"][:16]))
    print("  anchor sealed %d bytes, datum %s" % (len(a_seal), a_dl[:16]))
    print("  node check: %s   head record equals disk files: %d of %d"
          % (li.verify_nodes(nodes) or "none", head_disk_check(r1, docs),
             len(FILES)))
    print("")

    print("audit: the auditor holds the anchor datum and some proofs")
    head_proof = pa.make_path(nodes, 6)
    hp_seal, hp_dl, hp_raw = pa.seal_obj({"proof": head_proof})
    print("  head proof: index 6, %d siblings, %d raw, %d sealed bytes"
          % (len(head_proof["siblings"]), len(hp_raw), len(hp_seal)))
    print("  head proof against the anchor: %s"
          % (pa.verify_path(head_proof, anchor) or "none"))
    for label, idx in (("NC", 4), ("ND", 5), ("V0", 0)):
        p = pa.make_path(nodes, idx)
        _s, _d, pr = pa.seal_obj({"proof": p})
        print("  %s proof: %d raw, %d sealed bytes, verify: %s"
              % (label, len(pr), len(_s),
                 pa.verify_path(p, anchor) or "none"))
    print("  head names parents: %s"
          % ", ".join(sorted(n["id"] for n in nodes
                             if n["datum"] in r1["parent_datums"])))
    print("  head record says: by %s, basis %s, choice holds D's note: %s"
          % (r1["by"], r1["basis"]["tools-readme"],
             r1["choice"]["tools-readme"].encode()
             == docs["tools-readme"] + NOTE_D))
    print("  anchor + head proof = %d sealed bytes against %d sealed"
          " bytes of ledger (%.1f times smaller)"
          % (len(a_seal) + len(hp_seal), len(sealed),
             len(sealed) / (len(a_seal) + len(hp_seal))))
    print("")

    # Tamper 1: another valid decision (pick C) on the same two parents.
    other = ai.with_actor(picks["C"], "alice")
    other["id"] = HEAD
    alt = list(nodes)
    alt[6] = other
    alt_sealed, alt_dl, _ar = seal(alt)
    alt_anchor = pa.anchor_of(alt)
    _s, alt_a_dl, _r = pa.seal_obj({"anchor": alt_anchor})
    alt_proof = pa.make_path(alt, 6)
    print("tamper 1: swap the approved head for a valid pick of C")
    print("  node check: %s" % (li.verify_nodes(alt) or "none"))
    print("  new head proof against the stored anchor: %s"
          % pa.verify_path(alt_proof, anchor))
    print("  new head proof against the rebuilt anchor: %s"
          % (pa.verify_path(alt_proof, alt_anchor) or "none"))
    print("  stored anchor datum %s, rebuilt %s, differs: %s"
          % (a_dl[:16], alt_a_dl[:16], alt_a_dl != a_dl))
    print("")

    # Tamper 2: drop one parent link of the head; node check cannot see it.
    one_parent = copy.deepcopy(nodes)
    one_parent[6]["parent_datums"] = [nc["datum"]]
    _os, one_dl, _or = seal(one_parent)
    one_anchor = pa.anchor_of(one_parent)
    _s, one_a_dl, _r = pa.seal_obj({"anchor": one_anchor})
    print("tamper 2: drop the ND parent link from the head")
    print("  node check: %s" % (li.verify_nodes(one_parent) or "none"))
    print("  head proof against the stored anchor: %s"
          % (pa.verify_path(pa.make_path(one_parent, 6), anchor)))
    print("  rebuilt anchor datum differs from stored: %s"
          % (one_a_dl != a_dl))
    print("")

    # Tamper 3: rename the actor; the allow list refuses it.
    renamed = copy.deepcopy(nodes)
    renamed[6] = ai.with_actor(renamed[6], "bob")
    renamed[6]["id"] = HEAD
    _rs, re_dl, _rr = seal(renamed)
    print("tamper 3: rename the actor alice to bob, with the new datum")
    print("  node check: %s" % (li.verify_nodes(renamed) or "none"))
    print("  allow list: %s" % ai.allowed(renamed[6], ALLOWED))
    print("  sealed datum equals the stored ledger datum: %s"
          % (re_dl == dl))
    print("")

    # Noise: one bit in the sealed ledger and in the sealed head proof.
    ok_l = bi.ecc.decode_bytes64_raw_len(bi.flip_bits(sealed, [0])) == raw
    ok_p = (bi.ecc.decode_bytes64_raw_len(bi.flip_bits(hp_seal, [0]))
            == hp_raw)
    print("fault: one bit flipped in the sealed ledger and in the head proof")
    print("  ledger repaired: %s   proof repaired: %s"
          % (ok_l, ok_p))
    print("")
    print("the docs stay in the repository; the ledger holds their hashes.")
    print("the anchor names the reviewed version and the approved decision.")
    print("who decided is a name in the record and an allow list, not proof.")
    print("whether the pick was right is a decision, not a stored fact.")
    return 0


def selftest():
    docs, nodes, info = build()
    v0, na, nb, m, nc, nd, r1 = nodes
    assert len(nodes) == 7 and len(r1["parent_datums"]) == 2
    assert li.verify_nodes(nodes) == []
    assert info["conflicts_1"] == []
    assert info["conflicts_2"] == ["tools-readme"]
    assert r1["by"] == "alice" and r1["record"]["by"] == "alice"
    assert r1["choice"]["tools-readme"].encode() == (docs["tools-readme"]
                                                     + NOTE_D)
    assert r1["basis"] == {"tools-readme": "B"}
    assert ai.allowed(r1, ALLOWED) == []
    assert disk_check(v0, docs) == 3
    assert head_disk_check(r1, docs) == 0
    assert bi.sha(bi.canonical(r1["record"])) == r1["datum"]

    sealed, dl, raw = seal(nodes)
    assert bi.ecc.decode_bytes64_raw_len(sealed) == raw
    assert bi.ecc.decode_bytes64_raw_len(bi.flip_bits(sealed, [0])) == raw
    anchor = pa.anchor_of(nodes)
    a_seal, a_dl, _ar = pa.seal_obj({"anchor": anchor})
    assert anchor["count"] == 7
    hp = pa.make_path(nodes, 6)
    assert pa.verify_path(hp, anchor) == []
    hp_seal, _hpd, hp_raw = pa.seal_obj({"proof": hp})
    assert bi.ecc.decode_bytes64_raw_len(bi.flip_bits(hp_seal, [0])) == hp_raw
    for idx in (4, 5, 0):
        assert pa.verify_path(pa.make_path(nodes, idx), anchor) == []
    assert len(hp_seal) + len(a_seal) < len(sealed)

    picks = pick_nodes(info, docs)
    assert len({picks[k]["datum"] for k in picks}) == 3
    assert picks["C"]["basis"]["tools-readme"] == "A"
    assert picks["D"]["datum"] != picks["C"]["datum"]

    # Tamper 1: another valid decision fails the stored anchor.
    other = ai.with_actor(picks["C"], "alice")
    alt = list(nodes)
    alt[6] = other
    assert li.verify_nodes(alt) == []
    _as, alt_a_dl, _ar2 = pa.seal_obj({"anchor": pa.anchor_of(alt)})
    assert alt_a_dl != a_dl
    probs = pa.verify_path(pa.make_path(alt, 6), anchor)
    assert len(probs) == 1 and probs[0].startswith("root mismatch"), probs

    # Tamper 2: a dropped parent link passes the node check.
    one_parent = copy.deepcopy(nodes)
    one_parent[6]["parent_datums"] = [nc["datum"]]
    assert li.verify_nodes(one_parent) == []
    _s, one_dl, _r = seal(one_parent)
    assert one_dl != dl
    probs = pa.verify_path(pa.make_path(one_parent, 6), anchor)
    assert len(probs) == 1 and probs[0].startswith("root mismatch"), probs

    # Tamper 3: a renamed actor passes the node check; the rule refuses it.
    renamed = copy.deepcopy(nodes)
    renamed[6] = ai.with_actor(renamed[6], "bob")
    assert li.verify_nodes(renamed) == []
    assert ai.allowed(renamed[6], ALLOWED) == [
        "not allowed to decide: bob"]
    _rs, re_dl, _rr = seal(renamed)
    assert re_dl != dl and re_dl != one_dl

    print("selftest PASS")
    print("  root record binds the 3 real files at commit e7b94cf (hashes)")
    print("  round 1 merge takes A's map and B's ledger with no conflict")
    print("  round 2 conflicts on tools/README.md; alice picks D")
    print("  the 7-node ledger seals; anchor count 7; head and parent proofs")
    print("  verify; anchor plus head proof is smaller than the ledger")
    print("  another valid pick, a dropped parent link and a renamed actor")
    print("  all pass the node check; the stored anchor datum and the allow")
    print("  list catch them")
    print("  one flip repairs in the sealed ledger and in the head proof")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
