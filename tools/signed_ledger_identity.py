#!/usr/bin/env python3
"""Signed ledger identity: sign the anchor and head proof of a ledger.

The assumed USRT-REAL-748 closes rank 1 of the idea map: in the approval
ledger (REAL-746) the actor is a name in the record and an allow list. This
tool signs the release statement with the demo RSA key of REAL-740.

A release statement is one sealed package:

  package = {anchor, head, by, sig}

  anchor  count, Merkle root, and the shape header of REAL-747
  head    the proof of the approved head node (REAL-739)
  by      the actor name (alice)
  sig     RSA PKCS#1 v1.5 with SHA-256 over canonical({anchor, head})

The public keys sit in their own sealed key anchor. The ledger, the anchor
and the key anchor come from the fixed REAL-741 commit, so the numbers do not
change with later commits.

  valid     alice signs the anchor and head proof. The signature, the proof,
            the anchor datum, the key anchor datum, the node check and the
            allow list all pass.
  header    edit the shape header, sign again with alice's key. The signature
            passes and the proof still gives the same root; only the stored
            anchor datum catches the change.
  head      edit the head choice (or record) without a new signature. The
            signature fails and the proof fails the root.
  bob       bob signs a package that says by = alice: it fails under alice's
            key. bob signs a package that says by = bob: the signature
            passes and the allow list refuses bob.
  carol     carol signs with her own key: no public key in the key anchor.
  replay    move alice's signature from the pick-C release to the approved
            release: the signed bytes differ, so it fails.
  keys      replace alice's public key in the key anchor with a forger's
            key and sign again. Every local check passes; only the stored
            key anchor datum catches it.
  limit     a key proves possession, not the person. A stolen key signs.
            The keys are 1024-bit demo keys made in memory; no key is stored.

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import copy
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import application_identity as app  # noqa: E402
import authority_identity as ai  # noqa: E402
import branching_identity as bi  # noqa: E402
import lineage_identity as li  # noqa: E402
import path_identity as pa  # noqa: E402
import shape_identity as sh  # noqa: E402
import signature_identity as sig  # noqa: E402

_BITS = sig._BITS


def seal_obj(obj):
    raw = bi.canonical(obj)
    return bi.ecc.encode_bytes64_raw_len(raw), bi.sha(raw), raw


def signed_bytes(anchor, head):
    """The bytes covered by the signature: the anchor and the head proof."""
    return bi.canonical({"anchor": anchor, "head": head})


def sign_release(anchor, head, actor, key):
    pkg = {"anchor": copy.deepcopy(anchor), "head": copy.deepcopy(head),
           "by": actor}
    pkg["sig"] = sig.rsa_sign(signed_bytes(pkg["anchor"], pkg["head"]), key)
    return pkg


def verify_package(pkg, keys, anchor_datum, key_datum):
    """Check the stored datums, the proof, and the signature."""
    problems = []
    anchor = pkg["anchor"]
    head = pkg["head"]
    if bi.sha(bi.canonical({"anchor": anchor})) != anchor_datum:
        problems.append("anchor datum differs from the stored one")
    if bi.sha(bi.canonical(keys)) != key_datum:
        problems.append("key anchor datum differs from the stored one")
    problems.extend(pa.verify_path(head, anchor))
    who = pkg.get("by")
    if not who:
        problems.append("no actor in the package")
    elif who not in keys.get("keys", {}):
        problems.append("no public key for %s" % who)
    else:
        pub = dict(keys["keys"][who])
        pub["n"] = int(pub["n"], 16)
        if not sig.rsa_verify(signed_bytes(anchor, head),
                              pkg.get("sig", ""), pub):
            problems.append("bad signature for %s" % who)
    return problems


def setup():
    """Build the ledger, keys, anchor, release package, and pick-C release."""
    docs, nodes, info = app.build()
    anchor = sh.anchor_with_shape(nodes)
    head = pa.make_path(nodes, 6)
    alice = sig.keygen()
    bob = sig.keygen()
    keys = sig.make_anchor({"alice": sig.public_key(alice),
                            "bob": sig.public_key(bob)})
    pkg = sign_release(anchor, head, "alice", alice)

    alt = list(nodes)
    alt_node = ai.with_actor(app.pick_nodes(info, docs)["C"], "alice")
    alt_node["id"] = app.HEAD
    alt[6] = alt_node
    alt_anchor = sh.anchor_with_shape(alt)
    alt_head = pa.make_path(alt, 6)
    alt_pkg = sign_release(alt_anchor, alt_head, "alice", alice)
    return {"docs": docs, "nodes": nodes, "anchor": anchor, "head": head,
            "alice": alice, "bob": bob, "keys": keys, "pkg": pkg,
            "alt_pkg": alt_pkg}


def run():
    s = setup()
    nodes, anchor, head = s["nodes"], s["anchor"], s["head"]
    keys, pkg, alice, bob = s["keys"], s["pkg"], s["alice"], s["bob"]
    k_seal, k_dl, k_raw = seal_obj(keys)
    a_datum = bi.sha(bi.canonical({"anchor": anchor}))
    p_seal, p_dl, p_raw = seal_obj({"package": pkg})
    unsigned = {"anchor": package_anchor(pkg), "head": pkg["head"],
                "by": pkg["by"]}
    u_raw = bi.canonical(unsigned)
    print("keys: %d-bit RSA, fresh in memory on each run" % _BITS)
    print("  key anchor: alice and bob, %d raw bytes, %d sealed bytes,"
          " datum %s" % (len(k_raw), len(k_seal), k_dl[:16]))
    print("  no private key is stored in any record or in this repository.")
    print("ledger: %d nodes (from the REAL-746 application), anchor count %d"
          % (len(nodes), anchor["count"]))
    print("  anchor with shape header: %d raw bytes, stored datum %s"
          % (len(bi.canonical({"anchor": anchor})), a_datum[:16]))
    print("  head proof: %d raw, %d sealed bytes, 3 siblings"
          % (len(bi.canonical({"proof": head})),
             len(seal_obj({"proof": head})[0])))
    print("package: anchor, head proof, by, sig")
    print("  without the signature: %d raw bytes" % len(u_raw))
    print("  with the signature:    %d raw bytes (+%d), sealed %d bytes,"
          " %d blocks" % (len(p_raw), len(p_raw) - len(u_raw), len(p_seal),
                          len(p_seal) // 9))
    print("  signature: 128 bytes, 256 hex chars; package datum %s"
          % p_dl[:16])
    print("")

    # 1. Valid release.
    print("valid release: alice signs the anchor and the head proof")
    print("  verify package: %s"
          % (verify_package(pkg, keys, a_datum, k_dl) or "none"))
    print("  node check: %s   allow list %s: %s"
          % (li.verify_nodes(nodes) or "none", sorted(ai.ALLOWED),
             ai.allowed(nodes[6], ai.ALLOWED) or "ok"))
    print("  head record says by %s, basis %s; the signature covers the"
          " anchor and the proof" % (nodes[6]["by"],
                                     nodes[6]["basis"]["tools-readme"]))
    print("")

    # 2. Edit the shape header and sign again with alice's key.
    header = copy.deepcopy(anchor)
    header["shape"]["parents"][4] = 2
    pkg_h = sign_release(header, head, "alice", alice)
    print("header: set the R3 parent count from 3 to 2 and sign again")
    print("  signature under alice's key: %s"
          % (sig.rsa_verify(signed_bytes(header, head), pkg_h["sig"],
                            dict(keys["keys"]["alice"], n=alice["n"]))
             and "valid" or "bad"))
    print("  proof against the edited anchor: %s"
          % (pa.verify_path(head, header) or "none"))
    print("  verify package against the stored datums: %s"
          % verify_package(pkg_h, keys, a_datum, k_dl))
    print("  the stored anchor datum catches a validly signed header edit.")
    print("")

    # 3. Edit the head choice without a new signature.
    bad_head = copy.deepcopy(pkg)
    bad_head["head"]["node"]["choice"]["tools-readme"] = "charlie-2"
    print("head: change the choice in the head proof, keep the signature")
    print("  record hash still matches: %s"
          % (bi.sha(bi.canonical(bad_head["head"]["node"]["record"]))
             == bad_head["head"]["node"]["datum"]))
    print("  verify package: %s"
          % verify_package(bad_head, keys, a_datum, k_dl))
    print("")

    # 4. bob signs as alice, bob signs as bob, carol has no key.
    pkg_j = sign_release(anchor, head, "alice", bob)
    ok_bob = sig.rsa_verify(signed_bytes(anchor, head), pkg_j["sig"],
                            {"n": bob["n"], "e": bob["e"]})
    print("bob: sign a package that says by = alice")
    print("  verify package: %s"
          % verify_package(pkg_j, keys, a_datum, k_dl))
    print("  the same signature under bob's key is valid: %s" % ok_bob)
    pkg_k = sign_release(anchor, head, "bob", bob)
    bob_node = ai.with_actor(nodes[6], "bob")
    print("bob: sign a package that says by = bob")
    print("  verify package: %s"
          % (verify_package(pkg_k, keys, a_datum, k_dl) or "none"))
    print("  allow list %s on the head record: %s"
          % (sorted(ai.ALLOWED), ai.allowed(bob_node, ai.ALLOWED)))
    carol = sig.keygen()
    pkg_c = sign_release(anchor, head, "carol", carol)
    print("carol: sign with her own key")
    print("  verify package: %s"
          % verify_package(pkg_c, keys, a_datum, k_dl))
    print("")

    # 5. Replay alice's signature from the pick-C release.
    replay = copy.deepcopy(pkg)
    replay["sig"] = s["alt_pkg"]["sig"]
    print("replay: move alice's signature from the pick-C release")
    print("  the two releases differ (anchor and head): %s"
          % (signed_bytes(s["alt_pkg"]["anchor"], s["alt_pkg"]["head"])
             != signed_bytes(anchor, head)))
    print("  verify package: %s"
          % verify_package(replay, keys, a_datum, k_dl))
    print("")

    # 6. Forge the key anchor: replace alice's key and sign again.
    forger = sig.keygen()
    forged_keys = sig.make_anchor({"alice": sig.public_key(forger),
                                   "bob": sig.public_key(bob)})
    pkg_f = sign_release(anchor, head, "alice", forger)
    _fs, f_dl, _fr = seal_obj(forged_keys)
    print("keys: replace alice's public key with the forger's key")
    print("  local checks with the forged keys: %s"
          % (verify_package(pkg_f, forged_keys, a_datum, f_dl) or "none"))
    print("  against the stored key datum: %s"
          % verify_package(pkg_f, forged_keys, a_datum, k_dl))
    print("  stored key datum %s, forged key datum %s, differs: %s"
          % (k_dl[:16], f_dl[:16], f_dl != k_dl))
    print("")

    # 7. Flips in the sealed package and key anchor.
    ok_p = bi.ecc.decode_bytes64_raw_len(bi.flip_bits(p_seal, [0])) == p_raw
    ok_k = bi.ecc.decode_bytes64_raw_len(bi.flip_bits(k_seal, [0])) == k_raw
    print("fault: flip one bit in the sealed package and the key anchor")
    print("  package repaired: %s (%d blocks)   key anchor repaired: %s"
          " (%d blocks)" % (ok_p, len(p_seal) // 9, ok_k,
                            len(k_seal) // 9))
    print("")
    print("a signed release names the key that approved this anchor and this")
    print("head proof. the stored anchor datum and key datum stay the final")
    print("check. a key proves possession, not the person; a stolen key")
    print("still signs. the demo keys are %d-bit and live in memory only."
          % _BITS)
    return 0


def package_anchor(pkg):
    """The anchor inside a package (helper for the size print)."""
    return pkg["anchor"]


def selftest():
    s = setup()
    nodes, anchor, head = s["nodes"], s["anchor"], s["head"]
    keys, pkg, alice, bob = s["keys"], s["pkg"], s["alice"], s["bob"]
    k_seal, k_dl, k_raw = seal_obj(keys)
    a_datum = bi.sha(bi.canonical({"anchor": anchor}))
    p_seal, _p_dl, p_raw = seal_obj({"package": pkg})
    assert anchor["count"] == 7 and anchor["shape"]["nodes"] == 7
    assert verify_package(pkg, keys, a_datum, k_dl) == []
    assert li.verify_nodes(nodes) == []
    assert ai.allowed(nodes[6], ai.ALLOWED) == []
    assert len(pkg["sig"]) == 2 * (_BITS // 8) == 256
    assert bi.ecc.decode_bytes64_raw_len(p_seal) == p_raw
    assert bi.ecc.decode_bytes64_raw_len(bi.flip_bits(p_seal, [0])) == p_raw
    assert bi.ecc.decode_bytes64_raw_len(k_seal) == k_raw
    assert bi.ecc.decode_bytes64_raw_len(bi.flip_bits(k_seal, [0])) == k_raw

    # A signed header edit passes the signature; the anchor datum catches it.
    header = copy.deepcopy(anchor)
    header["shape"]["parents"][4] = 2
    pkg_h = sign_release(header, head, "alice", alice)
    assert verify_package(pkg_h, keys, a_datum, k_dl) == [
        "anchor datum differs from the stored one"], \
        verify_package(pkg_h, keys, a_datum, k_dl)
    assert pa.verify_path(head, header) == []

    # A head edit without a new signature fails the signature and the root.
    bad_head = copy.deepcopy(pkg)
    bad_head["head"]["node"]["choice"]["tools-readme"] = "charlie-2"
    probs = verify_package(bad_head, keys, a_datum, k_dl)
    assert "bad signature for alice" in probs, probs
    assert any(p.startswith("root mismatch") for p in probs), probs
    assert bi.sha(bi.canonical(bad_head["head"]["node"]["record"])) \
        == bad_head["head"]["node"]["datum"]

    # bob signs as alice; under bob's key the same signature is valid.
    pkg_j = sign_release(anchor, head, "alice", bob)
    assert verify_package(pkg_j, keys, a_datum, k_dl) == [
        "bad signature for alice"]
    assert sig.rsa_verify(signed_bytes(anchor, head), pkg_j["sig"],
                          {"n": bob["n"], "e": bob["e"]})
    # bob signs as bob: the signature passes, the allow list refuses bob.
    pkg_k = sign_release(anchor, head, "bob", bob)
    assert verify_package(pkg_k, keys, a_datum, k_dl) == []
    assert ai.allowed(ai.with_actor(nodes[6], "bob"), ai.ALLOWED) == [
        "not allowed to decide: bob"]
    # carol has no public key in the key anchor.
    carol = sig.keygen()
    pkg_c = sign_release(anchor, head, "carol", carol)
    assert verify_package(pkg_c, keys, a_datum, k_dl) == [
        "no public key for carol"]

    # A replayed signature from the pick-C release fails.
    replay = copy.deepcopy(pkg)
    replay["sig"] = s["alt_pkg"]["sig"]
    assert verify_package(replay, keys, a_datum, k_dl) == [
        "bad signature for alice"]
    assert signed_bytes(s["alt_pkg"]["anchor"], s["alt_pkg"]["head"]) \
        != signed_bytes(anchor, head)

    # A forged key anchor passes locally; the stored key datum catches it.
    forger = sig.keygen()
    forged_keys = sig.make_anchor({"alice": sig.public_key(forger),
                                   "bob": sig.public_key(bob)})
    pkg_f = sign_release(anchor, head, "alice", forger)
    assert verify_package(pkg_f, forged_keys, a_datum, k_dl) == [
        "key anchor datum differs from the stored one"]
    _fs, f_dl, _fr = seal_obj(forged_keys)
    assert f_dl != k_dl
    assert verify_package(pkg_f, forged_keys, a_datum, f_dl) == []

    print("selftest PASS")
    print("  alice's signed release passes signature, proof, both stored")
    print("  datums, the node check, and the allow list")
    print("  a signed header edit passes the signature; the stored anchor")
    print("  datum catches it")
    print("  a head edit without a new signature fails signature and root")
    print("  bob as alice fails under alice's key; bob as bob passes the")
    print("  signature and the allow list refuses him; carol has no key")
    print("  a replayed signature from the pick-C release fails")
    print("  a forged key anchor passes locally; the stored key datum")
    print("  catches it")
    print("  one flip repairs in the sealed package and in the key anchor")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
