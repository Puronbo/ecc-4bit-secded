#!/usr/bin/env python3
"""Revocation identity: a signed revocation list outside the key chain.

The assumed USRT-751 closes rank 1 of the idea map: in REAL-750 a rotation
note is signed by the old key. So a stolen old key can sign a rotation note
to the thief's key. This tool adds a recovery root key and a revocation list
inside the same sealed key anchor:

  roots     {"root": public key}  trusted through the stored key datum
  revoked   [{actor, key, from, by, sig}]  signed by the root key
  rotation  a note is signed by the old key, or by the root key
            {actor, old, new, from, by, sig}; by is "old" or "root"

Rules:

- a rotation note signed by the old key is refused when that old key is
  revoked at the note's from release or earlier;
- a rotation note signed by the root key is accepted for any chain; the old
  key fingerprint and the chain order are still checked;
- a release signed by a key that is revoked at its release is refused;
- a release before the revocation release still verifies with the old key.

  owner       root key signs a recovery note alice0 -> alice1 from release 3
              and revokes alice0 from release 3. Release 1 by alice0 verifies;
              release 4 by alice1 verifies; release 4 by alice0 fails.
  theft       without a revocation list, the thief's anchor (alice0 signs a
              note to the thief's key from release 3) passes every local
              check and release 4 by the thief's key verifies. This is the
              REAL-750 hole. With the revocation list the same note fails:
              the key is revoked from release 3.
  replay      change the revoked key in the note: the root signature fails.
  root swap   replace the root public key with the thief's key and sign a
              recovery note with it: local checks pass; the stored key
              datum catches it.
  limit       the root key is trusted only through the stored key datum. A
              stolen root key can revoke and rotate any actor. A release at
              or after the revocation release cannot be signed by the old
              key. Keys are 1024-bit demo keys made fresh in memory.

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
import rotation_identity as rot  # noqa: E402
import shape_identity as sh  # noqa: E402
import signature_identity as sig  # noqa: E402

_BITS = sig._BITS


def pub_dict(p):
    return {"n": int(p["n"], 16), "e": p["e"]}


def make_note(actor, old_n, new_key, from_release, old_key=None,
              root_key=None):
    """A rotation note signed by the old key or by the root key."""
    new_n = sig.public_key(new_key)["n"]
    body = rot.note_body(actor, old_n, new_n, from_release)
    note = dict(body)
    if root_key is not None:
        note["by"] = "root"
        note["sig"] = sig.rsa_sign(bi.canonical(body), root_key)
    else:
        note["by"] = "old"
        note["sig"] = sig.rsa_sign(bi.canonical(body), old_key)
    return note


def make_revocation(actor, key_n, from_release, root_key):
    body = {"actor": actor, "key": key_n, "from": from_release,
            "by": "root"}
    note = dict(body)
    note["sig"] = sig.rsa_sign(bi.canonical(body), root_key)
    return note


def revoked_from(keys, actor, key_n):
    """The earliest release at which this key is revoked, or None."""
    out = None
    for rv in keys.get("revoked", []):
        if rv.get("actor") == actor and rv.get("key") == key_n:
            if out is None or rv["from"] < out:
                out = rv["from"]
    return out


def verify_revocations(keys):
    """Check every revocation note against the root key."""
    problems = []
    root = keys.get("roots", {}).get("root")
    for rv in keys.get("revoked", []):
        actor = rv.get("actor")
        key_n = rv.get("key")
        chain = keys["keys"].get(actor, [])
        if not any(e["n"] == key_n for e in chain):
            problems.append(
                "revocation names a key not in the anchor for %s" % actor)
            continue
        if root is None:
            problems.append("revocation for %s has no root key" % actor)
            continue
        body = {"actor": actor, "key": key_n, "from": rv.get("from"),
                "by": rv.get("by")}
        if not sig.rsa_verify(bi.canonical(body), rv.get("sig", ""),
                              pub_dict(root)):
            problems.append("bad revocation signature for %s" % actor)
    return problems


def verify_rotation(keys):
    """Check key order and every rotation note. Return a problem list."""
    problems = []
    covered = {}
    root = keys.get("roots", {}).get("root")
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
            rv = revoked_from(keys, actor, old["n"])
            if rv is not None and note["from"] >= rv:
                problems.append(
                    "rotation note for %s uses a key revoked from release %s"
                    % (actor, rv))
            elif not sig.rsa_verify(bi.canonical(body), note.get("sig", ""),
                                    rot.pub(old)):
                problems.append("bad rotation signature for %s" % actor)
        elif signer == "root":
            if root is None:
                problems.append(
                    "rotation note for %s is signed by root, no root key"
                    % actor)
            elif not sig.rsa_verify(bi.canonical(body),
                                    note.get("sig", ""), pub_dict(root)):
                problems.append(
                    "bad root rotation signature for %s" % actor)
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
    """Check datums, proof, notes, active key, and the release signature."""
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
        rv = revoked_from(keys, who, valid["n"])
        if rv is not None and pkg["release"] >= rv:
            problems.append("key of %s was revoked from release %s"
                            % (who, rv))
    return problems


def setup():
    docs, nodes, info = app.build()
    anchor = sh.anchor_with_shape(nodes)
    head = pa.make_path(nodes, 6)
    root = sig.keygen()
    alice0 = sig.keygen()
    alice1 = sig.keygen()
    bob0 = sig.keygen()
    thief = sig.keygen()
    a0 = rot.entry_of(alice0, 1)
    a1 = rot.entry_of(alice1, 3)
    b0 = rot.entry_of(bob0, 1)
    t3 = rot.entry_of(thief, 3)
    rp = sig.public_key(root)

    owner = {
        "roots": {"root": rp},
        "keys": {"alice": [a0, a1], "bob": [b0]},
        "rotation": [make_note("alice", a0["n"], alice1, 3, root_key=root)],
        "revoked": [make_revocation("alice", a0["n"], 3, root)],
    }
    attack_note = make_note("alice", a0["n"], thief, 3, old_key=alice0)
    theft_open = {
        "keys": {"alice": [a0, t3], "bob": [b0]},
        "rotation": [attack_note],
    }
    theft_closed = {
        "roots": {"root": rp},
        "keys": {"alice": [a0, t3], "bob": [b0]},
        "rotation": [attack_note],
        "revoked": [make_revocation("alice", a0["n"], 3, root)],
    }
    base = {"keys": {"alice": [a0], "bob": [b0]}}
    return {"nodes": nodes, "anchor": anchor, "head": head, "root": root,
            "alice0": alice0, "alice1": alice1, "thief": thief,
            "thief_entry": t3, "owner": owner, "theft_open": theft_open,
            "theft_closed": theft_closed, "base": base}


def run():
    s = setup()
    anchor, head = s["anchor"], s["head"]
    owner, open_k, closed_k = s["owner"], s["theft_open"], s["theft_closed"]
    alice0, alice1, thief = s["alice0"], s["alice1"], s["thief"]
    a_datum = bi.sha(bi.canonical({"anchor": anchor}))
    k_seal, k_dl, k_raw = rot.seal_obj(owner)
    o_seal, o_dl, o_raw = rot.seal_obj(open_k)
    c_seal, c_dl, c_raw = rot.seal_obj(closed_k)
    b_seal, _b_dl, b_raw = rot.seal_obj(s["base"])
    rv = owner["revoked"][0]
    rv_raw = bi.canonical({"actor": rv["actor"], "key": rv["key"],
                           "from": rv["from"], "by": rv["by"]})
    print("keys: %d-bit RSA, fresh in memory on each run" % _BITS)
    print("  ledger anchor datum %s (from REAL-746)" % a_datum[:16])
    print("  base key anchor (alice 1 key, bob 1 key): %d raw, %d sealed"
          " bytes" % (len(b_raw), len(b_seal)))
    print("  owner key anchor: %d raw, %d sealed bytes, datum %s"
          % (len(k_raw), len(k_seal), k_dl[:16]))
    print("    alice keys from release 1 and 3; root key; root-signed"
          " recovery note; revocation of the first key from release 3")
    print("  revocation note: %d raw bytes, %d hex chars of signature"
          % (len(rv_raw), len(rv["sig"])))
    print("  no private key is stored in any record or in this repository.")
    print("")

    r1 = rot.make_release(1, anchor, head, "alice", alice0)
    r4 = rot.make_release(4, anchor, head, "alice", alice1)
    p_seal, p_dl, p_raw = rot.seal_obj({"package": r4})
    print("release 4 package: %d raw, %d sealed bytes, datum %s"
          % (len(p_raw), len(p_seal), p_dl[:16]))
    print("")

    # 1. Owner anchor: before and after the revocation release.
    print("owner: release 1 by alice's first key (before the revocation)")
    print("  verify: %s"
          % (verify_release(r1, owner, a_datum, k_dl) or "none"))
    print("owner: release 4 by alice's recovery key (root-signed note)")
    print("  verify: %s"
          % (verify_release(r4, owner, a_datum, k_dl) or "none"))
    r4_old = rot.make_release(4, anchor, head, "alice", alice0)
    print("owner: release 4 by alice's first key")
    print("  verify: %s"
          % verify_release(r4_old, owner, a_datum, k_dl))
    print("")

    # 2. The thief's anchor without a revocation list.
    r4_thief = rot.make_release(4, anchor, head, "alice", thief)
    print("theft, no revocation list: alice's stolen key signs a note to"
          " the thief's key from release 3")
    print("  rotation check: %s" % (verify_rotation(open_k) or "none"))
    print("  release 4 by the thief's key: %s"
          % (verify_release(r4_thief, open_k, a_datum, o_dl) or "none"))
    print("  thief key anchor %d raw, %d sealed bytes, datum %s"
          % (len(o_raw), len(o_seal), o_dl[:16]))
    print("  the stored owner key datum %s differs: %s"
          % (k_dl[:16], o_dl != k_dl))
    print("  with no revocation list the thief's anchor passes every local"
          " check.")
    print("")

    # 3. The same anchor with the revocation list.
    print("theft, with the revocation list: same note and same release")
    print("  rotation check: %s" % verify_rotation(closed_k))
    print("  release 4 by the thief's key: %s"
          % verify_release(r4_thief, closed_k, a_datum, c_dl))
    print("  closed anchor: %d raw, %d sealed bytes, datum %s"
          % (len(c_raw), len(c_seal), c_dl[:16]))
    print("")

    # 4. Replay: change the revoked key in the note.
    bad_rv = copy.deepcopy(owner)
    bad_rv["revoked"][0] = make_revocation(
        "alice", owner["keys"]["alice"][1]["n"], 3, s["root"])
    forged_sig = copy.deepcopy(owner["revoked"][0])
    forged_sig["key"] = owner["keys"]["alice"][1]["n"]
    bad_rv["revoked"][0] = forged_sig
    print("replay: point the revocation at alice's new key, keep the"
          " signature")
    print("  revocation check: %s" % verify_revocations(bad_rv))
    print("")

    # 5. Root swap: replace the root key with the thief's key.
    fake_root = sig.keygen()
    gkeys = {
        "roots": {"root": sig.public_key(fake_root)},
        "keys": {"alice": [open_k["keys"]["alice"][0],
                           open_k["keys"]["alice"][1]],
                 "bob": [open_k["keys"]["bob"][0]]},
        "rotation": [make_note(
            "alice", open_k["keys"]["alice"][0]["n"],
            thief, 3, root_key=fake_root)],
        "revoked": [],
    }
    _gs, g_dl, _gr = rot.seal_obj(gkeys)
    r4_fake = rot.make_release(4, anchor, head, "alice", thief)
    print("root swap: put the thief's key in the root slot and sign a"
          " recovery note with it")
    print("  local check against the forged key datum: %s"
          % (verify_release(r4_fake, gkeys, a_datum, g_dl) or "none"))
    print("  against the stored key datum: %s"
          % verify_release(r4_fake, gkeys, a_datum, k_dl))
    print("  forged key datum %s, stored %s, differs: %s"
          % (g_dl[:16], k_dl[:16], g_dl != k_dl))
    print("")

    # 6. Flips in the sealed owner anchor and release package.
    ok_k = bi.ecc.decode_bytes64_raw_len(bi.flip_bits(k_seal, [0])) == k_raw
    ok_p = bi.ecc.decode_bytes64_raw_len(bi.flip_bits(p_seal, [0])) == p_raw
    print("fault: flip one bit in the sealed owner key anchor and release")
    print("  key anchor repaired: %s (%d blocks)   package repaired: %s"
          " (%d blocks)" % (ok_k, len(k_seal) // 9, ok_p,
                            len(p_seal) // 9))
    print("")
    print("a revocation list signed by a recovery root key closes the hole")
    print("of REAL-750: a stolen old key cannot rotate after the revocation")
    print("release, and a release before it stays valid. the root key is")
    print("trusted through the stored key datum only; a stolen root key can")
    print("revoke and rotate any actor.")
    return 0


def selftest():
    s = setup()
    anchor, head = s["anchor"], s["head"]
    owner, open_k, closed_k = s["owner"], s["theft_open"], s["theft_closed"]
    alice0, alice1, thief = s["alice0"], s["alice1"], s["thief"]
    a_datum = bi.sha(bi.canonical({"anchor": anchor}))
    k_seal, k_dl, k_raw = rot.seal_obj(owner)
    _os, o_dl, _or = rot.seal_obj(open_k)
    _cs, c_dl, _cr = rot.seal_obj(closed_k)

    r1 = rot.make_release(1, anchor, head, "alice", alice0)
    r4 = rot.make_release(4, anchor, head, "alice", alice1)
    r4_old = rot.make_release(4, anchor, head, "alice", alice0)
    r4_thief = rot.make_release(4, anchor, head, "alice", thief)
    assert verify_release(r1, owner, a_datum, k_dl) == []
    assert verify_release(r4, owner, a_datum, k_dl) == []
    assert verify_release(r4_old, owner, a_datum, k_dl) == [
        "key of alice is not active at release 4 (key from release 1)"]
    assert verify_revocations(owner) == []
    assert verify_rotation(owner) == []

    # The REAL-750 hole: without a revocation list the theft passes.
    assert verify_rotation(open_k) == []
    assert verify_release(r4_thief, open_k, a_datum, o_dl) == []
    assert o_dl != k_dl

    # With the revocation list the same note fails.
    assert verify_release(r4_thief, closed_k, a_datum, c_dl) == [
        "rotation note for alice uses a key revoked from release 3"], \
        verify_release(r4_thief, closed_k, a_datum, c_dl)
    assert closed_k["rotation"][0]["old"] == \
        owner["keys"]["alice"][0]["n"]

    # Release 3 by the old key is at the revocation release: refused.
    r3_old = rot.make_release(3, anchor, head, "alice", alice0)
    assert verify_release(r3_old, owner, a_datum, k_dl) == [
        "key of alice is not active at release 3 (key from release 1)"]

    # Replay: a changed revoked key fails the root signature.
    bad_rv = copy.deepcopy(owner)
    forged_sig = copy.deepcopy(owner["revoked"][0])
    forged_sig["key"] = owner["keys"]["alice"][1]["n"]
    bad_rv["revoked"][0] = forged_sig
    assert verify_revocations(bad_rv) == [
        "bad revocation signature for alice"], verify_revocations(bad_rv)

    # A revocation for a key not in the chain is named.
    other = copy.deepcopy(owner)
    other["revoked"].append(make_revocation(
        "bob", s["thief_entry"]["n"], 3, s["root"]))
    assert verify_revocations(other) == [
        "revocation names a key not in the anchor for bob"]

    # An old-key note at the revocation release is refused, even if signed
    # correctly by the old key.
    old_note = make_note("alice", owner["keys"]["alice"][0]["n"],
                         alice1, 3, old_key=alice0)
    k2 = copy.deepcopy(owner)
    k2["rotation"] = [old_note]
    assert verify_rotation(k2) == [
        "rotation note for alice uses a key revoked from release 3"]

    # Root swap: a forged root passes locally; the stored datum catches it.
    fake_root = sig.keygen()
    gkeys = {
        "roots": {"root": sig.public_key(fake_root)},
        "keys": {"alice": [open_k["keys"]["alice"][0],
                           open_k["keys"]["alice"][1]],
                 "bob": [open_k["keys"]["bob"][0]]},
        "rotation": [make_note(
            "alice", open_k["keys"]["alice"][0]["n"],
            thief, 3, root_key=fake_root)],
        "revoked": [],
    }
    _gs, g_dl, _gr = rot.seal_obj(gkeys)
    r4_fake = rot.make_release(4, anchor, head, "alice", thief)
    assert verify_release(r4_fake, gkeys, a_datum, g_dl) == []
    assert verify_release(r4_fake, gkeys, a_datum, k_dl) == [
        "key anchor datum differs from the stored one"]
    assert g_dl != k_dl

    # One flip repairs in the sealed owner anchor and release package.
    assert bi.ecc.decode_bytes64_raw_len(k_seal) == k_raw
    assert bi.ecc.decode_bytes64_raw_len(bi.flip_bits(k_seal, [0])) == k_raw
    p_seal, _p_dl, p_raw = rot.seal_obj({"package": r4})
    assert bi.ecc.decode_bytes64_raw_len(bi.flip_bits(p_seal, [0])) == p_raw

    print("selftest PASS")
    print("  owner anchor: release 1 before the revocation and release 4 by")
    print("  the recovery key verify; release 4 by the old key fails")
    print("  without a revocation list the thief's anchor passes every check")
    print("  with the list the thief's note fails: key revoked from release 3")
    print("  a replayed revocation fails the root signature; a wrong actor")
    print("  is named; an old-key note at the revocation release is refused")
    print("  a forged root passes locally; the stored key datum catches it")
    print("  one flip repairs in the sealed owner anchor and release")
    print("  package")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
