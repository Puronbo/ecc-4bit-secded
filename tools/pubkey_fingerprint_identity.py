#!/usr/bin/env python3
"""Pubkey fingerprint: format, length and hash.

A public key must be valid hex of an allowed length. This tool lints the
format and computes a SHA-256 fingerprint.

  key        hex string
  lint       list of problems (empty if valid)
  valid      lint returns no problems
  fingerprint sha256 of the decoded bytes

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import hashlib
import sys

ALLOWED_LENGTHS = (32, 64)  # bytes


def is_hex(s):
    return isinstance(s, str) and len(s) % 2 == 0 and all(
        c in "0123456789abcdefABCDEF" for c in s)


def lint(key):
    problems = []
    if not isinstance(key, str):
        return ["key is not a string"]
    if not is_hex(key):
        problems.append("not valid hex")
        return problems
    nbytes = len(key) // 2
    if nbytes not in ALLOWED_LENGTHS:
        problems.append("bad length: %d bytes" % nbytes)
    return problems


def valid(key):
    return lint(key) == []


def fingerprint(key):
    if not valid(key):
        return None
    return hashlib.sha256(bytes.fromhex(key)).hexdigest()


def run():
    good = "aa" * 32
    bad_hex = "zzzz"
    bad_len = "aa" * 16
    print("good lint: %s" % lint(good))
    print("good fingerprint: %s" % fingerprint(good)[:16] + "...")
    print("bad hex lint: %s" % lint(bad_hex))
    print("bad len lint: %s" % lint(bad_len))
    print("")
    print("a key must be hex of 32 or 64 bytes.")
    return 0


def selftest():
    good32 = "aa" * 32
    good64 = "bb" * 64
    assert valid(good32)
    assert valid(good64)
    assert lint(good32) == []
    assert lint(good64) == []

    # fingerprint
    fp = fingerprint(good32)
    assert fp is not None
    assert len(fp) == 64
    assert fingerprint(good32) == fingerprint(good32)

    # bad hex
    assert not valid("zzzz")
    assert "not valid hex" in lint("zzzz")
    assert fingerprint("zzzz") is None

    # odd length
    assert not valid("abc")
    assert "not valid hex" in lint("abc")

    # bad length
    assert not valid("aa" * 16)
    assert any("bad length" in p for p in lint("aa" * 16))

    # not a string
    assert not valid(123)
    assert lint(123) == ["key is not a string"]

    # empty
    assert not valid("")
    assert "not valid hex" in lint("")

    print("selftest PASS")
    print("  hex and length checks")
    print("  fingerprint")
    print("  bad hex, odd, empty")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/pubkey_fingerprint_identity.py selftest && python3 - <<'PY'
p="tools/pubkey_fingerprint_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/pubkey_fingerprint_identity.py selftest && echo OK