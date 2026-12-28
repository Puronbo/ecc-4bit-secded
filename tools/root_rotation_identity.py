#!/usr/bin/env python3
"""Root rotation identity: change the root set with a quorum of the old roots.

The assumed USRT-754 closes rank 1 of the idea map: in REAL-752 the root set
is fixed in the sealed key anchor. There is no way to retire a root key or
to add a new one. This tool adds root change notes:

  roots         {"r1": pub, "r2": pub, "r3": pub}   the first root set
  threshold     2                                   k of n for that set
  root_changes  [{from, old, new, threshold, signers}]
                old      the names of the active root set
                new      the next root set
                signers  {name: sig} by k of the old roots
  rotation      root note or old-key note, as in REAL-750 to REAL-752
  revoked       root note, as in REAL-751 and REAL-752

Rules:

- a root change note is valid when k of the old roots sign it, where k is
  the threshold of that old set; the `old` names must equal that set;
- the new set takes effect from its `from` release;
- a root action (recovery note, revocation, or a later root change) is
  checked against the root set that is active at its release;
- an old root that is no longer active is named, and its signature does not
  count.

  owner       old roots r1, r2, r3 (2 of 3) sign a change to s1, s2, s3 from
              release 3. A recovery note for alice from release 5 is signed
              by s1 and s2. Release 1 by alice0 verifies; release 5 by alice1
              verifies; release 5 by alice0 fails.
  one signer  a change note with r1 only fails: 1 of 2 required.
  forged      r1 signs, a forger signs as r2: bad signature named, 1 of 2.
  old names   a change note whose `old` list is edited is named; the note
              does not say which set it retires.
  stale       a recovery note from release 5 signed by r1 and r2 fails: r1
              and r2 are not active at release 5. The signatures do not
              count.
  second      a second change from release 6 must be signed by the new
              roots; r1 and r2 fail; s1 and s2 pass.
  stolen      a thief with two old roots (r1, r2) builds a full anchor with
              a change to the thief's roots and a release 5 by the thief's
              key: every local check passes; the stored key datum catches
              the rewritten anchor.
  limit       the root set and each change live in the sealed key anchor,
              and the anchor datum is the final check. A stolen quorum of
              the active root set can change the root set. A note before a
              change uses the old set. Old anchors cannot replay a later
              change, because the stored key datum names one anchor. Keys
              are 1024-bit demo keys made fresh in memory; no key is
              stored.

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
import quorum_identity as qu  # noqa: E402
import revocation_identity as rev  # noqa: E402
import rotation_identity as rot  # noqa: E402
import shape_identity as sh  # noqa: E402
import signature_identity as sig  # noqa: E402

_BITS = sig._BITS


def change_body(ch):
    return {"from": ch.get("from"), "old": ch.get("old"),
            "new": ch.get("new"), "threshold": ch.get("threshold"),
            "by": "roots"}


def make_root_change(old_names, new_keys, threshold, from_release,
                     old_keys, signers):
    """A change note signed by k of the old root set."""
    new = {name: sig.public_key(k) for name, k in new_keys.items()}
    body = {"from": from_release, "old": sorted(old_names), "new": new,
            "threshold": threshold, "by": "roots"}
    note = dict(body)
    note["signers"] = {
        name: sig.rsa_sign(bi.canonical(body), old_keys[name])
        for name in signers
    }
    return note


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


def ever_roots(keys):
    """Every root name that appears in the anchor, from any set."""
    out = set(keys.get("roots", {}))
    for ch in keys.get("root_changes", []):
        out |= set(ch.get("new") or {})
    return out


def root_state(keys, release, count=None):
    """The root set and its threshold that are active at a release."""
    roots = dict(keys.get("roots", {}))
    need = keys.get("threshold", 1)
    changes = keys.get("root_changes", [])
    if count is not None:
        changes = changes[:count]
    for ch in changes:
        if ch.get("from", 0) <= release:
            roots = dict(ch.get("new") or {})
            need = ch.get("threshold", 1)
    return roots, need


def root_signers(active, need, body, signers, label, known=None,
                 release=None):
    """Count valid root signatures against one root set."""
    problems = []
    good = 0
    for name in sorted(signers):
        if name in active:
            if sig.rsa_verify(bi.canonical(body), signers[name],
                              rev.pub_dict(active[name])):
                good += 1
            else:
                problems.append("bad root signature from %s in %s"
                                % (name, label))
        elif known is not None and name in known:
            problems.append("root %s is not active at release %s in %s"
                            % (name, release, label))
        else:
            problems.append("unknown root signer %s in %s" % (name, label))
    if good < need:
        problems.append("%s has %d of %d required root signatures"
                        % (label, good, need))
    return problems


def root_action(keys, body, signers, label, release):
    """Check a root action against the root set active at its release."""
    active, need = root_state(keys, release)
    return root_signers(active, need, body, signers, label,
                        ever_roots(keys), release)


def verify_root_changes(keys):
    """Check every change note against the set it retires."""
    problems = []
    changes = keys.get("root_changes", [])
    known = ever_roots(keys)
    for i, ch in enumerate(changes):
        label = "root change %d" % i
        frm = ch.get("from")
        if not isinstance(frm, int) or frm < 2:
            problems.append("%s has a bad release %r" % (label, frm))
            continue
        if i and frm <= changes[i - 1].get("from", 0):
            problems.append("%s has release %s after %s"
                            % (label, frm, changes[i - 1].get("from")))
        old, need = root_state(keys, frm - 1, i)
        if not old:
            problems.append("%s has no active root set" % label)
            continue
        names = sorted(ch.get("old") or [])
        if names != sorted(old):
            problems.append("%s names old roots %s, active set is %s"
                            % (label, ",".join(names),
                               ",".join(sorted(old))))
            continue
        new = ch.get("new") or {}
        nth = ch.get("threshold")
        if not new or not isinstance(nth, int) or not 1 <= nth <= len(new):
            problems.append("%s has a bad new root set" % label)
            continue
        problems.extend(root_signers(
            old, need, change_body(ch), ch.get("signers") or {},
            label, known, frm))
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
            "revocation for %s" % actor, rv.get("from")))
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
                "recovery note for %s" % actor, note.get("from")))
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
                    "more than one rotation note for %s entry %d"
                    % (actor, i))
    return problems


def verify_release(pkg, keys, anchor_datum, key_datum):
    problems = []
    if bi.sha(bi.canonical({"anchor": pkg["anchor"]})) != anchor_datum:
        problems.append("anchor datum differs from the stored one")
    if bi.sha(bi.canonical(keys)) != key_datum:
        problems.append("key anchor datum differs from the stored one")
    problems.extend(pa.verify_path(pkg["head"], pkg["anchor"]))
    problems.extend(verify_root_changes(keys))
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
    old_keys = {"r1": sig.keygen(), "r2": sig.keygen(),
                "r3": sig.keygen()}
    new_keys = {"s1": sig.keygen(), "s2": sig.keygen(),
                "s3": sig.keygen()}
    alice0 = sig.keygen()
    alice1 = sig.keygen()
    bob0 = sig.keygen()
    thief = sig.keygen()
    a0 = rot.entry_of(alice0, 1)
    a1 = rot.entry_of(alice1, 5)
    b0 = rot.entry_of(bob0, 1)
    t5 = rot.entry_of(thief, 5)
    old_pubs = {name: sig.public_key(k) for name, k in old_keys.items()}
    owner = {
        "roots": old_pubs,
        "threshold": 2,
        "root_changes": [make_root_change(
            ["r1", "r2", "r3"], new_keys, 2, 3, old_keys, ["r1", "r2"])],
        "keys": {"alice": [a0, a1], "bob": [b0]},
        "rotation": [make_root_rotation(
            "alice", a0["n"], alice1, 5, new_keys, ["s1", "s2"])],
        "revoked": [],
    }
    return {"nodes": nodes, "anchor": anchor, "head": head,
            "old_keys": old_keys, "new_keys": new_keys,
            "old_pubs": old_pubs, "alice0": alice0, "alice1": alice1,
            "thief": thief, "thief_entry": t5, "owner": owner,
            "a0": a0, "b0": b0}


def run():
    s = setup()
    anchor, head = s["anchor"], s["head"]
    owner = s["owner"]
    oldk, newk = s["old_keys"], s["new_keys"]
    alice0, alice1, thief = s["alice0"], s["alice1"], s["thief"]
    a0, b0, t5 = s["a0"], s["b0"], s["thief_entry"]
    a1 = rot.entry_of(alice1, 5)
    a_datum = bi.sha(bi.canonical({"anchor": anchor}))
    k_seal, k_dl, k_raw = rot.seal_obj(owner)
    base = {"roots": s["old_pubs"], "threshold": 2,
            "keys": {"alice": [a0], "bob": [b0]}}
    b_seal, _b_dl, b_raw = rot.seal_obj(base)
    ch = owner["root_changes"][0]
    ch_raw = bi.canonical(change_body(ch))
    print("keys: %d-bit RSA, fresh in memory on each run" % _BITS)
    print("  ledger anchor datum %s (from REAL-746)" % a_datum[:16])
    print("  base anchor (3 roots, 2 keys): %d raw, %d sealed bytes"
          % (len(b_raw), len(b_seal)))
    print("  owner anchor with a root change: %d raw, %d sealed bytes,"
          " datum %s" % (len(k_raw), len(k_seal), k_dl[:16]))
    print("    old roots r1, r2, r3 (2 of 3); new roots s1, s2, s3")
    print("    from release 3; recovery note for alice from release 5")
    print("  root change note: %d raw bytes, %d signature hex chars"
          % (len(ch_raw), sum(len(v) for v in ch["signers"].values())))
    print("  no private key is stored in any record or in this repository.")
    print("")

    r1 = rot.make_release(1, anchor, head, "alice", alice0)
    r5 = rot.make_release(5, anchor, head, "alice", alice1)
    p_seal, p_dl, p_raw = rot.seal_obj({"package": r5})
    print("release 5 package: %d raw, %d sealed bytes, datum %s"
          % (len(p_raw), len(p_seal), p_dl[:16]))
    print("")

    print("owner: release 1 by alice0 (before the root change)")
    print("  verify: %s"
          % (verify_release(r1, owner, a_datum, k_dl) or "none"))
    print("owner: release 5 by alice1 (note signed by the new roots)")
    print("  verify: %s"
          % (verify_release(r5, owner, a_datum, k_dl) or "none"))
    r5_old = rot.make_release(5, anchor, head, "alice", alice0)
    print("owner: release 5 by alice0")
    print("  verify: %s"
          % verify_release(r5_old, owner, a_datum, k_dl))
    print("")

    one = copy.deepcopy(owner)
    one["root_changes"][0] = make_root_change(
        ["r1", "r2", "r3"], newk, 2, 3, oldk, ["r1"])
    print("one signer: r1 signs the root change")
    print("  change check: %s" % verify_root_changes(one))
    print("")

    forger = sig.keygen()
    body = change_body(owner["root_changes"][0])
    bad = copy.deepcopy(owner)
    note = copy.deepcopy(owner["root_changes"][0])
    note["signers"]["r2"] = sig.rsa_sign(bi.canonical(body), forger)
    bad["root_changes"][0] = note
    print("forged signer: r1 signs, a forger signs as r2")
    print("  change check: %s" % verify_root_changes(bad))
    print("")

    edit = copy.deepcopy(owner)
    edit["root_changes"][0]["old"] = ["r1", "r2"]
    print("old names: the note says it retires r1 and r2 only")
    print("  change check: %s" % verify_root_changes(edit))
    print("")

    stale = copy.deepcopy(owner)
    stale["rotation"][0] = make_root_rotation(
        "alice", a0["n"], alice1, 5, oldk, ["r1", "r2"])
    print("stale roots: the recovery note from release 5 is signed by the"
          " old roots r1 and r2")
    print("  rotation check: %s" % verify_rotation(stale))
    print("")

    print("second change from release 6, signed by the old roots r1, r2")
    two_old = copy.deepcopy(owner)
    two_old["root_changes"].append(make_root_change(
        ["s1", "s2", "s3"], {"t1": sig.keygen()}, 1, 6, oldk,
        ["r1", "r2"]))
    print("  change check: %s" % verify_root_changes(two_old))
    print("second change from release 6, signed by the new roots s1, s2")
    two_new = copy.deepcopy(owner)
    two_new["root_changes"].append(make_root_change(
        ["s1", "s2", "s3"], {"t1": sig.keygen()}, 1, 6, newk,
        ["s1", "s2"]))
    print("  change check: %s" % (verify_root_changes(two_new) or "none"))
    print("")

    st = copy.deepcopy(owner)
    st["root_changes"] = [make_root_change(
        ["r1", "r2", "r3"], {"x1": thief}, 1, 3, oldk, ["r1", "r2"])]
    st["keys"]["alice"] = [a0, t5]
    st["rotation"] = [make_root_rotation(
        "alice", a0["n"], thief, 5, {"x1": thief}, ["x1"])]
    _ss, w_dl, _sr = rot.seal_obj(st)
    r5_t = rot.make_release(5, anchor, head, "alice", thief)
    print("stolen: a thief with r1 and r2 changes the root set to the"
          " thief's key and writes a release 5")
    print("  local check against the thief's key datum: %s"
          % (verify_release(r5_t, st, a_datum, w_dl) or "none"))
    print("  against the stored key datum: %s"
          % verify_release(r5_t, st, a_datum, k_dl))
    print("  thief key datum %s, owner key datum %s, differs: %s"
          % (w_dl[:16], k_dl[:16], w_dl != k_dl))
    print("")

    ok_k = bi.ecc.decode_bytes64_raw_len(bi.flip_bits(k_seal, [0])) == k_raw
    ok_p = bi.ecc.decode_bytes64_raw_len(bi.flip_bits(p_seal, [0])) == p_raw
    print("fault: flip one bit in the sealed owner anchor and release")
    print("  key anchor repaired: %s (%d blocks)   package repaired: %s"
          " (%d blocks)" % (ok_k, len(k_seal) // 9, ok_p,
                            len(p_seal) // 9))
    print("")
    print("a quorum of the old roots changes the root set, and a root action")
    print("counts only the roots that are active at its release. old roots")
    print("cannot sign after the change and cannot replay it. a stolen")
    print("quorum can rewrite the anchor, and only the stored key datum")
    print("names the change.")
    return 0


def selftest():
    s = setup()
    anchor, head = s["anchor"], s["head"]
    owner = s["owner"]
    oldk, newk = s["old_keys"], s["new_keys"]
    alice0, alice1 = s["alice0"], s["alice1"]
    a0, b0 = s["a0"], s["b0"]
    a_datum = bi.sha(bi.canonical({"anchor": anchor}))
    k_seal, k_dl, k_raw = rot.seal_obj(owner)
    assert verify_root_changes(owner) == [], verify_root_changes(owner)
    assert verify_revocations(owner) == []
    assert verify_rotation(owner) == [], verify_rotation(owner)

    r1 = rot.make_release(1, anchor, head, "alice", alice0)
    r5 = rot.make_release(5, anchor, head, "alice", alice1)
    r5_old = rot.make_release(5, anchor, head, "alice", alice0)
    assert verify_release(r1, owner, a_datum, k_dl) == []
    assert verify_release(r5, owner, a_datum, k_dl) == []
    assert verify_release(r5_old, owner, a_datum, k_dl) == [
        "key of alice is not active at release 5 (key from release 1)"]

    # The root set really changed at release 3.
    old3, _n3 = root_state(owner, 2)
    new3, n3 = root_state(owner, 3)
    assert sorted(old3) == ["r1", "r2", "r3"]
    assert sorted(new3) == ["s1", "s2", "s3"] and n3 == 2

    # One signer only.
    one = copy.deepcopy(owner)
    one["root_changes"][0] = make_root_change(
        ["r1", "r2", "r3"], newk, 2, 3, oldk, ["r1"])
    assert verify_root_changes(one) == [
        "root change 0 has 1 of 2 required root signatures"], \
        verify_root_changes(one)

    # A forged second signature.
    forger = sig.keygen()
    body = change_body(owner["root_changes"][0])
    bad = copy.deepcopy(owner)
    note = copy.deepcopy(owner["root_changes"][0])
    note["signers"]["r2"] = sig.rsa_sign(bi.canonical(body), forger)
    bad["root_changes"][0] = note
    assert verify_root_changes(bad) == [
        "bad root signature from r2 in root change 0",
        "root change 0 has 1 of 2 required root signatures"], \
        verify_root_changes(bad)

    # An edited old-name list is named.
    edit = copy.deepcopy(owner)
    edit["root_changes"][0]["old"] = ["r1", "r2"]
    assert verify_root_changes(edit) == [
        "root change 0 names old roots r1,r2, active set is r1,r2,r3"], \
        verify_root_changes(edit)

    # An unknown signer is named.
    unk = copy.deepcopy(owner)
    unk["root_changes"][0]["signers"] = {
        "r1": note["signers"]["r1"],
        "r9": sig.rsa_sign(bi.canonical(body), forger)}
    assert verify_root_changes(unk) == [
        "unknown root signer r9 in root change 0",
        "root change 0 has 1 of 2 required root signatures"], \
        verify_root_changes(unk)

    # A bad new set is named.
    badset = copy.deepcopy(owner)
    badset["root_changes"][0]["threshold"] = 4
    assert verify_root_changes(badset) == [
        "root change 0 has a bad new root set"]

    # Old roots cannot act after the change.
    stale = copy.deepcopy(owner)
    stale["rotation"][0] = make_root_rotation(
        "alice", a0["n"], alice1, 5, oldk, ["r1", "r2"])
    assert verify_rotation(stale) == [
        "root r1 is not active at release 5 in recovery note for alice",
        "root r2 is not active at release 5 in recovery note for alice",
        "recovery note for alice has 0 of 2 required root signatures"], \
        verify_rotation(stale)

    # A second change must use the new roots.
    two_old = copy.deepcopy(owner)
    two_old["root_changes"].append(make_root_change(
        ["s1", "s2", "s3"], {"t1": sig.keygen()}, 1, 6, oldk,
        ["r1", "r2"]))
    assert verify_root_changes(two_old) == [
        "root r1 is not active at release 6 in root change 1",
        "root r2 is not active at release 6 in root change 1",
        "root change 1 has 0 of 2 required root signatures"], \
        verify_root_changes(two_old)
    two_new = copy.deepcopy(owner)
    two_new["root_changes"].append(make_root_change(
        ["s1", "s2", "s3"], {"t1": sig.keygen()}, 1, 6, newk,
        ["s1", "s2"]))
    assert verify_root_changes(two_new) == [], verify_root_changes(two_new)
    assert sorted(root_state(two_new, 6)[0]) == ["t1"]

    # A second change with a release not after the first is named.
    back = copy.deepcopy(owner)
    back["root_changes"].append(make_root_change(
        ["s1", "s2", "s3"], {"t1": sig.keygen()}, 1, 3, newk,
        ["s1", "s2"]))
    assert "root change 1 has release 3 after 3" in \
        verify_root_changes(back), verify_root_changes(back)

    # A stolen quorum passes locally; the stored key datum catches it.
    st = copy.deepcopy(owner)
    st["root_changes"] = [make_root_change(
        ["r1", "r2", "r3"], {"x1": s["thief"]}, 1, 3, oldk, ["r1", "r2"])]
    st["keys"]["alice"] = [a0, s["thief_entry"]]
    st["rotation"] = [make_root_rotation(
        "alice", a0["n"], s["thief"], 5, {"x1": s["thief"]}, ["x1"])]
    _ss, w_dl, _sr = rot.seal_obj(st)
    r5_t = rot.make_release(5, anchor, head, "alice", s["thief"])
    assert verify_release(r5_t, st, a_datum, w_dl) == [], \
        verify_release(r5_t, st, a_datum, w_dl)
    assert verify_release(r5_t, st, a_datum, k_dl) == [
        "key anchor datum differs from the stored one"]
    assert w_dl != k_dl

    # One flip repairs in the sealed owner anchor and release package.
    assert bi.ecc.decode_bytes64_raw_len(k_seal) == k_raw
    assert bi.ecc.decode_bytes64_raw_len(bi.flip_bits(k_seal, [0])) == k_raw
    p_seal, _p_dl, p_raw = rot.seal_obj({"release": r5})
    assert bi.ecc.decode_bytes64_raw_len(bi.flip_bits(p_seal, [0])) == p_raw

    print("selftest PASS")
    print("  old roots r1, r2, r3 change the root set to s1, s2, s3 at")
    print("  release 3; release 1 and release 5 verify")
    print("  one signer fails; a forged signature, a bad old-name list, an")
    print("  unknown signer and a bad new set are named")
    print("  old roots cannot sign a note after the change; a second change")
    print("  needs the new roots; a release before the first is named")
    print("  a stolen quorum passes locally; the stored key datum catches it")
    print("  one flip repairs in the sealed owner anchor and release package")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
