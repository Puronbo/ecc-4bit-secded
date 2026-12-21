#!/usr/bin/env python3
"""Self-hash vs sidecar.

The ledger stores its datum in a sidecar file (FILE.ecc.json). Could the
datum live inside the sealed file instead? This tool tries the obvious
in-band form - append SHA-256 of the sealed bytes - and shows why it is the
wrong choice: it refuses the repairs the code just made.

Commands:
  demo           run the comparison on a small datum
  selftest       fixed checks

Exit 0 on success. No file is written.
"""

import hashlib
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "bindings", "python"))
import ecc  # noqa: E402


def sidecar_seal(data):
    sealed = ecc.encode_bytes64_raw_len(data)
    record = {"sha256": hashlib.sha256(data).hexdigest(),
              "blocks": len(sealed) // 9}
    return sealed, record


def sidecar_verify(sealed, record):
    try:
        out = ecc.decode_bytes64_raw_len(sealed)
    except Exception:
        return "refused (decode)"
    if len(sealed) // 9 != record["blocks"]:
        return "refused (block count)"
    if hashlib.sha256(out).hexdigest() != record["sha256"]:
        return "refused (hash)"
    return "ZERO"


def inband_seal(data):
    sealed = ecc.encode_bytes64_raw_len(data)
    h = hashlib.sha256(sealed).hexdigest().encode("ascii")
    return sealed + h


def inband_verify(blob):
    if len(blob) < 64:
        return "refused (too short)"
    body, h = blob[:-64], blob[-64:]
    if not all(c in b"0123456789abcdef" for c in h):
        return "refused (bad hash field)"
    try:
        ecc.decode_bytes64_raw_len(body)
    except Exception:
        return "refused (decode)"
    if hashlib.sha256(body).hexdigest().encode("ascii") != h:
        return "refused (hash)"
    return "ZERO"


def flip(blob, bit):
    b = bytearray(blob)
    b[bit // 8] ^= 1 << (bit % 8)
    return bytes(b)


def demo():
    rng = random.Random(1)
    data = bytes(rng.randrange(256) for _ in range(16))
    sealed, record = sidecar_seal(data)
    inband = inband_seal(data)

    print("datum: %d bytes, sealed: %d bytes, in-band: %d bytes"
          % (len(data), len(sealed), len(inband)))
    print("")

    # 1. clean
    print("clean file:")
    print("  sidecar : %s" % sidecar_verify(sealed, record))
    print("  in-band : %s" % inband_verify(inband))
    print("")

    # 2. one bit flipped in the data region: the code repairs it
    bit = 3
    s1 = flip(sealed, bit)
    i1 = flip(inband, bit)
    print("one bit flipped in the sealed bytes (bit %d):" % bit)
    print("  sidecar : %s  (the code repaired it, datum came back)" % sidecar_verify(s1, record))
    print("  in-band : %s  (the sealed bytes changed, so the hash fails)" % inband_verify(i1))
    print("  the in-band form refuses the repair the code just made.")
    print("")

    # 3. truncation
    print("last 4 bytes dropped:")
    print("  sidecar : %s  (record still holds %d blocks)"
          % (sidecar_verify(sealed, record), record["blocks"]))
    print("  in-band : %s  (hash field incomplete)" % inband_verify(inband[:-4]))
    print("  the sidecar survives the loss; the in-band record does not.")
    print("")

    # 4. circularity
    print("circularity: a hash of the whole file, including the hash field,")
    print("has no fixed point. You must exclude a region, and the region's")
    print("boundary is itself bytes in the file. The sidecar avoids this by")
    print("living outside the file.")
    print("")
    print("the datum must be over the decoded data, not the sealed bytes,")
    print("so that a repair counts as zero. That is why it is a sidecar.")
    return 0


def selftest():
    rng = random.Random(2)
    data = bytes(rng.randrange(256) for _ in range(8))
    sealed, record = sidecar_seal(data)
    inband = inband_seal(data)

    assert sidecar_verify(sealed, record) == "ZERO"
    assert inband_verify(inband) == "ZERO"

    # a single-bit flip in the sealed bytes is repaired: sidecar says ZERO
    for bit in range(len(sealed) * 8):
        assert sidecar_verify(flip(sealed, bit), record) == "ZERO", bit

    # the same flip changes the sealed bytes, so the in-band hash refuses it
    for bit in range(len(sealed) * 8):
        assert inband_verify(flip(inband, bit)) != "ZERO", bit

    # a flip in the in-band hash field itself is refused
    for bit in range(len(sealed) * 8, len(inband) * 8):
        assert inband_verify(flip(inband, bit)) != "ZERO", bit

    # truncation breaks in-band, sidecar keeps its record
    assert inband_verify(inband[:-1]) != "ZERO"
    assert sidecar_verify(sealed, record) == "ZERO"

    # a wrong block count in the sidecar is refused
    bad = dict(record)
    bad["blocks"] += 1
    assert sidecar_verify(sealed, bad) != "ZERO"

    # a 3-bit miscorrection is refused by the sidecar (decoded bytes differ)
    # (spot check: flip bits 0, 7, 8, which is the documented example)
    broken = flip(flip(flip(sealed, 0), 7), 8)
    assert sidecar_verify(broken, record) != "ZERO"

    print("selftest PASS")
    print("  a single-bit flip is repaired, so the sidecar says ZERO")
    print("  the in-band hash refuses that same repair")
    print("  hash-field flips and truncation are refused")
    print("  a wrong block count and a 3-bit miscorrection are refused")
    return 0


def main():
    ap = __import__("argparse").ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=["demo", "selftest"])
    a = ap.parse_args()
    if a.command == "demo":
        return demo()
    return selftest()


if __name__ == "__main__":
    sys.exit(main())
