#!/usr/bin/env python3
"""Signature identity: a signature proves the key, not the person.

The assumed USRT-REAL-740 continues the actor question (REAL-732) and follows
the idea map (rank 1). REAL-732 showed that a `by` field and an allow list
check the name in the record, not the hand that wrote it. This tool adds a
demo signature over a resolve node, with the public keys in the outside
anchor:

  valid      alice signs her decision with her private key. The record hash
             and the signature both check against the public key in the
             anchor.
  rename     bob signs a record that says `by = alice`. The signature is
             bob's, so it fails under alice's key.
  edit       change the choice after signing. The record hash still checks;
             the signature fails, because the signed bytes changed.
  replay     copy alice's signature to another decision. The signed bytes
             differ, so it fails.
  anchor     a forger who can replace a public key in the anchor signs as
             bob and passes every check. Only the stored anchor datum
             catches it.
  limit      a key proves possession of the private key. It does not prove
             that the person is alice, and a stolen key still signs. The
             allow list stays a separate policy check.

The demo uses 1024-bit RSA keys made fresh in memory on each run. No private
key is stored in this repository or in any record. 1024-bit RSA is not a safe
key size for real use; it keeps the pure-Python demo fast. The algorithms are
standard RSA (PKCS#1 v1.5 with SHA-256), written here with the Python
standard library only.

Commands:
  run       run the six cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import copy
import hashlib
import math
import os
import secrets
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import authority_identity as ai  # noqa: E402
import branching_identity as bi  # noqa: E402
import lineage_identity as li  # noqa: E402

_BITS = 1024
_E = 65537
_DIGEST_INFO = bytes.fromhex("3031300d060960864801650304020105000420")


def _probable_prime(n, rng, rounds=24):
    if n < 2:
        return False
    for p in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
        if n % p == 0:
            return n == p
    d = n - 1
    s = 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for _ in range(rounds):
        a = rng.randrange(2, n - 1)
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(s - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                break
        else:
            return False
    return True


def _prime(bits, rng):
    while True:
        n = rng.getrandbits(bits) | (1 << (bits - 1)) | 1
        if _probable_prime(n, rng):
            return n


def keygen(bits=_BITS, rng=None):
    """Make an RSA key pair in memory. Return n, e, d."""
    rng = rng or secrets.SystemRandom()
    while True:
        p = _prime(bits // 2, rng)
        q = _prime(bits // 2, rng)
        if p == q:
            continue
        n = p * q
        if n.bit_length() != bits:
            continue
        phi = (p - 1) * (q - 1)
        if math.gcd(_E, phi) != 1:
            continue
        return {"n": n, "e": _E, "d": pow(_E, -1, phi)}


def public_key(key):
    return {"e": key["e"], "n": "%x" % key["n"]}


def _emsa(msg, k):
    digest = _DIGEST_INFO + hashlib.sha256(msg).digest()
    if k < len(digest) + 11:
        raise ValueError("modulus too small")
    return b"\x00\x01" + b"\xff" * (k - len(digest) - 3) + b"\x00" + digest


def rsa_sign(msg, key):
    k = (key["n"].bit_length() + 7) // 8
    s = pow(int.from_bytes(_emsa(msg, k), "big"), key["d"], key["n"])
    return s.to_bytes(k, "big").hex()


def rsa_verify(msg, sig_hex, pub):
    k = (pub["n"].bit_length() + 7) // 8
    if not isinstance(sig_hex, str) or len(sig_hex) != 2 * k:
        return False
    try:
        s = int(sig_hex, 16)
    except ValueError:
        return False
    if s >= pub["n"]:
        return False
    m = pow(s, pub["e"], pub["n"]).to_bytes(k, "big")
    return m == _emsa(msg, k)


def payload(node):
    """The signed bytes: every stored field except the signature itself."""
    return bi.canonical({
        "id": node["id"],
        "kind": node["kind"],
        "parent_datums": node["parent_datums"],
        "record": node["record"],
        "choice": node.get("choice"),
        "basis": node.get("basis"),
    })


def sign_decision(node, actor, key):
    out = ai.with_actor(node, actor)
    out["sig"] = rsa_sign(payload(out), key)
    return out


def verify_decision(node, pubkeys):
    """Check the record hash and the signature against the public keys."""
    who = node.get("record", {}).get("by")
    if not who:
        return ["no actor at %s" % node["id"]]
    if who not in pubkeys:
        return ["no public key for %s" % who]
    sig = node.get("sig")
    if not sig:
        return ["no signature at %s" % node["id"]]
    pub = dict(pubkeys[who])
    pub["n"] = int(pub["n"], 16)
    problems = []
    if not rsa_verify(payload(node), sig, pub):
        problems.append("bad signature at %s for %s" % (node["id"], who))
    if bi.sha(bi.canonical(node["record"])) != node["datum"]:
        problems.append("record hash mismatch at %s" % node["id"])
    return problems


def make_anchor(pubkeys):
    return {"keys": {name: dict(pub) for name, pub in pubkeys.items()}}


def seal_obj(obj):
    raw = bi.canonical(obj)
    return bi.ecc.encode_bytes64_raw_len(raw), bi.sha(raw), raw


def seal_tree(nodes):
    raw = bi.canonical({"nodes": nodes})
    return bi.ecc.encode_bytes64_raw_len(raw), bi.sha(raw), raw


def build_keys():
    alice = keygen()
    bob = keygen()
    return alice, bob


def run():
    alice, bob = build_keys()
    pubs = {"alice": public_key(alice), "bob": public_key(bob)}
    anchor = make_anchor(pubs)
    a_seal, a_dl, a_raw = seal_obj(anchor)
    print("keys: %d-bit RSA, fresh in memory on each run" % _BITS)
    print("  alice public n: %d hex chars   bob public n: %d hex chars"
          % (len(pubs["alice"]["n"]), len(pubs["bob"]["n"])))
    print("  anchor with two public keys: %d raw bytes, %d sealed, %d blocks,"
          " datum %s" % (len(a_raw), len(a_seal), len(a_seal) // 9,
                         a_dl[:16]))
    print("  no private key is stored in the record or in this repository.")
    print("")

    base, plain_a, plain_b, ra0, rb0, (d0, da, db) = ai.build()
    ra = sign_decision(plain_a, "alice", alice)
    rb = sign_decision(plain_b, "bob", bob)
    print("signature: %d bytes, %d hex chars; signed node adds %d raw bytes"
          % (len(ra["sig"]) // 2, len(ra["sig"]),
             len(bi.canonical(ra)) - len(bi.canonical(ra0))))
    tree = base + [ra]
    t_seal, t_dl, t_raw = seal_tree(tree)
    t0_seal, t0_dl, t0_raw = seal_tree(base + [ra0])
    print("  tree with the signed decision: %d nodes, %d raw, %d sealed,"
          " datum %s" % (len(tree), len(t_raw), len(t_seal), t_dl[:16]))
    print("  without the signature: %d raw, %d sealed"
          % (len(t0_raw), len(t0_seal)))
    print("  node checks: %s   signature check: %s"
          % (li.verify_nodes(tree) or "none",
             verify_decision(ra, pubs) or "none"))
    print("")

    # 1. Bob signs a record that names alice.
    claim_a = ai.with_actor(plain_a, "alice")
    claim_a["sig"] = rsa_sign(payload(claim_a), bob)
    ok_bob = rsa_verify(payload(claim_a), claim_a["sig"],
                        dict(pubs["bob"], n=bob["n"]))
    print("rename: bob signs a record that says by = alice")
    print("  verify under alice's key: %s" % verify_decision(claim_a, pubs))
    print("  the same signature under bob's key is valid: %s" % ok_bob)
    print("  the signature names the key, not the name in the record.")
    print("")

    # 2. Edit the choice after signing.
    edited = copy.deepcopy(ra)
    edited["choice"] = {"c": "charlie-4"}
    print("edit: change the choice after signing")
    print("  record hash still matches: %s"
          % (bi.sha(bi.canonical(edited["record"])) == edited["datum"]))
    print("  problems: %s" % verify_decision(edited, pubs))
    print("")

    # 3. Replay alice's signature on another node.
    replay = copy.deepcopy(rb)
    replay["sig"] = ra["sig"]
    print("replay: copy alice's signature to bob's decision")
    print("  problems: %s" % verify_decision(replay, pubs))
    print("")

    # 4. Unknown actor; a third key claims to be alice.
    carol = keygen()
    unknown = sign_decision(plain_a, "carol", carol)
    print("no key: carol is not in the anchor")
    print("  problems: %s" % verify_decision(unknown, pubs))
    print("")

    # 5. The allow list is a separate policy check.
    print("policy: bob's signed decision against the alice-only allow list")
    print("  signature check: %s" % (verify_decision(rb, pubs) or "none"))
    print("  allow list %s: %s"
          % (sorted(ai.ALLOWED), ai.allowed(rb, ai.ALLOWED)))
    print("")

    # 6. Forge the anchor: swap bob's key, then sign as bob.
    forger = keygen()
    forged_pubs = {"alice": pubs["alice"], "bob": public_key(forger)}
    forged_anchor = make_anchor(forged_pubs)
    f_seal, f_dl, f_raw = seal_obj(forged_anchor)
    forged_rb = copy.deepcopy(rb)
    forged_rb["sig"] = rsa_sign(payload(forged_rb), forger)
    print("anchor: replace bob's public key with the forger's key")
    print("  signature check under the forged anchor: %s"
          % (verify_decision(forged_rb, forged_pubs) or "none"))
    print("  stored anchor datum %s, forged anchor datum %s"
          % (a_dl[:16], f_dl[:16]))
    print("  only the stored anchor datum catches it: %s" % (a_dl != f_dl))
    print("")

    # 7. A flip in the sealed signed tree and in the sealed anchor.
    ok = bi.ecc.decode_bytes64_raw_len(bi.flip_bits(t_seal, [0])) == t_raw
    ok_a = bi.ecc.decode_bytes64_raw_len(bi.flip_bits(a_seal, [0])) == a_raw
    print("fault: flip one bit in the sealed signed tree and in the anchor")
    print("  tree repaired: %s (%d blocks)   anchor repaired: %s (%d blocks)"
          % (ok, len(t_seal) // 9, ok_a, len(a_seal) // 9))
    print("")
    print("a signature proves who holds the private key.")
    print("it does not prove that the person is alice, and a stolen key still")
    print("signs. the allow list is policy, not proof. the anchor's stored")
    print("datum is still the final check against a rewritten public key.")
    print("the demo keys live in memory only and use %d bits; real use needs"
          % _BITS)
    print("a larger key size and a private key held outside this repository.")
    return 0


def selftest():
    alice, bob = build_keys()
    pubs = {"alice": public_key(alice), "bob": public_key(bob)}
    anchor = make_anchor(pubs)
    a_seal, a_dl, a_raw = seal_obj(anchor)
    assert bi.ecc.decode_bytes64_raw_len(a_seal) == a_raw
    assert bi.ecc.decode_bytes64_raw_len(bi.flip_bits(a_seal, [0])) == a_raw

    # 1. A valid signature: record hash and signature both check.
    base, plain_a, plain_b, ra0, _rb0, _d = ai.build()
    ra = sign_decision(plain_a, "alice", alice)
    assert len(ra["sig"]) == 2 * (_BITS // 8) == 256
    tree = base + [ra]
    assert li.verify_nodes(tree) == []
    assert verify_decision(ra, pubs) == []
    assert bi.ecc.decode_bytes64_raw_len(seal_tree(tree)[0]) == seal_tree(tree)[2]

    # 2. Bob signs as alice: the signature fails under alice's key.
    claim_a = ai.with_actor(plain_a, "alice")
    claim_a["sig"] = rsa_sign(payload(claim_a), bob)
    probs = verify_decision(claim_a, pubs)
    assert probs == ["bad signature at RA for alice"], probs
    assert rsa_verify(payload(claim_a), claim_a["sig"],
                      {"n": bob["n"], "e": bob["e"]})

    # 3. An edit after signing fails the signature.
    edited = copy.deepcopy(ra)
    edited["choice"] = {"c": "charlie-4"}
    probs = verify_decision(edited, pubs)
    assert probs == ["bad signature at RA for alice"], probs
    edited_rec = copy.deepcopy(ra)
    edited_rec["record"]["by"] = "bob"
    edited_rec["datum"] = bi.sha(bi.canonical(edited_rec["record"]))
    probs = verify_decision(edited_rec, pubs)
    assert probs == ["bad signature at RA for bob"], probs

    # 4. A replay fails; a missing signature is named.
    rb = sign_decision(plain_b, "bob", bob)
    replay = copy.deepcopy(rb)
    replay["sig"] = ra["sig"]
    assert verify_decision(replay, pubs) == ["bad signature at RB for bob"]
    nosig = copy.deepcopy(ra)
    del nosig["sig"]
    assert verify_decision(nosig, pubs) == ["no signature at RA"]

    # 5. An actor with no key in the anchor fails; a bad signature fails.
    carol = keygen()
    unknown = sign_decision(plain_a, "carol", carol)
    assert verify_decision(unknown, pubs) == ["no public key for carol"]
    bad = copy.deepcopy(ra)
    bad["sig"] = ("0" * 255) + "1"
    assert verify_decision(bad, pubs) == ["bad signature at RA for alice"]
    short = copy.deepcopy(ra)
    short["sig"] = ra["sig"][:-2]
    assert verify_decision(short, pubs) == ["bad signature at RA for alice"]

    # 6. The allow list stays separate: bob's signature is valid, the rule
    # refuses him.
    assert verify_decision(rb, pubs) == []
    assert ai.allowed(rb, ai.ALLOWED) == ["not allowed to decide: bob"]
    assert ai.allowed(ra, ai.ALLOWED) == []

    # 7. A forged anchor passes; the stored anchor datum differs.
    forger = keygen()
    forged_pubs = {"alice": pubs["alice"], "bob": public_key(forger)}
    forged_anchor = make_anchor(forged_pubs)
    _fs, f_dl, _fr = seal_obj(forged_anchor)
    forged_rb = copy.deepcopy(rb)
    forged_rb["sig"] = rsa_sign(payload(forged_rb), forger)
    assert verify_decision(forged_rb, forged_pubs) == []
    assert f_dl != a_dl

    # 8. The signed tree repairs a one-bit flip.
    t_seal, t_dl, t_raw = seal_tree(tree)
    assert bi.ecc.decode_bytes64_raw_len(bi.flip_bits(t_seal, [0])) == t_raw

    print("selftest PASS")
    print("  alice's signature verifies against her public key in the anchor")
    print("  bob signing as alice fails under alice's key")
    print("  an edit after signing and a replayed signature both fail")
    print("  an unknown actor and a missing or bad signature fail")
    print("  bob's signature verifies; the allow list refuses bob separately")
    print("  a forged anchor passes; the stored anchor datum differs")
    print("  the sealed signed tree and the anchor repair a one-bit flip")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
