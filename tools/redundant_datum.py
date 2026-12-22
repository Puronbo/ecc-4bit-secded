#!/usr/bin/env python3
"""More than one copy of the datum.

One sidecar can be lost. A set of copies with a majority vote can lose some
copies and still know the datum. This tool measures the trade:

  copies  tolerated bad copies  bytes of datum (hex)
    1            0                  64
    3            1                 192
    5            2                 320

An even number of copies can tie and then refuses. Two bad copies of three
can outvote the true one, so the majority is only as strong as the fault
model behind it.

Commands:
  demo       show 0, 1, and 2 bad copies of three
  selftest   fixed checks

Exit 0 on success. No file is written.
"""

import hashlib
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "bindings", "python"))
import ecc  # noqa: E402

HEX = set("0123456789abcdef")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def valid_copy(text):
    return len(text) == 64 and all(c in HEX for c in text)


def majority(copies):
    """Return the majority datum, or None on a tie or no valid copy."""
    counts = Counter(c for c in copies if valid_copy(c))
    if not counts:
        return None
    ranked = counts.most_common()
    if len(ranked) > 1 and ranked[0][1] == ranked[1][1]:
        return None
    return ranked[0][0]


def verify(sealed, copies):
    try:
        out = ecc.decode_bytes64_raw_len(sealed)
    except ValueError:
        return "REFUSED", None
    datum = majority(copies)
    if datum is None:
        return "REFUSED", out
    if sha(out) == datum:
        return "ZERO", out
    return "MISMATCH", out


def demo():
    data = bytes(range(16))
    sealed = ecc.encode_bytes64_raw_len(data)
    true = sha(data)
    other = b"not the datum!!!"
    wrong = sha(other)
    print("copies  bytes  bad copies  verdict on good file  outvotes with")
    for n in (1, 3, 5):
        print("%6d %6d %11d  %-19s  %d bad copies"
              % (n, n * 64, (n - 1) // 2, "saves 1 bad" if n > 1 else "no spare",
                 n // 2 + 1))
    print("")
    copies = [true, true, true]
    print("three copies of the datum:")
    print("  clean           : %s" % verify(sealed, copies)[0])
    one_bad = [true, wrong, true]
    print("  one bad copy    : %s (majority is still the true datum)"
          % verify(sealed, one_bad)[0])
    two_bad = [wrong, wrong, true]
    print("  two bad copies  : majority is now the wrong datum")
    # If the file also decodes to the wrong bytes, the wrong majority accepts it.
    sealed_wrong = ecc.encode_bytes64_raw_len(other)
    verdict, _ = verify(sealed_wrong, two_bad)
    print("    and with the file replaced too: %s on wrong bytes" % verdict)
    tie = [true, wrong]
    print("  even copies (2) with a tie: %s" % majority(tie))
    print("")
    print("more copies buy tolerance, but a majority of bad copies is still bad.")
    print("the copies must also be in different failure domains.")
    return 0


def selftest():
    data = bytes(range(16))
    sealed = ecc.encode_bytes64_raw_len(data)
    true = sha(data)
    wrong = sha(b"not the datum!!!")
    # clean
    assert verify(sealed, [true, true, true])[0] == "ZERO"
    # one bad copy of three: majority holds
    assert verify(sealed, [true, wrong, true])[0] == "ZERO"
    assert verify(sealed, [wrong, true, true])[0] == "ZERO"
    # invalid copy text is ignored, not counted
    assert majority([true, "zz", true]) == true
    # two bad copies of three: majority is wrong; tie refuses
    assert majority([wrong, wrong, true]) == wrong
    assert majority([true, wrong]) is None
    assert verify(sealed, [true, wrong])[0] == "REFUSED"
    # one copy has no tolerance
    assert majority([wrong]) == wrong
    # five copies tolerate two bad
    assert majority([wrong, wrong, true, true, true]) == true
    # two bad of five with only one true left: wrong wins
    assert majority([wrong, wrong, wrong, true, true]) == wrong
    print("selftest PASS")
    print("  3 copies tolerate 1 bad copy")
    print("  2 bad copies of 3 outvote the true datum")
    print("  a tie refuses; invalid copies are ignored")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("demo", "selftest"):
        print(__doc__)
        return 1
    return demo() if sys.argv[1] == "demo" else selftest()


if __name__ == "__main__":
    sys.exit(main())
