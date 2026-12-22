#!/usr/bin/env python3
"""Derived datum: the datum must not be a function of the data it protects.

A check that derives its datum from the bytes it is checking can never fail.
This tool compares three ways to hold the datum on the same damaged file:

  D1  derived from the decoded bytes   always ZERO, so it checks nothing
  D2  stored in a sidecar at seal time the ledger rule; catches a wrong repair
  D3  weak in-band checksum            a function of the data, so it collides

Commands:
  demo       run the three cases on a 3-bit miscorrection and a collision
  selftest   fixed checks

Exit 0 on success. No file is written.
"""

import hashlib
import itertools
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "bindings", "python"))
import ecc  # noqa: E402


def sha(data):
    return hashlib.sha256(data).hexdigest()


def weak_sum(data):
    """A toy checksum: sum of bytes mod 256. A function of the data."""
    return sum(data) % 256


def miscorrect(data):
    """Find a 3-bit flip that returns wrong, non-empty bytes without refusing."""
    sealed = ecc.encode_bytes64_raw_len(data)
    for combo in itertools.combinations(range(len(sealed) * 8), 3):
        broken = bytearray(sealed)
        for bit in combo:
            broken[bit // 8] ^= 1 << (bit % 8)
        try:
            out = ecc.decode_bytes64_raw_len(bytes(broken))
        except ValueError:
            continue
        if out != data and out:
            return out, combo
    return None, None


def demo():
    data = bytes(range(16))
    got, combo = miscorrect(data)
    if got is None:
        print("no 3-bit miscorrection found on this build")
        return 1
    print("datum: 16 bytes; a 3-bit flip at bits %s returns wrong bytes"
          % (combo,))
    print("  wrong output: %s" % got.hex())
    print("")
    # D1: derive the datum from the bytes you just decoded.
    d1 = sha(got) == sha(got)
    print("D1 derived from decoded bytes: %s" % ("ZERO" if d1 else "MISMATCH"))
    print("   it computes the datum from the received bytes, so it always says")
    print("   ZERO. It cannot detect the miscorrection.")
    # D2: the sidecar stores the datum over the original at seal time.
    d2 = sha(data) == sha(got)
    print("D2 stored sidecar datum:       %s" % ("ZERO" if d2 else "MISMATCH"))
    print("   the stored datum is from before the damage, so it catches it.")
    print("")
    # D3: a weak checksum stored with the data is a function of the data.
    a = b"pay 10 to bob"
    b = b"pay 01 to bob"
    print("D3 weak in-band checksum (sum of bytes mod 256):")
    print("   message a: %r  checksum %d" % (a, weak_sum(a)))
    print("   message b: %r  checksum %d" % (b, weak_sum(b)))
    print("   same checksum: %s | different message: %s"
          % (weak_sum(a) == weak_sum(b), a != b))
    print("   the checksum is a function of the data, so an attacker can move")
    print("   bytes around and keep it equal. A stored sidecar hash separates")
    print("   them: %s vs %s" % (sha(a)[:12], sha(b)[:12]))
    print("")
    print("the datum must stand outside the data and be recorded before damage.")
    return 0


def selftest():
    data = bytes(range(16))
    got, combo = miscorrect(data)
    assert got is not None and got != data, "a 3-bit pattern must miscorrect"
    # D1 accepts the wrong bytes because the datum is made from them.
    assert sha(got) == sha(got)
    # D2 refuses them because the datum was recorded before the damage.
    assert sha(data) != sha(got)
    # D3 collides on two different messages.
    a = b"pay 10 to bob"
    b = b"pay 01 to bob"
    assert a != b
    assert weak_sum(a) == weak_sum(b)
    assert sha(a) != sha(b)
    print("selftest PASS")
    print("  a self-derived datum accepts the wrong bytes")
    print("  a stored sidecar datum refuses them")
    print("  a weak in-band checksum collides on two different messages")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("demo", "selftest"):
        print(__doc__)
        return 1
    return demo() if sys.argv[1] == "demo" else selftest()


if __name__ == "__main__":
    sys.exit(main())
