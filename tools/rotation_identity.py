#!/usr/bin/env python3
"""Rotation identity: several keys per actor, with a signed validity note.

The assumed USRT-750 closes rank 1 of the idea map: in REAL-748 one public
key per actor sits in the key anchor. A key can be retired only by replacing
the whole key anchor. This tool gives each actor a chain of keys:

  keys      for each actor, a list of entries {n, e, from}
            an entry is active from its release number up to the release
            number of the next entry (the last entry has no end)
  rotation  one note per new entry: {actor, old, new, from, sig}
            the note is signed by the OLD key over {actor, old, new, from}

A release package is the REAL-748 package plus a release number:

  package = {release, anchor, head, by, sig}

  sig is the RSA signature over canonical({release, anchor, head, by})
  the verifier checks the signature against the key that is active for
  `by` at `release`.

  old release  release 1 signed by alice's first key verifies. It still
               verifies after the rotation.
  new release  release 4 signed by alice's new key (active from release 3)
               verifies.
  retired      release 4 signed by alice's first key fails: the key is not
               active at release 4. A release 2 signed by the new key also
               fails (not active before release 3).
  forged note  add a key entry for alice with a note signed by a forger's
               key: bad rotation signature for alice. A release signed by
               the forged key fails the same check.
  replay note  move alice's note to bob's chain: the signed bytes name the
               actor, so the note fails under bob's key.
  range edit   change the new key's from release from 3 to 5: the note and
               the key disagree; the stored key datum also differs.
  forged root  replace alice's first key with a forger's key and sign the
               note with the forger's key: every local check passes; only
               the stored key anchor datum catches it.
  limit        the first key in each chain is trusted only through the
               stored key datum. A stolen key can sign a rotation note and
               hand authority to a new key. The keys are 1024-bit demo keys
               made fresh in memory; no key is stored.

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
import shape_identity as sh  # noqa: E402
import signature_identity as sig  # noqa: E402

_BITS = sig._BITS


def seal_obj(obj):
    raw = bi.canonical(obj)
    return bi.ecc.encode_bytes64_raw_len(raw), bi.sha(raw), raw


def pub(entry):
    """A public key dict for rsa_verify from a chain entry."""
    return {"n": int(entry["n"], 16), "e": entry["e"]}


def entry_of(key, from_release):
    p = sig.public_key(key)
    return {"n": p["n"], "e": p["e"], "from": from_release}


def note_body(actor, old_n, new_n, from_release):
    return {"actor": actor, "old": old_n, "new": new_n,
            "from": from_release}


def make_note(actor, old_key, new_key, from_release):
    old_pub = sig.public_key(old_key)
    new_pub = sig.public_key(new_key)
    body = note_body(actor, old_pub["n"], new_pub["n"], from_release)
    note = dict(body)
    note["sig"] = sig.rsa_sign(bi.canonical(body), old_key)
    return note


def release_bytes(pkg):
    return bi.canonical({
        "release": pkg["release"],
        "anchor": pkg["anchor"],
        "head": pkg["head"],
        "by": pkg["by"],
    })


def make_release(release, anchor, head, actor, key):
    pkg = {"release": release, "anchor": copy.deepcopy(anchor),
           "head": copy.deepcopy(head), "by": actor}
    pkg["sig"] = sig.rsa_sign(release_bytes(pkg), key)
    return pkg


def active_entry(keys, actor, release):
    """The key entry active for actor at release, or None."""
    valid = None
    for e in keys["keys"].get(actor, []):
        if e["from"] <= release:
            valid = e
    return valid


def verify_rotation(keys):
    """Check key order and every rotation note. Return a problem list."""
    problems = []
    covered = set()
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
        body = note_body(actor, note["old"], note["new"], note["from"])
        if not sig.rsa_verify(bi.canonical(body), note.get("sig", ""),
                              pub(old)):
            problems.append("bad rotation signature for %s" % actor)
        covered.add((actor, new["n"]))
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
            if (actor, chain[i]["n"]) not in covered:
                problems.append(
                    "no rotation note for %s entry %d" % (actor, i))
    return problems


def verify_release(pkg, keys, anchor_datum, key_datum):
    """Check datums, proof, rotation notes, and the active key signature."""
    problems = []
    if bi.sha(bi.canonical({"anchor": pkg["anchor"]})) != anchor_datum:
        problems.append("anchor datum differs from the stored one")
    if bi.sha(bi.canonical(keys)) != key_datum:
        problems.append("key anchor datum differs from the stored one")
    problems.extend(pa.verify_path(pkg["head"], pkg["anchor"]))
    problems.extend(verify_rotation(keys))
    who = pkg.get("by")
    chain = keys["keys"].get(who, [])
    if not chain:
        problems.append("no public key for %s" % who)
        return problems
    valid = active_entry(keys, who, pkg["release"])
    if valid is None:
        problems.append("no key for %s at release %s"
                        % (who, pkg["release"]))
        return problems
    raw = release_bytes(pkg)
    if not sig.rsa_verify(raw, pkg.get("sig", ""), pub(valid)):
        other = None
        for e in chain:
            if e is not valid and sig.rsa_verify(raw, pkg.get("sig", ""),
                                                 pub(e)):
                other = e
                break
        if other is not None:
            problems.append(
                "key of %s is not active at release %s (key from release %s)"
                % (who, pkg["release"], other["from"]))
        else:
            problems.append("bad signature for %s" % who)
    return problems


def setup():
    docs, nodes, info = app.build()
    anchor = sh.anchor_with_shape(nodes)
    head = pa.make_path(nodes, 6)
    alice0 = sig.keygen()
    alice1 = sig.keygen()
    bob0 = sig.keygen()
    base_keys = {"keys": {
        "alice": [entry_of(alice0, 1)],
        "bob": [entry_of(bob0, 1)],
    }, "rotation": []}
    alice2 = entry_of(alice1, 3)
    keys = {"keys": {
        "alice": [entry_of(alice0, 1), alice2],
        "bob": [entry_of(bob0, 1)],
    }, "rotation": [make_note("alice", alice0, alice1, 3)]}
    return {"nodes": nodes, "anchor": anchor, "head": head,
            "alice0": alice0, "alice1": alice1, "bob0": bob0,
            "base_keys": base_keys, "keys": keys}


def run():
    s = setup()
    anchor, head = s["anchor"], s["head"]
    keys, base = s["keys"], s["base_keys"]
    alice0, alice1, bob0 = s["alice0"], s["alice1"], s["bob0"]
    a_datum = bi.sha(bi.canonical({"anchor": anchor}))
    k_seal, k_dl, k_raw = seal_obj(keys)
    b_seal, b_dl, b_raw = seal_obj(base)
    note = keys["rotation"][0]
    note_raw = bi.canonical(note_multiset(note))
    print("keys: %d-bit RSA, fresh in memory on each run" % _BITS)
    print("  ledger anchor datum %s (from REAL-746)" % a_datum[:16])
    print("  base key anchor (alice 1 key, bob 1 key): %d raw, %d sealed"
          " bytes" % (len(b_raw), len(b_seal)))
    print("  key anchor with rotation: %d raw, %d sealed bytes, datum %s"
          % (len(k_raw), len(k_seal), k_dl[:16]))
    print("  rotation note: %d raw bytes, %d hex chars of signature"
          % (len(note_raw), len(note["sig"])))
    print("  alice chain: releases 1 and 3 (2 keys); bob chain: release 1")
    print("  no private key is stored in any record or in this repository.")
    print("")

    r1 = make_release(1, anchor, head, "alice", alice0)
    r4 = make_release(4, anchor, head, "alice", alice1)
    p_seal, p_dl, p_raw = seal_obj({"package": r4})
    print("releases: package = {release, anchor, head, by, sig}")
    print("  release 4 package: %d raw, %d sealed bytes, datum %s"
          % (len(p_raw), len(p_seal), p_dl[:16]))
    print("")

    # 1. Old release, new release, retired key, future key.
    print("old release: release 1 by alice's first key")
    print("  verify: %s"
          % (verify_release(r1, keys, a_datum, k_dl) or "none"))
    print("new release: release 4 by alice's new key (active from 3)")
    print("  verify: %s"
          % (verify_release(r4, keys, a_datum, k_dl) or "none"))
    r4_old = make_release(4, anchor, head, "alice", alice0)
    print("retired: release 4 by alice's first key")
    print("  verify: %s"
          % verify_release(r4_old, keys, a_datum, k_dl))
    r2_new = make_release(2, anchor, head, "alice", alice1)
    print("future: release 2 by alice's new key (starts at 3)")
    print("  verify: %s"
          % verify_release(r2_new, keys, a_datum, k_dl))
    print("  the old release 1 still verifies after the rotation: %s"
          % (verify_release(r1, keys, a_datum, k_dl) == []))
    print("")

    # 2. Forged rotation note: a forger adds a key for alice.
    forger = sig.keygen()
    fkeys = copy.deepcopy(keys)
    f_pub = sig.public_key(forger)
    fkeys["keys"]["alice"].append(
        {"n": f_pub["n"], "e": f_pub["e"], "from": 5})
    forged_note = note_body("alice", keys["keys"]["alice"][1]["n"],
                            f_pub["n"], 5)
    fnote = dict(forged_note)
    fnote["sig"] = sig.rsa_sign(bi.canonical(forged_note), forger)
    fkeys["rotation"].append(fnote)
    r5_f = make_release(5, anchor, head, "alice", forger)
    _fs, f_dl, _fr = seal_obj(fkeys)
    print("forged note: add an alice key from release 5, note signed by"
          " a forger key")
    print("  rotation check: %s" % verify_rotation(fkeys))
    print("  release 5 by the forged key: %s"
          % verify_release(r5_f, fkeys, a_datum, f_dl))
    print("  forged key datum %s, stored key datum %s, differs: %s"
          % (f_dl[:16], k_dl[:16], f_dl != k_dl))
    print("")

    # 3. Replay the note to bob.
    bkeys = copy.deepcopy(keys)
    b_pub = sig.public_key(bob0)
    n_pub = sig.public_key(alice1)
    bkeys["keys"]["bob"].append(
        {"n": n_pub["n"], "e": n_pub["e"], "from": 3})
    moved = copy.deepcopy(note)
    moved["actor"] = "bob"
    moved["old"] = b_pub["n"]
    bkeys["rotation"] = [note, moved]
    print("replay note: fit alice's rotation note into bob's chain")
    print("  set actor bob and old bob's key %s; keep alice's signature"
          % b_pub["n"][:8])
    print("  rotation check: %s" % verify_rotation(bkeys))
    print("")

    # 4. Edit the validity range in the key anchor.
    ekeys = copy.deepcopy(keys)
    ekeys["keys"]["alice"][1]["from"] = 5
    _es, e_dl, _er = seal_obj(ekeys)
    print("range edit: change the new alice key's from release 3 to 5")
    print("  rotation check: %s" % verify_rotation(ekeys))
    print("  release 4 by alice's new key: %s"
          % verify_release(r4, ekeys, a_datum, e_dl))
    print("  edited key datum %s, stored %s, differs: %s"
          % (e_dl[:16], k_dl[:16], e_dl != k_dl))
    print("")

    # 5. Forged root: replace alice's first key with the forger's key.
    gkeys = {"keys": {
        "alice": [entry_of(forger, 1), entry_of(alice1, 3)],
        "bob": [entry_of(bob0, 1)],
    }, "rotation": [make_note("alice", forger, alice1, 3)]}
    _gs, g_dl, _gr = seal_obj(gkeys)
    g_r4 = make_release(4, anchor, head, "alice", alice1)
    print("forged root: replace alice's first key with the forger's key")
    print("  local check against the forged key datum: %s"
          % (verify_release(g_r4, gkeys, a_datum, g_dl) or "none"))
    print("  against the stored key datum: %s"
          % verify_release(g_r4, gkeys, a_datum, k_dl))
    print("  forged key datum %s, stored %s, differs: %s"
          % (g_dl[:16], k_dl[:16], g_dl != k_dl))
    print("")

    # 6. Flips in the sealed key anchor and in the sealed release package.
    ok_k = bi.ecc.decode_bytes64_raw_len(bi.flip_bits(k_seal, [0])) == k_raw
    ok_p = bi.ecc.decode_bytes64_raw_len(bi.flip_bits(p_seal, [0])) == p_raw
    print("fault: flip one bit in the sealed key anchor and the release")
    print("  key anchor repaired: %s (%d blocks)   package repaired: %s"
          " (%d blocks)" % (ok_k, len(k_seal) // 9, ok_p,
                            len(p_seal) // 9))
    print("")
    print("a release names the release number and the key that is active")
    print("for the actor at that release. an old release keeps its old key;")
    print("a retired key cannot sign a later release. the first key of each")
    print("chain is trusted through the stored key datum only. a stolen key")
    print("can sign a rotation note. the demo keys live in memory only.")
    return 0


def note_multiset(note):
    """The note body without its signature (for the size print)."""
    return {"actor": note["actor"], "old": note["old"],
            "new": note["new"], "from": note["from"]}


def selftest():
    s = setup()
    anchor, head = s["anchor"], s["head"]
    keys, base = s["keys"], s["base_keys"]
    alice0, alice1 = s["alice0"], s["alice1"]
    a_datum = bi.sha(bi.canonical({"anchor": anchor}))
    k_seal, k_dl, k_raw = seal_obj(keys)
    _bs, b_dl, _br = seal_obj(base)
    assert k_dl != b_dl
    assert verify_rotation(keys) == []
    assert verify_rotation(base) == []

    r1 = make_release(1, anchor, head, "alice", alice0)
    r4 = make_release(4, anchor, head, "alice", alice1)
    assert verify_release(r1, keys, a_datum, k_dl) == []
    assert verify_release(r4, keys, a_datum, k_dl) == []
    r4_old = make_release(4, anchor, head, "alice", alice0)
    assert verify_release(r4_old, keys, a_datum, k_dl) == [
        "key of alice is not active at release 4 (key from release 1)"]
    r2_new = make_release(2, anchor, head, "alice", alice1)
    assert verify_release(r2_new, keys, a_datum, k_dl) == [
        "key of alice is not active at release 2 (key from release 3)"]
    assert active_entry(keys, "alice", 1)["from"] == 1
    assert active_entry(keys, "alice", 2)["from"] == 1
    assert active_entry(keys, "alice", 3)["from"] == 3
    assert active_entry(keys, "bob", 99)["from"] == 1

    # A forged rotation note fails under the old key.
    forger = sig.keygen()
    fkeys = copy.deepcopy(keys)
    f_pub = sig.public_key(forger)
    fkeys["keys"]["alice"].append(
        {"n": f_pub["n"], "e": f_pub["e"], "from": 5})
    forged_note = note_body("alice", keys["keys"]["alice"][1]["n"],
                            f_pub["n"], 5)
    fnote = dict(forged_note)
    fnote["sig"] = sig.rsa_sign(bi.canonical(forged_note), forger)
    fkeys["rotation"].append(fnote)
    assert verify_rotation(fkeys) == [
        "bad rotation signature for alice"], verify_rotation(fkeys)
    _fs, f_dl, _fr = seal_obj(fkeys)
    r5_f = make_release(5, anchor, head, "alice", forger)
    probs = verify_release(r5_f, fkeys, a_datum, f_dl)
    assert probs == ["bad rotation signature for alice"], probs

    # A replayed note fails because the actor is in the signed bytes.
    bkeys = copy.deepcopy(keys)
    n_pub = sig.public_key(alice1)
    b_pub = sig.public_key(s["bob0"])
    bkeys["keys"]["bob"].append(
        {"n": n_pub["n"], "e": n_pub["e"], "from": 3})
    moved = copy.deepcopy(keys["rotation"][0])
    moved["actor"] = "bob"
    moved["old"] = b_pub["n"]
    bkeys["rotation"] = [keys["rotation"][0], moved]
    assert verify_rotation(bkeys) == [
        "bad rotation signature for bob"], verify_rotation(bkeys)

    # A range edit makes the note and the key disagree.
    ekeys = copy.deepcopy(keys)
    ekeys["keys"]["alice"][1]["from"] = 5
    assert verify_rotation(ekeys) == [
        "rotation note for alice says release 3, key says 5"]
    _es, e_dl, _er = seal_obj(ekeys)
    assert e_dl != k_dl
    probs = verify_release(r4, ekeys, a_datum, e_dl)
    assert probs == [
        "rotation note for alice says release 3, key says 5",
        "key of alice is not active at release 4 (key from release 5)"
    ], probs

    # A forged root passes locally; the stored key datum catches it.
    gkeys = {"keys": {
        "alice": [entry_of(forger, 1), entry_of(alice1, 3)],
        "bob": [entry_of(s["bob0"], 1)],
    }, "rotation": [make_note("alice", forger, alice1, 3)]}
    assert verify_rotation(gkeys) == []
    _gs, g_dl, _gr = seal_obj(gkeys)
    g_r4 = make_release(4, anchor, head, "alice", alice1)
    assert verify_release(g_r4, gkeys, a_datum, g_dl) == []
    assert verify_release(g_r4, gkeys, a_datum, k_dl) == [
        "key anchor datum differs from the stored one"]
    assert g_dl != k_dl

    # One flip repairs in the sealed key anchor and release package.
    assert bi.ecc.decode_bytes64_raw_len(k_seal) == k_raw
    assert bi.ecc.decode_bytes64_raw_len(bi.flip_bits(k_seal, [0])) == k_raw
    p_seal, _p_dl, p_raw = seal_obj({"package": r4})
    assert bi.ecc.decode_bytes64_raw_len(bi.flip_bits(p_seal, [0])) == p_raw
    assert len(k_raw) > len(bi.canonical(base))

    print("selftest PASS")
    print("  alice's first key signs release 1; her new key signs release 4")
    print("  the old release still verifies; the retired key and the future")
    print("  key are refused at the wrong release")
    print("  a forged note, a replayed note, and a range edit fail the")
    print("  rotation check; the stored key datum catches a rebuilt anchor")
    print("  a forged root passes locally; the stored key datum catches it")
    print("  one flip repairs in the sealed key anchor and release package")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
