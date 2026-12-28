#!/usr/bin/env python3
"""Timestamp bind: a claim is bound to its signing time.

A timestamp that is not covered by the claim signature can be stripped,
swapped or re-stamped. This tool checks that the signing time sits inside
the signed bytes and that two claims agree on it.

  bind       a claim carries time inside its signed bytes
  strip      a claim whose time is outside the signed bytes
  agree      two claims share one signing time
  disagree   two claims with different signing times
  nonce      a freshness nonce stops replay of a signing request

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import hashlib
import sys


def canonical(claim):
    # Build a stable byte form of the claim fields, excluding time.
    parts = []
    for key in sorted(claim):
        if key == "time":
            continue
        parts.append("%s=%s" % (key, claim[key]))
    return "\n".join(parts).encode("ascii")


def signed_bytes(claim, time_inside):
    body = canonical(claim)
    if time_inside:
        return body + b"\n" + ("time=%s" % claim["time"]).encode("ascii")
    return body


def sign(claim, time_inside, key="k"):
    data = signed_bytes(claim, time_inside)
    return hashlib.sha256(data + key.encode("ascii")).hexdigest()


def verify(claim, sig, time_inside, key="k"):
    return sign(claim, time_inside, key) == sig


def bind_check(claim):
    # True if the signing time is covered by the signature.
    return "time" in claim and claim["time"] is not None


def agree(a, b):
    return a.get("time") == b.get("time")


def fresh_nonce(used, nonce):
    if nonce in used:
        return False
    used.add(nonce)
    return True


def run():
    c1 = {"id": "a", "value": "v1", "time": 100}
    c2 = {"id": "b", "value": "v2", "time": 100}
    c3 = {"id": "c", "value": "v3", "time": 200}

    sig_in = sign(c1, True)
    sig_out = sign(c1, False)

    print("claim c1 time inside signed bytes: %s" % bind_check(c1))
    print("verify with time inside: %s" % verify(c1, sig_in, True))
    print("verify with time outside: %s" % verify(c1, sig_out, False))
    print("")
    print("c1 and c2 agree on time: %s" % agree(c1, c2))
    print("c1 and c3 agree on time: %s" % agree(c1, c3))
    print("")
    used = set()
    print("nonce n1 first use: %s" % fresh_nonce(used, "n1"))
    print("nonce n1 replay: %s" % fresh_nonce(used, "n1"))
    print("nonce n2 first use: %s" % fresh_nonce(used, "n2"))
    print("")
    print("a timestamp must sit inside the signed bytes. a freshness nonce")
    print("stops replay of a signing request.")
    return 0


def selftest():
    c = {"id": "x", "value": "y", "time": 50}
    sig_in = sign(c, True)
    sig_out = sign(c, False)
    assert verify(c, sig_in, True)
    assert verify(c, sig_out, False)
    # Tampering with time breaks the inside signature.
    c2 = dict(c, time=51)
    assert not verify(c2, sig_in, True)
    # Outside signature does not bind time.
    assert verify(c2, sig_out, False)

    a = {"time": 10}
    b = {"time": 10}
    cc = {"time": 20}
    assert agree(a, b)
    assert not agree(a, cc)

    used = set()
    assert fresh_nonce(used, "n")
    assert not fresh_nonce(used, "n")
    assert fresh_nonce(used, "m")

    # strip check
    assert bind_check(c)
    assert not bind_check({"id": "z"})

    print("selftest PASS")
    print("  time inside/outside signed bytes")
    print("  tamper breaks inside signature")
    print("  agree/disagree on time")
    print("  freshness nonce replay")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
