#!/usr/bin/env python3
"""Rotation walk: verify a full key rotation chain end to end.

The assumed USRT-REAL-769 glues the rotation (REAL-750) and revocation
(REAL-751) work into one pass. Given a key anchor and a list of releases,
it walks them in order: for each release it finds the active key, verifies
the release signature, and checks the rotation and revocation notes that
apply up to that release. One pass, one result.

  anchor     the sealed key anchor (keys, rotation, revocation, roots)
  releases   a list of release packages in release order
  walk       for each release: active key, signature, notes, revocations
  result     per-release pass or fail, plus one overall result
  limit      the first key of each chain is trusted through the stored
            key datum only

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import copy
import hashlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import branching_identity as bi  # noqa: E402
import revocation_identity as rev  # noqa: E402
import rotation_identity as rot  # noqa: E402
import signature_identity as sig  # noqa: E402


def sha(data):
    return hashlib.sha256(data).hexdigest()


def seal_obj(obj):
    return rot.seal_obj(obj)


def walk(releases, keys, anchor_datum, key_datum):
    """Walk releases in order. Return list of (release, problems)."""
    out = []
    for pkg in releases:
        probs = rev.verify_release(pkg, keys, anchor_datum, key_datum)
        out.append((pkg["release"], probs))
    return out


def run():
    s = rev.setup()
    anchor, head = s["anchor"], s["head"]
    owner = s["owner"]
    alice0, alice1 = s["alice0"], s["alice1"]
    a_datum = bi.sha(bi.canonical({"anchor": anchor}))
    k_seal, k_dl, k_raw = rot.seal_obj(owner)

    # Build releases 1..4.
    r1 = rot.make_release(1, anchor, head, "alice", alice0)
    r2 = rot.make_release(2, anchor, head, "alice", alice0)
    r3 = rot.make_release(3, anchor, head, "alice", alice1)
    r4 = rot.make_release(4, anchor, head, "alice", alice1)
    releases = [r1, r2, r3, r4]

    print("rotation walk: %d releases, %d-bit keys"
          % (len(releases), sig._BITS))
    print("  key anchor datum %s" % k_dl[:16])
    print("  ledger anchor datum %s" % a_datum[:16])
    print("")

    # 1. Walk the clean chain.
    results = walk(releases, owner, a_datum, k_dl)
    print("clean chain: walk releases 1..4")
    all_ok = True
    for rel, probs in results:
        status = "PASS" if not probs else "FAIL"
        if probs:
            all_ok = False
        print("  release %d: %s %s" % (rel, status,
              "" if not probs else probs))
    print("  overall: %s" % ("PASS" if all_ok else "FAIL"))
    print("")

    # 2. A revoked-key release in the middle.
    r3_old = rot.make_release(3, anchor, head, "alice", alice0)
    bad_releases = [r1, r2, r3_old, r4]
    bad_results = walk(bad_releases, owner, a_datum, k_dl)
    print("revoked key used at release 3:")
    for rel, probs in bad_results:
        print("  release %d: %s" % (rel, "PASS" if not probs else probs))
    print("")

    # 3. A forged root anchor.
    fake_root = sig.keygen()
    gkeys = {
        "roots": {"root": sig.public_key(fake_root)},
        "keys": {"alice": [s["theft_open"]["keys"]["alice"][0],
                           s["theft_open"]["keys"]["alice"][1]],
                 "bob": [s["theft_open"]["keys"]["bob"][0]]},
        "rotation": [rev.make_note(
            "alice", s["theft_open"]["keys"]["alice"][0]["n"],
            s["thief"], 3, root_key=fake_root)],
        "revoked": [],
    }
    _gs, g_dl, _gr = rot.seal_obj(gkeys)
    thief_releases = [rot.make_release(4, anchor, head, "alice", s["thief"])]
    forged_results = walk(thief_releases, gkeys, a_datum, g_dl)
    print("forged root anchor:")
    for rel, probs in forged_results:
        print("  release %d: %s" % (rel, "PASS" if not probs else probs))
    print("  against stored key datum:")
    stored_results = walk(thief_releases, gkeys, a_datum, k_dl)
    for rel, probs in stored_results:
        print("  release %d: %s" % (rel, probs))
    print("")
    print("one walk covers the whole chain. a revoked key or a forged root")
    print("shows up as a failing release.")
    return 0


def selftest():
    s = rev.setup()
    anchor, head = s["anchor"], s["head"]
    owner = s["owner"]
    alice0, alice1 = s["alice0"], s["alice1"]
    a_datum = bi.sha(bi.canonical({"anchor": anchor}))
    k_seal, k_dl, k_raw = rot.seal_obj(owner)

    r1 = rot.make_release(1, anchor, head, "alice", alice0)
    r2 = rot.make_release(2, anchor, head, "alice", alice0)
    r3 = rot.make_release(3, anchor, head, "alice", alice1)
    r4 = rot.make_release(4, anchor, head, "alice", alice1)
    releases = [r1, r2, r3, r4]

    results = walk(releases, owner, a_datum, k_dl)
    assert all(probs == [] for _, probs in results)
    assert [r for r, _ in results] == [1, 2, 3, 4]

    # A revoked-key release fails.
    r3_old = rot.make_release(3, anchor, head, "alice", alice0)
    bad = walk([r1, r2, r3_old, r4], owner, a_datum, k_dl)
    assert bad[2][1] != []

    # Forged root passes locally, fails against stored datum.
    fake_root = sig.keygen()
    gkeys = {
        "roots": {"root": sig.public_key(fake_root)},
        "keys": {"alice": [s["theft_open"]["keys"]["alice"][0],
                           s["theft_open"]["keys"]["alice"][1]],
                 "bob": [s["theft_open"]["keys"]["bob"][0]]},
        "rotation": [rev.make_note(
            "alice", s["theft_open"]["keys"]["alice"][0]["n"],
            s["thief"], 3, root_key=fake_root)],
        "revoked": [],
    }
    _gs, g_dl, _gr = rot.seal_obj(gkeys)
    thief_rel = [rot.make_release(4, anchor, head, "alice", s["thief"])]
    local = walk(thief_rel, gkeys, a_datum, g_dl)
    stored = walk(thief_rel, gkeys, a_datum, k_dl)
    assert all(p == [] for _, p in local)
    assert all(p != [] for _, p in stored)

    # One flip repairs in the sealed key anchor.
    assert bi.ecc.decode_bytes64_raw_len(k_seal) == k_raw
    assert bi.ecc.decode_bytes64_raw_len(
        bi.flip_bits(k_seal, [0])) == k_raw

    print("selftest PASS")
    print("  releases 1..4 all pass the walk")
    print("  a revoked-key release fails")
    print("  a forged root passes locally, fails against stored datum")
    print("  one flip repairs in the sealed key anchor")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
