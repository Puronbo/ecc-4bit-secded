#!/usr/bin/env python3
"""Quorum identity: k of n root keys must sign a recovery action.

The assumed USRT-752 closes rank 1 of the idea map: in REAL-751 one root key
signs a revocation or a recovery rotation, so one stolen root key can act.
This tool replaces the single root key with a set of root keys and a
threshold:

  roots      {"r1": pub, "r2": pub, "r3": pub}
  threshold  2   (k of n)
  revoked    {actor, key, from, by: "root", signers: {name: sig}}
  rotation   root note {actor, old, new, from, by: "root", signers: {...}}
             or old-key note {actor, old, new, from, by: "old", sig}

A root action is valid when at least `threshold` distinct root names have a
valid signature over the same body. Unknown root names and bad signatures
are named. Old-key notes work as in REAL-750 and REAL-751.

  owner       2 of 3 root keys (r1, r2) sign the recovery note and the
              revocation of alice0 from release 3. Release 1 before the
              revocation and release 4 by alice1 verify; release 4 by
              alice0 fails.
  one signer  a note or a revocation with only r1 fails: 1 of 2 required.
  forged      r1 signs, a forger signs as r2: one bad signature is named
              and the count is 1 of 2.
  unknown     a signer r4 not in the anchor is named; 1 of 2 required.
  stolen one  a thief with one root key (r1) cannot revoke alice1 or rotate
              to the thief's key: 1 of 2 required.
  threshold   rewrite the threshold from 2 to 1 and sign with r1 only:
              every local check passes; the stored key datum catches it.
  stolen two  a thief with two root keys (r1, r2) builds a full anchor and
              a release 4 by the thief's key: local checks pass; only the
              stored key datum catches the rewritten anchor.
  limit       threshold is a number in the sealed key anchor. The anchor
              datum is the final check. Keys are 1024-bit demo keys made
              fresh in memory; no key is stored.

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
import branching_identity as bi  # noqa: E402
import path_identity as pa  # noqa: E402
import revocation_identity as rev  # noqa: E402
import rotation_identity as rot  # noqa: E402
import shape_identity as sh  # noqa: E402
import signature_identity as sig  # noqa: E402

_BITS = sig._BITS


def make_root_rotation(actor, old_n, new_key, from_release, root_keys,
                       signers):
    new_n = sig.public_key(new_key)["n"]
    body = rot.note_body(actor, old_n, new_n, from_release)
    note = dict(body)
    note["by"] = "root"
    note["signers"] = {
        name: sig.rsa_sign(bi.canonical(body), root_keys[name])
        for name in signers
    }
    return note


def make_revocation(actor, key_n, from_release, root_keys, signers):
    body = {"actor": actor, "key": key_n, "from": from_release,
            "by": "root"}
    note = dict(body)
    note["signers"] = {
        name: sig.rsa_sign(bi.canonical(body), root_keys[name])
        for name in signers
    }
    return note


def root_action(keys, body, signers, label):
    """Count valid root signatures; name bad and unknown signers."""
    problems = []
    roots = keys.get("roots", {})
    need = keys.get("threshold", 1)
    good = 0
    for name in sorted(signers):
        if name not in roots:
            problems.append("unknown root signer %s in %s" % (name, label))
            continue
        if sig.rsa_verify(bi.canonical(body), signers[name],
                          rev.pub_dict(roots[name])):
            good += 1
        else:
            problems.append("bad root signature from %s in %s"
                            % (name, label))
    if good < need:
        problems.append("%s has %d of %d required root signatures"
                        % (label, good, need))
    return problems


def verify_revocations(keys):
    problems = []
    for rv in keys.get("revoked", []):
        actor = rv.get("actor")
        chain = keys["keys"].get(actor, [])
        if not any(e["n"] == rv.get("key") for e in chain):
            problems.append(
                "revocation names a key not in the anchor for %s" % actor)
            continue
        body = {"actor": actor, "key": rv.get("key"),
                "from": rv.get("from"), "by": rv.get("by")}
        problems.extend(root_action(
            keys, body, rv.get("signers", {}),
            "revocation for %s" % actor))
    return problems


def verify_rotation(keys):
    problems = []
    covered = {}
    for note in keys.get("rotation", []):
        actor = note.get("actor")
        chain = keys["keys"].get(actor, [])
        old = next((e for e in chain if e["n"] == note.get("old")), None)
        new = next((e for e in chain if e["n"] == note.get("new")), None)
        if old is None or new is None:
            problems.append(
                "rotation note names a key not in the anchor for %s" % actor)
            continue
        i = chain.index(old)
        if i + 1 >= len(chain) or chain[i + 1] is not new:
            problems.append(
                "rotation note for %s does not match the key order" % actor)
            continue
        if new["from"] != note.get("from"):
            problems.append(
                "rotation note for %s says release %s, key says %s"
                % (actor, note.get("from"), new["from"]))
        covered[(actor, new["n"])] = covered.get(
            (actor, new["n"]), 0) + 1
        body = rot.note_body(actor, note["old"], note["new"], note["from"])
        signer = note.get("by", "old")
        if signer == "old":
            rv = rev.revoked_from(keys, actor, old["n"])
            if rv is not None and note["from"] >= rv:
                problems.append(
                    "rotation note for %s uses a key revoked from release %s"
                    % (actor, rv))
            elif not sig.rsa_verify(bi.canonical(body), note.get("sig", ""),
                                    rot.pub(old)):
                problems.append("bad rotation signature for %s" % actor)
        elif signer == "root":
            problems.extend(root_action(
                keys, body, note.get("signers", {}),
                "recovery note for %s" % actor))
        else:
            problems.append(
                "unknown signer %r in rotation note for %s" % (signer, actor))
    for actor, chain in keys["keys"].items():
        if not chain:
            problems.append("no key for %s" % actor)
            continue
        if chain[0]["from"] != 1:
            problems.append("first key for %s starts at release %s"
                            % (actor, chain[0]["from"]))
        for i in range(1, len(chain)):
            if chain[i]["from"] <= chain[i - 1]["from"]:
                problems.append("key order for %s at entry %d" % (actor, i))
            n = covered.get((actor, chain[i]["n"]), 0)
            if n == 0:
                problems.append(
                    "no rotation note for %s entry %d" % (actor, i))
            elif n > 1:
                problems.append(
                    "more than one rotation note for %s entry %d" % (actor, i))
    return problems


def verify_release(pkg, keys, anchor_datum, key_datum):
    problems = []
    if bi.sha(bi.canonical({"anchor": pkg["anchor"]})) != anchor_datum:
        problems.append("anchor datum differs from the stored one")
    if bi.sha(bi.canonical(keys)) != key_datum:
        problems.append("key anchor datum differs from the stored one")
    problems.extend(pa.verify_path(pkg["head"], pkg["anchor"]))
    problems.extend(verify_revocations(keys))
    problems.extend(verify_rotation(keys))
    who = pkg.get("by")
    chain = keys["keys"].get(who, [])
    if not chain:
        problems.append("no public key for %s" % who)
        return problems
    valid = rot.active_entry(keys, who, pkg["release"])
    if valid is None:
        problems.append("no key for %s at release %s"
                        % (who, pkg["release"]))
        return problems
    raw = rot.release_bytes(pkg)
    if not sig.rsa_verify(raw, pkg.get("sig", ""), rot.pub(valid)):
        other = None
        for e in chain:
            if e is not valid and sig.rsa_verify(raw, pkg.get("sig", ""),
                                                 rot.pub(e)):
                other = e
                break
        if other is not None:
            problems.append(
                "key of %s is not active at release %s (key from release %s)"
                % (who, pkg["release"], other["from"]))
        else:
            problems.append("bad signature for %s" % who)
    else:
        rv = rev.revoked_from(keys, who, valid["n"])
        if rv is not None and pkg["release"] >= rv:
            problems.append("key of %s was revoked from release %s"
                            % (who, rv))
    return problems


def setup():
    docs, nodes, info = app.build()
    anchor = sh.anchor_with_shape(nodes)
    head = pa.make_path(nodes, 6)
    root_keys = {"r1": sig.keygen(), "r2": sig.keygen(),
                 "r3": sig.keygen()}
    alice0 = sig.keygen()
    alice1 = sig.keygen()
    bob0 = sig.keygen()
    thief = sig.keygen()
    a0 = rot.entry_of(alice0, 1)
    a1 = rot.entry_of(alice1, 3)
    b0 = rot.entry_of(bob0, 1)
    t3 = rot.entry_of(thief, 3)
    roots3 = {name: sig.public_key(k) for name, k in root_keys.items()}
    owner = {
        "roots": roots3,
        "threshold": 2,
        "keys": {"alice": [a0, a1], "bob": [b0]},
        "rotation": [make_root_rotation(
            "alice", a0["n"], alice1, 3, root_keys, ["r1", "r2"])],
        "revoked": [make_revocation(
            "alice", a0["n"], 3, root_keys, ["r1", "r2"])],
    }
    single = {
        "roots": {"r1": roots3["r1"]},
        "threshold": 1,
        "keys": {"alice": [a0, a1], "bob": [b0]},
        "rotation": [make_root_rotation(
            "alice", a0["n"], alice1, 3, root_keys, ["r1"])],
        "revoked": [make_revocation(
            "alice", a0["n"], 3, root_keys, ["r1"])],
    }
    return {"nodes": nodes, "anchor": anchor, "head": head,
            "root_keys": root_keys, "alice0": alice0, "alice1": alice1,
            "thief": thief, "thief_entry": t3, "owner": owner,
            "single": single, "a0": a0, "b0": b0}


def run():
    s = setup()
    anchor, head = s["anchor"], s["head"]
    owner, single = s["owner"], s["single"]
    rk = s["root_keys"]
    alice0, alice1, thief = s["alice0"], s["alice1"], s["thief"]
    a0, b0, t3 = s["a0"], s["b0"], s["thief_entry"]
    a1 = rot.entry_of(alice1, 3)
    a_datum = bi.sha(bi.canonical({"anchor": anchor}))
    k_seal, k_dl, k_raw = rot.seal_obj(owner)
    s_seal, s_dl, s_raw = rot.seal_obj(single)
    print("keys: %d-bit RSA, fresh in memory on each run" % _BITS)
    print("  ledger anchor datum %s (from REAL-746)" % a_datum[:16])
    print("  single root key anchor (1 of 1): %d raw, %d sealed bytes"
          % (len(s_raw), len(s_seal)))
    print("  quorum anchor (2 of 3 roots r1, r2, r3): %d raw, %d sealed"
          " bytes, datum %s" % (len(k_raw), len(k_seal), k_dl[:16]))
    print("  each root action carries two signatures instead of one.")
    print("  no private key is stored in any record or in this repository.")
    print("")

    r1 = rot.make_release(1, anchor, head, "alice", alice0)
    r4 = rot.make_release(4, anchor, head, "alice", alice1)
    p_seal, p_dl, p_raw = rot.seal_obj({"package": r4})
    print("release 4 package: %d raw, %d sealed bytes, datum %s"
          % (len(p_raw), len(p_seal), p_dl[:16]))
    print("")

    # 1. Owner anchor with 2 of 3 signatures.
    print("owner: release 1 by alice0 (before the revocation)")
    print("  verify: %s"
          % (verify_release(r1, owner, a_datum, k_dl) or "none"))
    print("owner: release 4 by alice1 (recovery note and revocation signed"
          " by r1 and r2)")
    print("  verify: %s"
          % (verify_release(r4, owner, a_datum, k_dl) or "none"))
    r4_old = rot.make_release(4, anchor, head, "alice", alice0)
    print("owner: release 4 by alice0")
    print("  verify: %s"
          % verify_release(r4_old, owner, a_datum, k_dl))
    print("")

    # 2. One signer only.
    one = copy.deepcopy(owner)
    one["rotation"][0] = make_root_rotation(
        "alice", a0["n"], alice1, 3, rk, ["r1"])
    one["revoked"][0] = make_revocation(
        "alice", a0["n"], 3, rk, ["r1"])
    print("one signer: r1 signs the recovery note and the revocation")
    print("  rotation check: %s" % verify_rotation(one))
    print("  revocation check: %s" % verify_revocations(one))
    print("")

    # 3. A forged second signature.
    forger = sig.keygen()
    bad = copy.deepcopy(owner)
    body = rot.note_body("alice", a0["n"], a1["n"], 3)
    note = copy.deepcopy(owner["rotation"][0])
    note["signers"]["r2"] = sig.rsa_sign(bi.canonical(body), forger)
    bad["rotation"][0] = note
    print("forged signer: r1 signs, a forger signs as r2")
    print("  rotation check: %s" % verify_rotation(bad))
    print("")

    # 4. An unknown root name.
    unk = copy.deepcopy(owner)
    note = copy.deepcopy(owner["rotation"][0])
    note["signers"] = {"r1": note["signers"]["r1"],
                       "r4": sig.rsa_sign(bi.canonical(body), forger)}
    unk["rotation"][0] = note
    print("unknown signer: r4 is not in the root set")
    print("  rotation check: %s" % verify_rotation(unk))
    print("")

    # 5. A thief with one stolen root key.
    st = copy.deepcopy(owner)
    st["keys"]["alice"] = [a0, t3]
    st["rotation"] = [make_root_rotation(
        "alice", a0["n"], thief, 3, rk, ["r1"])]
    st["revoked"] = []
    st2 = copy.deepcopy(owner)
    st2["revoked"] = [make_revocation(
        "alice", owner["keys"]["alice"][1]["n"], 3, rk, ["r1"])]
    print("stolen one root key: the thief holds r1 and tries to rotate to"
          " the thief's key, and to revoke alice1")
    print("  rotation check: %s" % verify_rotation(st))
    print("  revocation check: %s" % verify_revocations(st2))
    print("")

    # 6. Rewrite the threshold from 2 to 1.
    th = copy.deepcopy(one)
    th["threshold"] = 1
    _ts, th_dl, _tr = rot.seal_obj(th)
    print("threshold rewrite: set threshold to 1, sign with r1 only")
    print("  local check against the rewritten key datum: %s"
          % (verify_release(r4, th, a_datum, th_dl) or "none"))
    print("  against the stored key datum: %s"
          % verify_release(r4, th, a_datum, k_dl))
    print("  rewritten key datum %s, stored %s, differs: %s"
          % (th_dl[:16], k_dl[:16], th_dl != k_dl))
    print("")

    # 7. A thief with two stolen root keys.
    two = {
        "roots": owner["roots"],
        "threshold": 2,
        "keys": {"alice": [a0, t3], "bob": [b0]},
        "rotation": [make_root_rotation(
            "alice", a0["n"], thief, 3, rk, ["r1", "r2"])],
        "revoked": [],
    }
    _ws, w_dl, _wr = rot.seal_obj(two)
    r4_t = rot.make_release(4, anchor, head, "alice", thief)
    print("stolen two root keys: the thief holds r1 and r2, installs a"
          " recovery note and writes a new anchor")
    print("  local check against the thief's key datum: %s"
          % (verify_release(r4_t, two, a_datum, w_dl) or "none"))
    print("  against the stored owner key datum: %s"
          % verify_release(r4_t, two, a_datum, k_dl))
    print("  thief key datum %s, owner key datum %s, differs: %s"
          % (w_dl[:16], k_dl[:16], w_dl != k_dl))
    print("")

    # 8. Flips in the sealed owner anchor and release package.
    ok_k = bi.ecc.decode_bytes64_raw_len(bi.flip_bits(k_seal, [0])) == k_raw
    ok_p = bi.ecc.decode_bytes64_raw_len(bi.flip_bits(p_seal, [0])) == p_raw
    print("fault: flip one bit in the sealed quorum anchor and release")
    print("  key anchor repaired: %s (%d blocks)   package repaired: %s"
          " (%d blocks)" % (ok_k, len(k_seal) // 9, ok_p,
                            len(p_seal) // 9))
    print("")
    print("k of n root signatures replace one root key. one stolen root key")
    print("cannot revoke or rotate; two stolen root keys can build a whole")
    print("anchor, and only the stored key datum catches the rewrite. the")
    print("threshold sits in the sealed anchor that the stored datum names.")
    return 0


def selftest():
    s = setup()
    anchor, head = s["anchor"], s["head"]
    owner, single = s["owner"], s["single"]
    rk = s["root_keys"]
    alice0, alice1 = s["alice0"], s["alice1"]
    a0, b0, t3 = s["a0"], s["b0"], s["thief_entry"]
    a_datum = bi.sha(bi.canonical({"anchor": anchor}))
    k_seal, k_dl, k_raw = rot.seal_obj(owner)
    _ss, s_dl, s_raw = rot.seal_obj(single)
    assert len(k_raw) > len(s_raw) and k_dl != s_dl
    assert verify_rotation(owner) == []
    assert verify_revocations(owner) == []
    assert verify_release(rot.make_release(1, anchor, head, "alice", alice0),
                          owner, a_datum, k_dl) == []
    r4 = rot.make_release(4, anchor, head, "alice", alice1)
    assert verify_release(r4, owner, a_datum, k_dl) == []
    r4_old = rot.make_release(4, anchor, head, "alice", alice0)
    assert verify_release(r4_old, owner, a_datum, k_dl) == [
        "key of alice is not active at release 4 (key from release 1)"]

    # One signer only.
    one = copy.deepcopy(owner)
    one["rotation"][0] = make_root_rotation(
        "alice", a0["n"], alice1, 3, rk, ["r1"])
    one["revoked"][0] = make_revocation(
        "alice", a0["n"], 3, rk, ["r1"])
    assert verify_rotation(one) == [
        "recovery note for alice has 1 of 2 required root signatures"]
    assert verify_revocations(one) == [
        "revocation for alice has 1 of 2 required root signatures"]

    # A forged second signature and an unknown root name.
    forger = sig.keygen()
    body = rot.note_body("alice", a0["n"],
                         rot.entry_of(alice1, 3)["n"], 3)
    bad = copy.deepcopy(owner)
    note = copy.deepcopy(owner["rotation"][0])
    note["signers"]["r2"] = sig.rsa_sign(bi.canonical(body), forger)
    bad["rotation"][0] = note
    assert verify_rotation(bad) == [
        "bad root signature from r2 in recovery note for alice",
        "recovery note for alice has 1 of 2 required root signatures"]
    unk = copy.deepcopy(owner)
    note = copy.deepcopy(owner["rotation"][0])
    note["signers"] = {"r1": note["signers"]["r1"],
                       "r4": sig.rsa_sign(bi.canonical(body), forger)}
    unk["rotation"][0] = note
    assert verify_rotation(unk) == [
        "unknown root signer r4 in recovery note for alice",
        "recovery note for alice has 1 of 2 required root signatures"]

    # One stolen root key cannot act.
    st = copy.deepcopy(owner)
    st["keys"]["alice"] = [a0, t3]
    st["rotation"] = [make_root_rotation(
        "alice", a0["n"], s["thief"], 3, rk, ["r1"])]
    st["revoked"] = []
    assert verify_rotation(st) == [
        "recovery note for alice has 1 of 2 required root signatures"]
    st2 = copy.deepcopy(owner)
    st2["revoked"] = [make_revocation(
        "alice", owner["keys"]["alice"][1]["n"], 3, rk, ["r1"])]
    assert verify_revocations(st2) == [
        "revocation for alice has 1 of 2 required root signatures"]

    # Threshold rewrite passes locally; the stored datum catches it.
    th = copy.deepcopy(one)
    th["threshold"] = 1
    _ts, th_dl, _tr = rot.seal_obj(th)
    assert verify_release(r4, th, a_datum, th_dl) == []
    assert verify_release(r4, th, a_datum, k_dl) == [
        "key anchor datum differs from the stored one"]
    assert th_dl != k_dl

    # Two stolen root keys can build an anchor; the stored datum catches it.
    two = {
        "roots": owner["roots"],
        "threshold": 2,
        "keys": {"alice": [a0, t3], "bob": [b0]},
        "rotation": [make_root_rotation(
            "alice", a0["n"], s["thief"], 3, rk, ["r1", "r2"])],
        "revoked": [],
    }
    _ws, w_dl, _wr = rot.seal_obj(two)
    r4_t = rot.make_release(4, anchor, head, "alice", s["thief"])
    assert verify_release(r4_t, two, a_datum, w_dl) == []
    assert verify_release(r4_t, two, a_datum, k_dl) == [
        "key anchor datum differs from the stored one"]
    assert w_dl != k_dl

    # One flip repairs in the sealed quorum anchor and release package.
    assert bi.ecc.decode_bytes64_raw_len(k_seal) == k_raw
    assert bi.ecc.decode_bytes64_raw_len(bi.flip_bits(k_seal, [0])) == k_raw
    p_seal, _p_dl, p_raw = rot.seal_obj({"package": r4})
    assert bi.ecc.decode_bytes64_raw_len(bi.flip_bits(p_seal, [0])) == p_raw

    print("selftest PASS")
    print("  owner anchor with 2 of 3 signatures: releases 1 and 4 verify;")
    print("  release 4 by the old key fails")
    print("  one signer fails: 1 of 2 required; a forged second signature and")
    print("  an unknown root name are named")
    print("  one stolen root key cannot revoke or rotate")
    print("  a threshold rewrite and a two-key theft anchor pass locally and")
    print("  fail the stored key datum")
    print("  one flip repairs in the sealed quorum anchor and release package")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
