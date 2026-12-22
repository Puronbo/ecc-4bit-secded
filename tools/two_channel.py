#!/usr/bin/env python3
"""The datum needs a second channel.

The sidecar helps only if a fault that hits the data does not also hit the
datum. This tool models two cases on the same sealed file:

  independent  a fault hits the file or the datum, never both
  shared       one event replaces both, as on a single disk or buffer

In the independent case a bad repair never passes as ZERO and a bad datum
fails closed. In the shared case a replacement of both passes as ZERO on
wrong bytes. The separation of channels is what makes the check real.

Commands:
  demo       run single-channel faults and a shared replacement
  selftest   fixed checks

Exit 0 on success. No file is written.
"""

import hashlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "bindings", "python"))
import ecc  # noqa: E402


def sha(data):
    return hashlib.sha256(data).hexdigest()


def make(data):
    return ecc.encode_bytes64_raw_len(data), sha(data)


def verify(sealed, datum):
    """Return (verdict, decoded_bytes). Verdict is ZERO, MISMATCH, or REFUSED."""
    try:
        out = ecc.decode_bytes64_raw_len(sealed)
    except ValueError:
        return "REFUSED", None
    if sha(out) == datum:
        return "ZERO", out
    return "MISMATCH", out


def flip_bit(blob, bit):
    b = bytearray(blob)
    b[bit // 8] ^= 1 << (bit % 8)
    return bytes(b)


def flip_char(text, index):
    """Flip one hex character to a different valid hex character."""
    c = text[index]
    d = "0" if c != "0" else "1"
    return text[:index] + d + text[index + 1:]


def demo():
    data = bytes(range(16))
    sealed, datum = make(data)
    print("datum: %d bytes, sealed: %d bytes" % (len(data), len(sealed)))
    print("")
    # Independent channel: fault in the file only.
    false_accepts = 0
    for bit in range(len(sealed) * 8):
        verdict, out = verify(flip_bit(sealed, bit), datum)
        if verdict == "ZERO" and out != data:
            false_accepts += 1
    print("independent, fault in file only (all %d single-bit flips):"
          % (len(sealed) * 8))
    print("  false accepts: %d  (a 1-bit flip is repaired to the datum)" % false_accepts)
    # Independent channel: fault in the datum only.
    datum_false = 0
    for i in range(len(datum)):
        verdict, out = verify(sealed, flip_char(datum, i))
        if verdict == "ZERO" and out != data:
            datum_false += 1
    print("independent, fault in datum only (all %d one-char flips):" % len(datum))
    print("  false accepts: %d  (a bad datum refuses, it fails closed)" % datum_false)
    print("")
    # Shared channel: one event replaces the file and the datum.
    other = b"not the datum!!!"
    sealed2, datum2 = make(other)
    verdict, out = verify(sealed2, datum2)
    print("shared channel: one event writes a new file and a matching datum")
    print("  verify says %s on bytes that are not the original datum: %s"
          % (verdict, out == other and out != data))
    print("")
    print("an independent datum gives 0 false accepts above.")
    print("a shared fault domain gives a false accept by construction.")
    print("keep the datum in a different failure domain from the data.")
    return 0


def selftest():
    data = bytes(range(16))
    sealed, datum = make(data)
    # A single-bit fault in the file is repaired, never accepted wrong.
    for bit in range(len(sealed) * 8):
        verdict, out = verify(flip_bit(sealed, bit), datum)
        assert verdict == "ZERO" and out == data
    # A single-char fault in the datum refuses or mismatches, never accepts.
    for i in range(len(datum)):
        verdict, out = verify(sealed, flip_char(datum, i))
        assert verdict != "ZERO"
    # A shared replacement is accepted on wrong bytes.
    other = b"not the datum!!!"
    sealed2, datum2 = make(other)
    verdict, out = verify(sealed2, datum2)
    assert verdict == "ZERO" and out == other and out != data
    print("selftest PASS")
    print("  independent file fault: repaired to the datum, no false accept")
    print("  independent datum fault: fails closed, no false accept")
    print("  shared replacement: false accept by construction")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("demo", "selftest"):
        print(__doc__)
        return 1
    return demo() if sys.argv[1] == "demo" else selftest()


if __name__ == "__main__":
    sys.exit(main())
